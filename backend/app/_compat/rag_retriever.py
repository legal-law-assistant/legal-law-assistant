"""
Module Embedding tiếng Việt & Truy xuất Vector trên Qdrant (RAG) tích hợp Data Versioning.
Hỗ trợ:
- Tạo embedding tiếng Việt (ưu tiên sentence-transformers nếu cài đặt, hoặc fastembed ONNX đa ngôn ngữ hỗ trợ tiếng Việt).
- Kết nối Qdrant Server (remote URL) hoặc Qdrant Local Persistent Storage (path trên đĩa).
- Quản lý vector theo `document_id` và `version_id` (Version 1, Version 2...):
  + Không ghi đè hoặc xóa lịch sử embedding của phiên bản cũ khi cập nhật phiên bản mới.
  + Chỉ kích hoạt (`is_active_version=True`) sau khi phiên bản mới đã lưu & xác minh thành công.
  + Khi truy xuất mặc định: chỉ truy xuất phiên bản `ACTIVE`, không trộn chunk của hai phiên bản khác nhau.
  + Hỗ trợ lọc theo thời điểm hiệu lực pháp lý (`as_of_date`).
"""

from __future__ import annotations

import atexit
import logging
import os
import re
import threading
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Protocol

import httpx

from backend.app._compat.rag_pipeline import LegalDocumentChunk, normalize_date_str

logger = logging.getLogger(__name__)

DEFAULT_FASTEMBED_VI_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class QdrantConnectionError(RuntimeError):
    """Lỗi kết nối hoặc thao tác với Qdrant Vector Database."""


class EmbeddingError(RuntimeError):
    """Lỗi khi tạo vector embedding cho văn bản pháp luật."""


@dataclass
class RetrievedEvidence:
    document_name: str
    document_number: str | None
    article: str | None
    clause: str | None
    point: str | None
    content: str
    relevance_score: float
    source_file: str | None = None
    chunk_id: str | None = None
    document_id: str | None = None
    version_id: str | None = None
    version_number: int | None = None
    issuing_authority: str | None = None
    issue_date: str | None = None
    chapter: str | None = None
    part: str | None = None
    section: str | None = None
    source: str | None = None
    page_number: int | None = None
    effective_date: str | None = None
    expiry_date: str | None = None
    document_status: str | None = None


class LegalRetrieverProtocol(Protocol):
    def is_available(self) -> tuple[bool, str]: ...
    def search(
        self,
        query: str,
        top_k: int = 5,
        score_threshold: float = 0.25,
        as_of_date: str | None = None,
        version_id: str | None = None,
    ) -> list[RetrievedEvidence]: ...


# ---------------------------------------------------------------------------
# Singleton caches (tránh load lại model ONNX và tránh xung đột lock Qdrant local)
# ---------------------------------------------------------------------------
_EMBEDDER_LOCK = threading.Lock()
_EMBEDDER_CACHE: dict[str, "VietnameseEmbedder"] = {}

_LOCAL_QDRANT_LOCK = threading.Lock()
_LOCAL_QDRANT_CLIENTS: dict[str, Any] = {}


def close_local_qdrant_client(path: str) -> None:
    """Đóng client Qdrant local theo đường dẫn (hữu ích khi dọn dẹp test)."""
    resolved = str(Path(path).resolve())
    with _LOCAL_QDRANT_LOCK:
        client = _LOCAL_QDRANT_CLIENTS.pop(resolved, None)
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def _close_all_local_qdrant_clients() -> None:
    with _LOCAL_QDRANT_LOCK:
        for client in list(_LOCAL_QDRANT_CLIENTS.values()):
            try:
                client.close()
            except Exception:
                pass
        _LOCAL_QDRANT_CLIENTS.clear()


atexit.register(_close_all_local_qdrant_clients)


class VietnameseEmbedder:
    """
    Trình tạo vector embedding cho tiếng Việt.
    - Nếu `sentence-transformers` có sẵn và model được cấu hình phù hợp, dùng SentenceTransformer.
    - Ngược lại dùng `fastembed` (ONNX Runtime) với model đa ngôn ngữ hỗ trợ tiếng Việt
      (mặc định: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2, 384 chiều).
    """

    def __init__(self, model_name: str = DEFAULT_FASTEMBED_VI_MODEL) -> None:
        self.requested_model = model_name
        self.active_model_name = model_name
        self.backend = ""
        self._model: Any = None
        self._vector_size: int | None = None
        self._load_model()

    def _load_model(self) -> None:
        st_loaded = False
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._model = SentenceTransformer(self.requested_model)
            self._vector_size = int(self._model.get_sentence_embedding_dimension())
            self.active_model_name = self.requested_model
            self.backend = "sentence-transformers"
            st_loaded = True
        except Exception:
            st_loaded = False

        if st_loaded:
            return

        try:
            from fastembed import TextEmbedding  # type: ignore

            supported = {m["model"]: m for m in TextEmbedding.list_supported_models()}
            chosen_model = self.requested_model if self.requested_model in supported else DEFAULT_FASTEMBED_VI_MODEL
            if chosen_model not in supported:
                multi = [m["model"] for m in supported.values() if "multilingual" in m["model"].lower()]
                if not multi:
                    raise EmbeddingError("Không tìm thấy mô hình embedding đa ngôn ngữ/tiếng Việt trong fastembed.")
                chosen_model = multi[0]

            if chosen_model != self.requested_model:
                logger.info(
                    "Model '%s' yêu cầu sentence-transformers chưa cài; sử dụng model ONNX đa ngôn ngữ hỗ trợ tiếng Việt '%s'.",
                    self.requested_model,
                    chosen_model,
                )

            self._model = TextEmbedding(model_name=chosen_model)
            self.active_model_name = chosen_model
            self.backend = "fastembed"
            dim = supported.get(chosen_model, {}).get("dim")
            self._vector_size = int(dim) if dim else None
        except Exception as exc:
            raise EmbeddingError(
                f"Không thể khởi tạo mô hình embedding tiếng Việt ('{self.requested_model}'): {exc}"
            ) from exc

    @property
    def vector_size(self) -> int:
        if self._vector_size is None:
            sample = self.embed_query("pháp luật Việt Nam")
            self._vector_size = len(sample)
        return self._vector_size

    def _format_texts(self, texts: list[str], is_query: bool) -> list[str]:
        if "e5" in self.active_model_name.lower():
            prefix = "query: " if is_query else "passage: "
            return [f"{prefix}{t}" for t in texts]
        return texts

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        formatted = self._format_texts(texts, is_query=False)
        try:
            if self.backend == "sentence-transformers":
                vecs = self._model.encode(formatted, normalize_embeddings=True)
                result = [v.tolist() for v in vecs]
            else:
                result = [vec.tolist() for vec in self._model.embed(formatted)]
            if result and self._vector_size is None:
                self._vector_size = len(result[0])
            return result
        except Exception as exc:
            raise EmbeddingError(f"Lỗi khi tạo embedding cho danh sách chunk: {exc}") from exc

    def embed_query(self, query: str) -> list[float]:
        formatted = self._format_texts([query], is_query=True)
        try:
            if self.backend == "sentence-transformers":
                vec = self._model.encode(formatted, normalize_embeddings=True)[0]
                out = vec.tolist()
            else:
                out = next(iter(self._model.embed(formatted))).tolist()
            if self._vector_size is None:
                self._vector_size = len(out)
            return out
        except Exception as exc:
            raise EmbeddingError(f"Lỗi khi tạo embedding cho câu truy vấn: {exc}") from exc


def get_embedder(model_name: str = DEFAULT_FASTEMBED_VI_MODEL) -> VietnameseEmbedder:
    with _EMBEDDER_LOCK:
        if model_name not in _EMBEDDER_CACHE:
            _EMBEDDER_CACHE[model_name] = VietnameseEmbedder(model_name=model_name)
        return _EMBEDDER_CACHE[model_name]


def _tokenize_vi_search(text: str) -> set[str]:
    tokens = re.findall(r"[0-9A-Za-zÀ-ỹ]{2,}", text.lower())
    stop = {"của", "và", "các", "những", "được", "trong", "theo", "tại", "về", "cho", "với", "khi", "nếu", "thì", "là"}
    return {t for t in tokens if t not in stop}


def _matches_as_of_date(
    as_of: date,
    effective_date_str: str | None,
    expiry_date_str: str | None,
    legal_status: str | None,
) -> bool:
    """Kiểm tra văn bản có hiệu lực tại thời điểm `as_of` theo nguyên tắc fail-closed (thiếu ngày hiệu lực -> False)."""
    eff_norm = normalize_date_str(effective_date_str)
    exp_norm = normalize_date_str(expiry_date_str)
    if not eff_norm:
        return False
    eff_dt = date.fromisoformat(eff_norm)
    if as_of < eff_dt:
        return False
    if exp_norm:
        exp_dt = date.fromisoformat(exp_norm)
        if as_of > exp_dt:
            return False
    if legal_status:
        low = legal_status.lower()
        if "hết hiệu lực một phần" in low:
            return False
        if not exp_norm and any(tok in low for tok in ("hết hiệu lực", "bãi bỏ", "ngừng sử dụng")):
            return False
    return True


class QdrantLegalRetriever:
    """
    Quản lý đồng bộ, phân tách phiên bản (`version_id`) và truy xuất vector chunk pháp luật trên Qdrant.
    """

    def __init__(
        self,
        qdrant_url: str,
        collection_name: str,
        embedding_model: str = DEFAULT_FASTEMBED_VI_MODEL,
        qdrant_mode: str = "auto",
        qdrant_local_path: str | None = None,
    ) -> None:
        self.qdrant_url = (qdrant_url or "http://localhost:6333").rstrip("/")
        self.qdrant_api_key = (os.getenv("QDRANT_API_KEY") or "").strip() or None
        self.collection_name = collection_name
        self.embedding_model = embedding_model
        self.qdrant_mode = (qdrant_mode or "auto").lower()
        default_local = "/tmp/qdrant_storage" if os.getenv("VERCEL") else str(Path("data") / "qdrant_storage")
        self.qdrant_local_path = qdrant_local_path or default_local
        self._active_backend: str = self.qdrant_mode

    def _probe_remote_server(self, timeout: float = 0.8) -> tuple[bool, str]:
        try:
            headers = {"api-key": self.qdrant_api_key} if self.qdrant_api_key else {}
            resp = httpx.get(f"{self.qdrant_url}/collections", headers=headers, timeout=timeout)
            if resp.status_code == 200:
                return True, f"Qdrant Server ({self.qdrant_url})"
            return False, f"Qdrant Server phản hồi HTTP {resp.status_code} tại {self.qdrant_url}"
        except Exception as exc:
            return False, f"Không thể kết nối Qdrant tại {self.qdrant_url}: {exc.__class__.__name__}"

    def _get_client(self):
        try:
            from qdrant_client import QdrantClient
        except ImportError as exc:
            raise QdrantConnectionError("Chưa cài đặt thư viện qdrant-client.") from exc

        if self.qdrant_mode == "remote" or (self.qdrant_api_key and self.qdrant_url.startswith("https://")):
            ok, msg = self._probe_remote_server(timeout=1.5)
            if not ok:
                raise QdrantConnectionError(msg)
            self._active_backend = f"remote ({self.qdrant_url})"
            return QdrantClient(url=self.qdrant_url, api_key=self.qdrant_api_key, timeout=5.0)

        if self.qdrant_mode == "auto":
            ok, _ = self._probe_remote_server(timeout=0.6)
            if ok:
                self._active_backend = f"remote ({self.qdrant_url})"
                return QdrantClient(url=self.qdrant_url, api_key=self.qdrant_api_key, timeout=5.0)

        storage_path = Path(self.qdrant_local_path).resolve()
        storage_path.mkdir(parents=True, exist_ok=True)
        key = str(storage_path)
        with _LOCAL_QDRANT_LOCK:
            if key not in _LOCAL_QDRANT_CLIENTS:
                _LOCAL_QDRANT_CLIENTS[key] = QdrantClient(path=key)
            self._active_backend = f"local ({storage_path.name})"
            return _LOCAL_QDRANT_CLIENTS[key]

    @property
    def active_backend(self) -> str:
        return self._active_backend

    def check_connection(self) -> tuple[bool, str]:
        try:
            client = self._get_client()
            cols = client.get_collections()
            col_names = [c.name for c in cols.collections]
            if self.collection_name in col_names:
                info = client.get_collection(self.collection_name)
                points = int(info.points_count or 0)
                return True, f"Kết nối Qdrant thành công [{self._active_backend}] — collection '{self.collection_name}': {points} vector chunks."
            return True, f"Kết nối Qdrant thành công [{self._active_backend}] — collection '{self.collection_name}' chưa được khởi tạo (0 chunks)."
        except Exception as exc:
            return False, f"Mất kết nối Qdrant: {exc}"

    def is_available(self) -> tuple[bool, str]:
        try:
            client = self._get_client()
            if not client.collection_exists(self.collection_name):
                return False, f"Collection '{self.collection_name}' chưa có dữ liệu trên Qdrant [{self._active_backend}] (0 chunks)."
            info = client.get_collection(self.collection_name)
            points = int(info.points_count or 0)
            if points > 0:
                return True, f"Kết nối Qdrant thành công [{self._active_backend}] ({points} vector chunks)."
            return False, f"Collection '{self.collection_name}' chưa có vector nào (0 chunks)."
        except Exception as exc:
            return False, f"Không thể kết nối Qdrant ({self.qdrant_url}): {exc}"

    def ensure_collection(self, vector_size: int) -> None:
        from qdrant_client.models import Distance, VectorParams

        client = self._get_client()
        if not client.collection_exists(self.collection_name):
            client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
            return

        info = client.get_collection(self.collection_name)
        cfg = info.config.params.vectors
        existing_size = getattr(cfg, "size", None)
        if existing_size is not None and int(existing_size) != int(vector_size):
            raise QdrantConnectionError(
                f"Kích thước vector của collection '{self.collection_name}' ({existing_size}) "
                f"không khớp mô hình embedding hiện tại ({vector_size})."
            )

    def count_document_vectors(self, document_id: str, active_only: bool = True) -> int:
        """
        Đếm số vector thuộc `document_id`.
        Mặc định `active_only=True` đếm các vector thuộc phiên bản đang kích hoạt (`ACTIVE`),
        nếu các vector cũ chưa gắn cờ `is_active_version` thì fallback đếm tổng theo `document_id`.
        """
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        client = self._get_client()
        if not client.collection_exists(self.collection_name):
            return 0

        total_res = client.count(
            collection_name=self.collection_name,
            count_filter=Filter(
                must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
            ),
            exact=True,
        )
        total_cnt = int(total_res.count)
        if not active_only or total_cnt == 0:
            return total_cnt

        active_res = client.count(
            collection_name=self.collection_name,
            count_filter=Filter(
                must=[
                    FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                    FieldCondition(key="is_active_version", match=MatchValue(value=True)),
                ]
            ),
            exact=True,
        )
        active_cnt = int(active_res.count)
        return active_cnt if active_cnt > 0 else total_cnt

    def count_version_vectors(self, document_id: str, version_id: str) -> int:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        client = self._get_client()
        if not client.collection_exists(self.collection_name):
            return 0
        res = client.count(
            collection_name=self.collection_name,
            count_filter=Filter(
                must=[
                    FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                    FieldCondition(key="version_id", match=MatchValue(value=version_id)),
                ]
            ),
            exact=True,
        )
        return int(res.count)

    def get_collection_stats(self) -> dict[str, Any]:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        ok, detail = self.check_connection()
        if not ok:
            return {
                "connected": False,
                "backend": self._active_backend,
                "collection": self.collection_name,
                "points_count": 0,
                "total_all_version_points": 0,
                "detail": detail,
            }
        try:
            client = self._get_client()
            exists = client.collection_exists(self.collection_name)
            if not exists:
                return {
                    "connected": True,
                    "backend": self._active_backend,
                    "collection": self.collection_name,
                    "points_count": 0,
                    "total_all_version_points": 0,
                    "detail": detail,
                }
            total_points = int(client.get_collection(self.collection_name).points_count or 0)
            superseded_res = client.count(
                collection_name=self.collection_name,
                count_filter=Filter(
                    must=[FieldCondition(key="is_active_version", match=MatchValue(value=False))]
                ),
                exact=True,
            )
            active_points = max(0, total_points - int(superseded_res.count))
            return {
                "connected": True,
                "backend": self._active_backend,
                "collection": self.collection_name,
                "points_count": active_points,
                "total_all_version_points": total_points,
                "detail": detail,
            }
        except Exception as exc:
            return {
                "connected": False,
                "backend": self._active_backend,
                "collection": self.collection_name,
                "points_count": 0,
                "total_all_version_points": 0,
                "detail": str(exc),
            }

    def delete_document_vectors(self, document_id: str) -> int:
        """
        Xóa chỉ các vector thuộc đúng `document_id` trên Qdrant (chỉ dùng khi Admin xóa hẳn văn bản).
        TUYỆT ĐỐI KHÔNG xóa toàn bộ collection.
        """
        from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchValue

        client = self._get_client()
        if not client.collection_exists(self.collection_name):
            return 0
        before_count = self.count_document_vectors(document_id, active_only=False)
        if before_count == 0:
            return 0

        client.delete(
            collection_name=self.collection_name,
            points_selector=FilterSelector(
                filter=Filter(
                    must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
                )
            ),
            wait=True,
        )
        after_count = self.count_document_vectors(document_id, active_only=False)
        if after_count != 0:
            raise QdrantConnectionError(
                f"Xóa vector cho document_id={document_id} chưa hoàn tất (còn lại {after_count} vector)."
            )
        return before_count

    def activate_version_vectors(self, document_id: str, active_version_id: str) -> int:
        """
        Chuyển trạng thái kích hoạt vector giữa các phiên bản của cùng `document_id` mà KHÔNG xóa chunk cũ:
        - Đặt `is_active_version=False, version_status='SUPERSEDED'` cho các phiên bản khác của `document_id`.
        - Đặt `is_active_version=True, version_status='ACTIVE'` cho `active_version_id`.
        Trả về số lượng vector của phiên bản được kích hoạt trên Qdrant.
        """
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        client = self._get_client()
        if not client.collection_exists(self.collection_name):
            return 0

        target_cnt = self.count_version_vectors(document_id, active_version_id)
        if target_cnt == 0:
            return 0

        # Hạ trạng thái các phiên bản khác của cùng văn bản về SUPERSEDED (giữ nguyên embedding lịch sử)
        client.set_payload(
            collection_name=self.collection_name,
            payload={"is_active_version": False, "version_status": "SUPERSEDED"},
            points=Filter(
                must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))],
                must_not=[FieldCondition(key="version_id", match=MatchValue(value=active_version_id))],
            ),
            wait=True,
        )
        # Kích hoạt phiên bản mục tiêu
        client.set_payload(
            collection_name=self.collection_name,
            payload={"is_active_version": True, "version_status": "ACTIVE"},
            points=Filter(
                must=[
                    FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                    FieldCondition(key="version_id", match=MatchValue(value=active_version_id)),
                ]
            ),
            wait=True,
        )
        return target_cnt

    def update_document_payload_metadata(self, document_id: str, payload_updates: dict[str, Any]) -> None:
        """Cập nhật metadata pháp lý (trạng thái hiệu lực, ngày hiệu lực...) trên Qdrant đồng bộ với DB."""
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        try:
            client = self._get_client()
            if not client.collection_exists(self.collection_name):
                return
            client.set_payload(
                collection_name=self.collection_name,
                payload=payload_updates,
                points=Filter(
                    must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
                ),
                wait=True,
            )
        except Exception as exc:
            logger.warning("Không thể đồng bộ payload metadata Qdrant cho %s: %s", document_id, exc)

    def upsert_document_chunks(
        self,
        document_id: str,
        chunks: list[LegalDocumentChunk],
        *,
        version_id: str | None = None,
        version_number: int = 1,
        activate: bool = True,
    ) -> dict[str, Any]:
        """
        Tạo embedding và lưu toàn bộ chunk của một phiên bản văn bản vào Qdrant.
        - Bảo toàn lịch sử embedding của các phiên bản trước (`version_id` khác không bị xóa).
        - Chỉ chuyển cờ `is_active_version=True` sau khi toàn bộ chunk của phiên bản mới đã lưu và xác minh đủ số lượng.
        """
        from qdrant_client.models import PointStruct

        if not chunks:
            raise ValueError("Không có chunk nào để lưu vào Qdrant.")

        resolved_ver_id = version_id or chunks[0].version_id or f"{document_id}-V{version_number:03d}"
        embedder = get_embedder(self.embedding_model)
        texts = [c.embedding_text or c.content for c in chunks]
        vectors = embedder.embed_documents(texts)
        if len(vectors) != len(chunks):
            raise EmbeddingError(
                f"Số lượng vector embedding ({len(vectors)}) không khớp số lượng chunk ({len(chunks)})."
            )

        client = self._get_client()
        self.ensure_collection(len(vectors[0]))

        before_doc_count = self.count_document_vectors(document_id, active_only=True)

        points: list[PointStruct] = []
        for chunk, vec in zip(chunks, vectors):
            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{document_id}:{resolved_ver_id}:{chunk.chunk_id}"))
            payload = {
                "chunk_id": chunk.chunk_id,
                "document_id": document_id,
                "version_id": resolved_ver_id,
                "version_number": version_number,
                "is_active_version": bool(activate),
                "version_status": "ACTIVE" if activate else "PROCESSING",
                "document_number": chunk.document_number,
                "document_title": chunk.document_name,
                "document_name": chunk.document_name,
                "document_type": chunk.document_type,
                "issuing_authority": chunk.issuing_authority,
                "issue_date": chunk.issue_date,
                "effective_date": chunk.effective_date,
                "expiry_date": chunk.expiry_date,
                "legal_status": chunk.document_status,
                "document_status": chunk.document_status,
                "part": chunk.part,
                "chapter": chunk.chapter,
                "section": chunk.section,
                "article": chunk.article,
                "clause": chunk.clause,
                "point": chunk.point,
                "content": chunk.content,
                "source": chunk.source,
                "source_file": chunk.source_file,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "needs_review": chunk.needs_review,
            }
            points.append(PointStruct(id=point_id, vector=vec, payload=payload))

        batch_size = 64
        for start in range(0, len(points), batch_size):
            client.upsert(
                collection_name=self.collection_name,
                points=points[start : start + batch_size],
                wait=True,
            )

        after_ver_count = self.count_version_vectors(document_id, resolved_ver_id)
        verified = after_ver_count == len(chunks)
        if not verified:
            raise QdrantConnectionError(
                f"Kiểm tra sau lưu thất bại cho document_id={document_id} ({resolved_ver_id}): "
                f"kỳ vọng {len(chunks)} chunks nhưng Qdrant ghi nhận {after_ver_count} chunks."
            )

        # Chỉ khi phiên bản mới đã lưu thành công mới hạ trạng thái phiên bản cũ sang SUPERSEDED
        if activate:
            self.activate_version_vectors(document_id, resolved_ver_id)

        return {
            "document_id": document_id,
            "version_id": resolved_ver_id,
            "version_number": version_number,
            "before_count": before_doc_count,
            "expected_chunks": len(chunks),
            "synced_chunks": after_ver_count,
            "verified": verified,
            "collection": self.collection_name,
            "embedding_model": embedder.active_model_name,
            "vector_size": embedder.vector_size,
            "qdrant_backend": self._active_backend,
        }

    def search(
        self,
        query: str,
        top_k: int = 5,
        score_threshold: float = 0.25,
        as_of_date: str | None = None,
        version_id: str | None = None,
    ) -> list[RetrievedEvidence]:
        """
        Truy xuất các chunk pháp luật thực tế từ Qdrant bằng vector embedding tiếng Việt.
        Đảm bảo:
        - Mặc định chỉ truy xuất các phiên bản đang kích hoạt (`ACTIVE`), bỏ qua `PROCESSING`, `FAILED`, `SUPERSEDED`, `ARCHIVED`.
        - Không trộn lẫn chunk từ hai phiên bản khác nhau của cùng một `document_id`.
        - Hỗ trợ lọc theo thời điểm hiệu lực pháp lý (`as_of_date`) nếu được cung cấp.
        """
        if not query or not query.strip():
            return []

        available, _ = self.is_available()
        if not available:
            return []

        parsed_as_of: date | None = None
        if as_of_date:
            norm_as_of = normalize_date_str(as_of_date)
            if norm_as_of:
                parsed_as_of = date.fromisoformat(norm_as_of)

        try:
            from qdrant_client.models import FieldCondition, Filter, MatchValue

            embedder = get_embedder(self.embedding_model)
            query_vector = embedder.embed_query(query.strip())
            client = self._get_client()

            query_filter = None
            if version_id:
                query_filter = Filter(
                    must=[FieldCondition(key="version_id", match=MatchValue(value=version_id))]
                )
            else:
                query_filter = Filter(
                    must_not=[FieldCondition(key="is_active_version", match=MatchValue(value=False))]
                )

            candidate_limit = max(top_k * 4, 16)
            response = client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                query_filter=query_filter,
                limit=candidate_limit,
                with_payload=True,
            )
            hits = response.points or []
        except Exception as exc:
            logger.error("Lỗi truy vấn Qdrant: %s", exc)
            return []

        query_tokens = _tokenize_vi_search(query)
        scored_items: list[tuple[float, RetrievedEvidence]] = []
        chosen_version_per_doc: dict[str, str] = {}

        for hit in hits:
            payload = hit.payload or {}
            content = str(payload.get("content") or payload.get("noi_dung") or "").strip()
            if not content:
                continue

            ver_status = str(payload.get("version_status") or "ACTIVE").upper()
            if not version_id:
                if payload.get("is_active_version") is False:
                    continue
                if ver_status in {"PROCESSING", "FAILED", "SUPERSEDED", "ARCHIVED", "PENDING"}:
                    continue

            legal_st = (
                payload.get("legal_status")
                or payload.get("document_status")
                or payload.get("tinh_trang_hieu_luc")
            )
            if not version_id and not parsed_as_of and legal_st and "ngừng sử dụng" in str(legal_st).lower():
                continue

            eff_date = payload.get("effective_date") or payload.get("ngay_hieu_luc")
            exp_date = payload.get("expiry_date") or payload.get("ngay_het_hieu_luc")
            if parsed_as_of is not None:
                if not _matches_as_of_date(
                    parsed_as_of,
                    eff_date,
                    exp_date,
                    str(legal_st) if legal_st else None,
                ):
                    continue

            doc_id = payload.get("document_id") or payload.get("so_hieu") or payload.get("file_goc")
            hit_ver_id = payload.get("version_id")
            if doc_id and hit_ver_id and not version_id:
                if doc_id in chosen_version_per_doc and chosen_version_per_doc[doc_id] != hit_ver_id:
                    # Không trộn chunk của 2 phiên bản tài liệu khác nhau
                    continue
                chosen_version_per_doc[doc_id] = str(hit_ver_id)

            doc_name = str(
                payload.get("document_title")
                or payload.get("document_name")
                or payload.get("van_ban")
                or payload.get("ten_van_ban")
                or "Chưa xác định"
            )
            doc_num = payload.get("document_number") or payload.get("so_hieu")
            chapter_val = payload.get("chapter") or payload.get("chuong")
            section_val = payload.get("section") or payload.get("muc")
            article_val = payload.get("article") or (f"Điều {payload['dieu']}" if payload.get("dieu") else None)
            clause_val = payload.get("clause") or (f"Khoản {payload['khoan']}" if payload.get("khoan") else None)
            point_val = payload.get("point") or (f"Điểm {payload['diem']}" if payload.get("diem") else None)

            vec_score = float(hit.score or 0.0)
            searchable = " ".join(
                str(x)
                for x in [
                    doc_name,
                    doc_num,
                    chapter_val,
                    article_val,
                    clause_val,
                    point_val,
                    content,
                ]
                if x
            )
            doc_tokens = _tokenize_vi_search(searchable)
            lexical_overlap = (
                len(query_tokens & doc_tokens) / max(len(query_tokens), 1)
                if query_tokens
                else 0.0
            )
            combined_score = min(1.0, round(vec_score * 0.82 + lexical_overlap * 0.18, 4))

            if vec_score < score_threshold and lexical_overlap < 0.35:
                continue

            scored_items.append(
                (
                    combined_score,
                    RetrievedEvidence(
                        chunk_id=payload.get("chunk_id"),
                        document_id=doc_id,
                        version_id=hit_ver_id,
                        version_number=payload.get("version_number"),
                        issuing_authority=payload.get("issuing_authority") or payload.get("co_quan_ban_hanh"),
                        issue_date=payload.get("issue_date") or payload.get("ngay_ban_hanh"),
                        document_name=doc_name,
                        document_number=doc_num,
                        part=payload.get("part") or payload.get("ten_phan"),
                        chapter=chapter_val,
                        section=section_val,
                        article=article_val,
                        clause=clause_val,
                        point=point_val,
                        content=content,
                        relevance_score=combined_score,
                        source=payload.get("source") or payload.get("nguon"),
                        source_file=payload.get("source_file") or payload.get("file_goc"),
                        page_number=payload.get("page_number"),
                        effective_date=eff_date,
                        expiry_date=exp_date,
                        document_status=legal_st,
                    ),
                )
            )

        scored_items.sort(key=lambda pair: pair[0], reverse=True)
        return [ev for _, ev in scored_items[:top_k]]
