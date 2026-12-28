"""
Dịch vụ tiếp nhận, chuẩn hóa, chia chunk, quản lý Phiên bản Dữ liệu bất biến (Data Versioning),
đồng bộ Qdrant và quản lý kho văn bản pháp luật thật.

Nguyên tắc bắt buộc:
- Không bao giờ ghi đè tệp vật lý cũ khi cập nhật văn bản pháp luật; mỗi lần cập nhật tạo một Version mới (Version 1, Version 2...).
- Không xóa phiên bản cũ khi cập nhật hoặc khôi phục (Rollback).
- Nếu phiên bản mới xử lý thất bại (FAILED), phiên bản đang hoạt động (ACTIVE) vẫn tiếp tục phục vụ bình thường.
- Phân biệt rõ Phiên bản Dữ liệu (Version 1, Version 2...) và Hiệu lực Pháp luật (ngày ban hành, ngày hiệu lực, ngày hết hiệu lực, trạng thái pháp lý).
- Chống nạp trùng bằng SHA-256 checksum.
- Không tự ý xóa toàn bộ collection Qdrant.
"""

from __future__ import annotations

import difflib
import json
import logging
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import PROJECT_ROOT, get_settings
from backend.app.core.database import (
    DocumentVersionORM,
    IngestionLogORM,
    LegalChunkORM,
    LegalDocumentORM,
)
from backend.app.schemas.legal import (
    DocumentVersionCompareResponse,
    DocumentVersionItem,
    DocumentVersionListResponse,
    DocumentVersionRestoreResponse,
    IngestionFileResult,
    IngestionLogItem,
    LegalChunk,
    LegalDocumentChunksResponse,
    LegalDocumentDetailResponse,
    LegalDocumentListResponse,
    LegalDocumentsStatsResponse,
    LegalDocumentSummary,
    ScanAndIngestResponse,
    VersionArticleDiffItem,
)
try:
    from rag.pipeline import (
        SUPPORTED_EXTENSIONS,
        LegalDocumentChunk,
        LegalDocumentParseError,
        ParsedLegalDocument,
        chunk_legal_document,
        clean_legal_text,
        compute_checksum,
        normalize_date_str,
        parse_legal_document_file,
        validate_chunks,
    )
    from rag.retriever import (
        EmbeddingError,
        QdrantConnectionError,
        QdrantLegalRetriever,
    )
except ImportError:
    from backend.app._compat.rag_pipeline import (
        SUPPORTED_EXTENSIONS,
        LegalDocumentChunk,
        LegalDocumentParseError,
        ParsedLegalDocument,
        chunk_legal_document,
        clean_legal_text,
        compute_checksum,
        normalize_date_str,
        parse_legal_document_file,
        validate_chunks,
    )
    from backend.app._compat.rag_retriever import (
        EmbeddingError,
        QdrantConnectionError,
        QdrantLegalRetriever,
    )

logger = logging.getLogger(__name__)

EMPTY_CORPUS_MESSAGE = (
    "Chưa có dữ liệu văn bản pháp luật. Vui lòng thêm văn bản vào thư mục data/legal_documents/ và thực hiện đồng bộ."
)


def _sanitize_filename(name: str) -> str:
    base = Path(name.replace("\\", "/")).name
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip()
    return cleaned or "legal_document.txt"


class LegalIngestionService:
    def __init__(
        self,
        documents_dir: Path | None = None,
        retriever: QdrantLegalRetriever | None = None,
        project_root: Path | None = None,
    ) -> None:
        self._custom_documents_dir = documents_dir
        self._custom_retriever = retriever
        self._project_root = project_root or PROJECT_ROOT

    @property
    def documents_dir(self) -> Path:
        if self._custom_documents_dir is not None:
            self._custom_documents_dir.mkdir(parents=True, exist_ok=True)
            return self._custom_documents_dir
        settings = get_settings()
        settings.legal_documents_dir.mkdir(parents=True, exist_ok=True)
        return settings.legal_documents_dir

    @property
    def versions_dir(self) -> Path:
        if self._custom_documents_dir is not None:
            vdir = self._custom_documents_dir.parent / "legal_document_versions"
            vdir.mkdir(parents=True, exist_ok=True)
            return vdir
        settings = get_settings()
        settings.legal_versions_dir.mkdir(parents=True, exist_ok=True)
        return settings.legal_versions_dir

    def get_retriever(self) -> QdrantLegalRetriever:
        if self._custom_retriever is not None:
            return self._custom_retriever
        settings = get_settings()
        return QdrantLegalRetriever(
            qdrant_url=settings.qdrant_url,
            collection_name=settings.qdrant_collection,
            embedding_model=settings.embedding_model,
            qdrant_mode=settings.qdrant_mode,
            qdrant_local_path=settings.qdrant_local_path,
        )

    def _normalize_rel_path(self, file_path: Path) -> str:
        try:
            return file_path.resolve().relative_to(self._project_root.resolve()).as_posix()
        except ValueError:
            return file_path.resolve().as_posix()

    def _resolve_stored_path(self, stored_path: str) -> Path:
        p = Path(stored_path)
        if p.is_absolute():
            return p
        return self._project_root / stored_path

    def _list_directory_files(self) -> list[Path]:
        if not self.documents_dir.exists():
            return []
        return sorted(
            [
                p
                for p in self.documents_dir.iterdir()
                if p.is_file() and not p.name.startswith(".")
            ],
            key=lambda p: p.name.lower(),
        )

    def _log_event(
        self,
        db: Session,
        *,
        file_path: str,
        action: str,
        status: str,
        message: str,
        document_id: str | None = None,
        version_id: str | None = None,
        actor_username: str = "system",
        checksum: str | None = None,
        chunk_count: int = 0,
    ) -> None:
        log_row = IngestionLogORM(
            id=f"LOG-{uuid.uuid4().hex[:12].upper()}",
            file_path=file_path,
            document_id=document_id,
            version_id=version_id,
            actor_username=actor_username or "system",
            action=action,
            status=status,
            message=message,
            checksum=checksum,
            chunk_count=chunk_count,
            created_at=datetime.now(timezone.utc),
        )
        db.add(log_row)

    @staticmethod
    def _is_confirmed_newer_version(existing: LegalDocumentORM, parsed: ParsedLegalDocument) -> bool:
        if parsed.version and existing.version and parsed.version.strip() != existing.version.strip():
            return parsed.version.strip() > existing.version.strip()
        if parsed.issue_date and existing.issue_date and parsed.issue_date > existing.issue_date:
            return True
        return False

    def _save_immutable_snapshot(
        self,
        document_id: str,
        version_number: int,
        source_file: Path,
        raw_original_name: str | None = None,
        raw_original_bytes: bytes | None = None,
    ) -> tuple[str, str | None, int]:
        """
        Lưu bản chụp tệp bất biến cho từng phiên bản tại `legal_document_versions/{document_id}/v{N}_{name}`.
        Tuyệt đối không ghi đè bất kỳ tệp phiên bản nào đã lưu trước đó.
        """
        doc_ver_dir = self.versions_dir / document_id
        doc_ver_dir.mkdir(parents=True, exist_ok=True)
        safe_name = _sanitize_filename(source_file.name)
        dest = doc_ver_dir / f"v{version_number}_{safe_name}"
        if dest.exists():
            dest = doc_ver_dir / f"v{version_number}_{uuid.uuid4().hex[:6]}_{safe_name}"
        shutil.copy2(source_file, dest)
        storage_rel = self._normalize_rel_path(dest)
        size_bytes = dest.stat().st_size

        orig_rel: str | None = None
        if raw_original_bytes is not None and raw_original_name:
            safe_orig = _sanitize_filename(raw_original_name)
            if safe_orig != safe_name:
                orig_dest = doc_ver_dir / f"v{version_number}_orig_{safe_orig}"
                if not orig_dest.exists():
                    orig_dest.write_bytes(raw_original_bytes)
                orig_rel = self._normalize_rel_path(orig_dest)
                size_bytes = len(raw_original_bytes)
        return storage_rel, orig_rel, size_bytes

    def _build_chunks_for_parsed(
        self,
        parsed: ParsedLegalDocument,
        document_id: str,
        filename: str,
        version_id: str,
        version_number: int = 1,
    ) -> list[LegalDocumentChunk]:
        id_prefix = f"{document_id}-v{version_number}" if version_number > 1 else document_id
        if parsed.pre_structured_chunks:
            chunks: list[LegalDocumentChunk] = []
            for idx, item in enumerate(parsed.pre_structured_chunks, start=1):
                c_text = clean_legal_text(str(item.get("content", "")))
                if not c_text:
                    continue
                raw_cid = item.get("chunk_id")
                if raw_cid and version_number == 1:
                    chunk_id = str(raw_cid)
                else:
                    chunk_id = f"{id_prefix}-chunk-{idx:04d}"
                chunks.append(
                    LegalDocumentChunk(
                        chunk_id=chunk_id,
                        document_id=document_id,
                        version_id=version_id,
                        version_number=version_number,
                        document_name=parsed.title,
                        document_number=parsed.document_number,
                        document_type=parsed.document_type,
                        issuing_authority=parsed.issuing_authority,
                        issue_date=parsed.issue_date,
                        effective_date=item.get("effective_date") or parsed.effective_date,
                        expiry_date=parsed.expiry_date,
                        document_status=parsed.status,
                        part=item.get("part"),
                        chapter=item.get("chapter"),
                        section=item.get("section"),
                        article=item.get("article"),
                        clause=item.get("clause"),
                        point=item.get("point"),
                        content=c_text,
                        embedding_text=f"{parsed.title} | {item.get('chapter') or ''} | {item.get('article') or ''}\n{c_text}".strip(),
                        source=item.get("source") or parsed.source,
                        source_file=filename,
                        page_number=item.get("page_number"),
                        chunk_index=idx,
                        needs_review=not bool(item.get("article") or item.get("chapter") or item.get("part")),
                    )
                )
            return chunks

        meta = {
            "document_id": document_id,
            "title": parsed.title,
            "document_number": parsed.document_number,
            "document_type": parsed.document_type,
            "issuing_authority": parsed.issuing_authority,
            "issue_date": parsed.issue_date,
            "effective_date": parsed.effective_date,
            "expiry_date": parsed.expiry_date,
            "status": parsed.status,
            "source": parsed.source,
        }
        return chunk_legal_document(
            parsed.content,
            filename=filename,
            metadata=meta,
            document_id=document_id,
            version_id=version_id,
            version_number=version_number,
        )

    @staticmethod
    def _compute_version_diff_summary(
        old_chunks: list[LegalChunkORM],
        new_chunks: list[LegalDocumentChunk],
    ) -> dict[str, Any]:
        old_by_art: dict[str, str] = {}
        for ch in old_chunks:
            key = " · ".join(p for p in [ch.article, ch.clause, ch.point] if p) or f"Chunk #{ch.chunk_index}"
            old_by_art[key] = (old_by_art.get(key, "") + "\n" + ch.content).strip()

        new_by_art: dict[str, str] = {}
        for ch in new_chunks:
            key = " · ".join(p for p in [ch.article, ch.clause, ch.point] if p) or f"Chunk #{ch.chunk_index}"
            new_by_art[key] = (new_by_art.get(key, "") + "\n" + ch.content).strip()

        old_keys = set(old_by_art.keys())
        new_keys = set(new_by_art.keys())
        added = sorted(new_keys - old_keys)
        removed = sorted(old_keys - new_keys)
        modified = sorted(k for k in (old_keys & new_keys) if old_by_art[k] != new_by_art[k])

        return {
            "previous_chunks": len(old_chunks),
            "new_chunks": len(new_chunks),
            "chunk_delta": len(new_chunks) - len(old_chunks),
            "added_units": len(added),
            "removed_units": len(removed),
            "modified_units": len(modified),
            "sample_added": added[:8],
            "sample_modified": modified[:8],
        }

    @staticmethod
    def _apply_metadata_overrides(parsed: ParsedLegalDocument, overrides: dict[str, Any] | None) -> ParsedLegalDocument:
        if not overrides:
            return parsed
        if overrides.get("title") and str(overrides["title"]).strip():
            parsed.title = str(overrides["title"]).strip()
        if overrides.get("document_number") is not None and str(overrides["document_number"]).strip():
            parsed.document_number = str(overrides["document_number"]).strip()
        if overrides.get("document_type") is not None and str(overrides["document_type"]).strip():
            parsed.document_type = str(overrides["document_type"]).strip()
        if overrides.get("issuing_authority") is not None and str(overrides["issuing_authority"]).strip():
            parsed.issuing_authority = str(overrides["issuing_authority"]).strip()
        if overrides.get("issue_date"):
            norm = normalize_date_str(overrides["issue_date"])
            if norm is None:
                raise LegalDocumentParseError(f"Ngày ban hành không hợp lệ: '{overrides['issue_date']}'.")
            parsed.issue_date = norm
        if overrides.get("effective_date"):
            norm = normalize_date_str(overrides["effective_date"])
            if norm is None:
                raise LegalDocumentParseError(f"Ngày có hiệu lực không hợp lệ: '{overrides['effective_date']}'.")
            parsed.effective_date = norm
        if overrides.get("expiry_date"):
            norm = normalize_date_str(overrides["expiry_date"])
            if norm is None:
                raise LegalDocumentParseError(f"Ngày hết hiệu lực không hợp lệ: '{overrides['expiry_date']}'.")
            parsed.expiry_date = norm
        if overrides.get("status") is not None and str(overrides["status"]).strip():
            parsed.status = str(overrides["status"]).strip()
        if overrides.get("source") is not None and str(overrides["source"]).strip():
            parsed.source = str(overrides["source"]).strip()
        return parsed

    def ingest_file(
        self,
        db: Session,
        file_path: Path,
        *,
        allow_update: bool = False,
        target_document_id: str | None = None,
        metadata_overrides: dict[str, Any] | None = None,
        change_note: str = "",
        actor_user_id: str | None = None,
        actor_username: str = "system",
        original_filename: str | None = None,
        original_bytes: bytes | None = None,
    ) -> IngestionFileResult:
        rel_path = self._normalize_rel_path(file_path)

        # 1. Đọc, kiểm tra định dạng, kiểm tra rỗng/lỗi & chuẩn hóa metadata
        try:
            parsed = parse_legal_document_file(file_path, project_root=self._project_root)
            parsed = self._apply_metadata_overrides(parsed, metadata_overrides)
        except LegalDocumentParseError as exc:
            msg = str(exc)
            logger.warning("Lỗi đọc tệp pháp luật '%s': %s", rel_path, msg)
            if target_document_id:
                existing_target = db.get(LegalDocumentORM, target_document_id)
                if existing_target is not None:
                    # Lưu bản ghi phiên bản FAILED để quản trị viên theo dõi lỗi mà không ảnh hưởng Version ACTIVE
                    existing_vers = db.execute(
                        select(DocumentVersionORM).where(DocumentVersionORM.document_id == target_document_id)
                    ).scalars().all()
                    next_vnum = max([v.version_number for v in existing_vers], default=existing_target.current_version_number or 1) + 1
                    failed_vid = f"{target_document_id}-V{next_vnum:03d}"
                    raw_chk = compute_checksum(original_bytes) if original_bytes else compute_checksum(file_path.read_bytes() if file_path.exists() else b"")
                    db.add(
                        DocumentVersionORM(
                            version_id=failed_vid,
                            document_id=target_document_id,
                            version_number=next_vnum,
                            version_label=f"Version {next_vnum}",
                            status="FAILED",
                            file_name=original_filename or file_path.name,
                            original_file_name=original_filename or file_path.name,
                            storage_path=rel_path,
                            checksum=raw_chk,
                            raw_file_checksum=raw_chk,
                            file_size_bytes=len(original_bytes) if original_bytes else (file_path.stat().st_size if file_path.exists() else 0),
                            title=existing_target.title,
                            document_number=existing_target.document_number,
                            document_type=existing_target.document_type,
                            issuing_authority=existing_target.issuing_authority,
                            issue_date=existing_target.issue_date,
                            effective_date=existing_target.effective_date,
                            expiry_date=existing_target.expiry_date,
                            legal_status=existing_target.status,
                            source=existing_target.source,
                            change_note=change_note or "Tải lên phiên bản mới thất bại khi kiểm tra tệp.",
                            chunk_count=0,
                            qdrant_sync_status="failed",
                            error_message=msg,
                            uploaded_by_id=actor_user_id,
                            uploaded_by_name=actor_username,
                        )
                    )
                    existing_target.version_count = next_vnum
            self._log_event(
                db,
                file_path=rel_path,
                document_id=target_document_id,
                actor_username=actor_username,
                action="parse",
                status="error",
                message=msg,
            )
            db.commit()
            return IngestionFileResult(
                file_path=rel_path,
                document_id=target_document_id,
                action="error",
                status="error",
                message=msg,
            )

        raw_chk = compute_checksum(original_bytes) if original_bytes else parsed.checksum

        # 2. Chống nạp trùng bằng checksum SHA-256 (trên cả bảng document_versions và legal_documents)
        dup_ver = db.execute(
            select(DocumentVersionORM).where(DocumentVersionORM.checksum == parsed.checksum)
        ).scalars().first()
        dup_by_checksum = (
            db.get(LegalDocumentORM, dup_ver.document_id)
            if dup_ver is not None
            else db.execute(select(LegalDocumentORM).where(LegalDocumentORM.checksum == parsed.checksum)).scalar_one_or_none()
        )

        if dup_by_checksum is not None:
            if dup_by_checksum.qdrant_sync_status == "synced" and (dup_ver is None or dup_ver.status != "FAILED"):
                ver_label = dup_ver.version_label if dup_ver else (dup_by_checksum.version or "Version 1")
                msg = (
                    f"Tệp trùng lặp nội dung SHA-256 với '{dup_by_checksum.title}' "
                    f"(mã {dup_by_checksum.document_id}, {ver_label}). Không tạo phiên bản trùng vô nghĩa."
                )
                self._log_event(
                    db,
                    file_path=rel_path,
                    document_id=dup_by_checksum.document_id,
                    version_id=dup_ver.version_id if dup_ver else dup_by_checksum.current_version_id,
                    actor_username=actor_username,
                    action="skip_duplicate",
                    status="skipped",
                    message=msg,
                    checksum=parsed.checksum,
                    chunk_count=dup_by_checksum.chunk_count,
                )
                db.commit()
                return IngestionFileResult(
                    file_path=rel_path,
                    document_id=dup_by_checksum.document_id,
                    version_id=dup_ver.version_id if dup_ver else dup_by_checksum.current_version_id,
                    version_number=dup_ver.version_number if dup_ver else dup_by_checksum.current_version_number,
                    version_status=dup_ver.status if dup_ver else "ACTIVE",
                    duplicate_version_id=dup_ver.version_id if dup_ver else dup_by_checksum.current_version_id,
                    title=dup_by_checksum.title,
                    action="skipped_duplicate",
                    status="skipped",
                    message=msg,
                    chunk_count=dup_by_checksum.chunk_count,
                    qdrant_sync_status=dup_by_checksum.qdrant_sync_status,
                    needs_review=dup_by_checksum.needs_review,
                )
            return self._resync_existing_document_to_qdrant(db, dup_by_checksum, rel_path, actor_username=actor_username)

        # 3. Xác định tài liệu đã tồn tại để tạo Version mới (Version 2, Version 3...) hay tạo tài liệu mới (Version 1)
        existing_doc: LegalDocumentORM | None = None
        if target_document_id:
            existing_doc = db.get(LegalDocumentORM, target_document_id)
            if existing_doc is None:
                raise LegalDocumentParseError(f"Không tìm thấy văn bản gốc có mã '{target_document_id}' để cập nhật phiên bản.")
        else:
            existing_doc = db.execute(
                select(LegalDocumentORM).where(LegalDocumentORM.file_path == parsed.file_path)
            ).scalar_one_or_none()

            if existing_doc is None and parsed.document_number:
                # Định danh bằng Số hiệu + Cơ quan ban hành (hoặc Tên văn bản) — không gộp bừa theo tên file
                candidates = db.execute(
                    select(LegalDocumentORM).where(LegalDocumentORM.document_number == parsed.document_number)
                ).scalars().all()
                for cand in candidates:
                    same_title = cand.title.strip().lower() == parsed.title.strip().lower()
                    same_auth = bool(
                        cand.issuing_authority
                        and parsed.issuing_authority
                        and cand.issuing_authority.strip().lower() == parsed.issuing_authority.strip().lower()
                    )
                    if same_title or same_auth:
                        existing_doc = cand
                        break

        is_update = False
        if existing_doc is not None:
            if not allow_update and not target_document_id and not self._is_confirmed_newer_version(existing_doc, parsed):
                msg = (
                    f"Văn bản '{existing_doc.title}' ({existing_doc.document_id}) đã tồn tại nhưng nội dung file thay đổi "
                    f"và chưa xác nhận tạo phiên bản mới. Không tự động ghi đè; hãy chọn cập nhật phiên bản (allow_update=true)."
                )
                self._log_event(
                    db,
                    file_path=rel_path,
                    document_id=existing_doc.document_id,
                    version_id=existing_doc.current_version_id,
                    actor_username=actor_username,
                    action="conflict",
                    status="conflict",
                    message=msg,
                    checksum=parsed.checksum,
                )
                db.commit()
                return IngestionFileResult(
                    file_path=rel_path,
                    document_id=existing_doc.document_id,
                    version_id=existing_doc.current_version_id,
                    version_number=existing_doc.current_version_number,
                    version_status="ACTIVE",
                    title=existing_doc.title,
                    action="conflict_requires_update",
                    status="conflict",
                    message=msg,
                    chunk_count=existing_doc.chunk_count,
                    qdrant_sync_status=existing_doc.qdrant_sync_status,
                    needs_review=existing_doc.needs_review,
                )
            is_update = True
            document_id = existing_doc.document_id
            existing_versions = db.execute(
                select(DocumentVersionORM)
                .where(DocumentVersionORM.document_id == document_id)
                .order_by(DocumentVersionORM.version_number)
            ).scalars().all()
            if not existing_versions:
                # Đảm bảo Version 1 luôn tồn tại trước khi tạo Version 2
                v1_id = f"{document_id}-V001"
                old_src = self._resolve_stored_path(existing_doc.file_path)
                v1_storage = existing_doc.file_path
                v1_size = old_src.stat().st_size if old_src.exists() and old_src.resolve() != file_path.resolve() else 0
                if old_src.exists() and old_src.resolve() != file_path.resolve():
                    v1_storage, _, v1_size = self._save_immutable_snapshot(document_id, 1, old_src)
                v1_row = DocumentVersionORM(
                    version_id=v1_id,
                    document_id=document_id,
                    version_number=1,
                    version_label="Version 1",
                    status="ACTIVE",
                    file_name=Path(existing_doc.file_path).name,
                    original_file_name=Path(existing_doc.file_path).name,
                    storage_path=v1_storage,
                    original_storage_path=existing_doc.file_path,
                    checksum=existing_doc.checksum,
                    raw_file_checksum=existing_doc.checksum,
                    file_size_bytes=v1_size,
                    title=existing_doc.title,
                    document_number=existing_doc.document_number,
                    document_type=existing_doc.document_type,
                    issuing_authority=existing_doc.issuing_authority,
                    issue_date=existing_doc.issue_date,
                    effective_date=existing_doc.effective_date,
                    expiry_date=existing_doc.expiry_date,
                    legal_status=existing_doc.status,
                    source=existing_doc.source,
                    change_note="Khởi tạo Version 1 gốc",
                    chunk_count=existing_doc.chunk_count,
                    qdrant_sync_status=existing_doc.qdrant_sync_status,
                    qdrant_synced_chunks=existing_doc.qdrant_synced_chunks,
                    uploaded_by_name=existing_doc.uploaded_by or "system",
                    created_at=existing_doc.ingestion_date,
                    activated_at=existing_doc.ingestion_date,
                )
                db.add(v1_row)
                for old_ch in db.execute(select(LegalChunkORM).where(LegalChunkORM.document_id == document_id)).scalars().all():
                    if not old_ch.version_id:
                        old_ch.version_id = v1_id
                        old_ch.version_number = 1
                        old_ch.is_active_version = True
                db.flush()
                existing_versions = [v1_row]

            version_number = max(v.version_number for v in existing_versions) + 1
        else:
            document_id = f"DOC-{uuid.uuid4().hex[:12].upper()}"
            version_number = 1

        version_id = f"{document_id}-V{version_number:03d}"
        version_label = f"Version {version_number}"

        # 4. Lưu bản chụp bất biến trên đĩa (không ghi đè bất kỳ Version nào trước đó)
        storage_rel, orig_rel, size_bytes = self._save_immutable_snapshot(
            document_id=document_id,
            version_number=version_number,
            source_file=file_path,
            raw_original_name=original_filename,
            raw_original_bytes=original_bytes,
        )

        # Khởi tạo bản ghi phiên bản ở trạng thái PROCESSING
        now = datetime.now(timezone.utc)
        # Bảo toàn metadata pháp lý của văn bản hiện tại nếu bản cập nhật không ghi đè trường đó
        eff_title = parsed.title or (existing_doc.title if existing_doc else file_path.stem)
        eff_doc_num = parsed.document_number or (existing_doc.document_number if existing_doc else None)
        eff_doc_type = parsed.document_type or (existing_doc.document_type if existing_doc else None)
        eff_authority = parsed.issuing_authority or (existing_doc.issuing_authority if existing_doc else None)
        eff_issue_date = parsed.issue_date or (existing_doc.issue_date if existing_doc else None)
        eff_effective_date = parsed.effective_date or (existing_doc.effective_date if existing_doc else None)
        eff_expiry_date = parsed.expiry_date or (existing_doc.expiry_date if existing_doc else None)
        # Đặc biệt lưu ý Mục 7.7: Tải file Version mới KHÔNG tự động biến văn bản cũ thành "Hết hiệu lực"
        eff_legal_status = parsed.status if parsed.status is not None else (existing_doc.status if existing_doc else None)
        eff_source = parsed.source or (existing_doc.source if existing_doc else None)

        parsed.title = eff_title
        parsed.document_number = eff_doc_num
        parsed.document_type = eff_doc_type
        parsed.issuing_authority = eff_authority
        parsed.issue_date = eff_issue_date
        parsed.effective_date = eff_effective_date
        parsed.expiry_date = eff_expiry_date
        parsed.status = eff_legal_status
        parsed.source = eff_source

        # 5. Chia chunk theo cấu trúc pháp luật & kiểm tra tính toàn vẹn chunk
        chunks = self._build_chunks_for_parsed(
            parsed,
            document_id=document_id,
            filename=original_filename or file_path.name,
            version_id=version_id,
            version_number=version_number,
        )
        valid, val_errors = validate_chunks(parsed.content, chunks)
        if not valid:
            err_msg = "Kiểm tra chunk trước khi lưu thất bại: " + "; ".join(val_errors)
            logger.error("Chunk validation failed for '%s': %s", rel_path, err_msg)
            if is_update and existing_doc is not None:
                db.add(
                    DocumentVersionORM(
                        version_id=version_id,
                        document_id=document_id,
                        version_number=version_number,
                        version_label=version_label,
                        status="FAILED",
                        file_name=file_path.name,
                        original_file_name=original_filename or file_path.name,
                        storage_path=storage_rel,
                        original_storage_path=orig_rel,
                        checksum=parsed.checksum,
                        raw_file_checksum=raw_chk,
                        file_size_bytes=size_bytes,
                        title=eff_title,
                        document_number=eff_doc_num,
                        document_type=eff_doc_type,
                        issuing_authority=eff_authority,
                        issue_date=eff_issue_date,
                        effective_date=eff_effective_date,
                        expiry_date=eff_expiry_date,
                        legal_status=eff_legal_status,
                        source=eff_source,
                        change_note=change_note or f"Xử lý {version_label} thất bại ở bước kiểm tra chunk.",
                        chunk_count=0,
                        qdrant_sync_status="failed",
                        error_message=err_msg,
                        uploaded_by_id=actor_user_id,
                        uploaded_by_name=actor_username,
                        created_at=now,
                    )
                )
                existing_doc.version_count = version_number
            self._log_event(
                db,
                file_path=rel_path,
                document_id=document_id,
                version_id=version_id,
                actor_username=actor_username,
                action="validate_chunks",
                status="error",
                message=err_msg,
                checksum=parsed.checksum,
            )
            db.commit()
            return IngestionFileResult(
                file_path=rel_path,
                document_id=document_id,
                version_id=version_id,
                version_number=version_number,
                version_status="FAILED",
                title=eff_title,
                action="error",
                status="error",
                message=err_msg,
            )

        needs_review = any(c.needs_review for c in chunks)
        review_note = (
            "Không nhận diện được cấu trúc Phần/Chương/Mục/Điều/Khoản/Điểm; đánh dấu cần kiểm tra thủ công (không tạo cấu trúc giả)."
            if needs_review
            else None
        )

        prev_active_chunks: list[LegalChunkORM] = []
        if is_update and existing_doc is not None:
            prev_active_chunks = db.execute(
                select(LegalChunkORM).where(
                    LegalChunkORM.document_id == document_id,
                    LegalChunkORM.is_active_version.is_(True),
                )
            ).scalars().all()
            diff_summary = self._compute_version_diff_summary(prev_active_chunks, chunks)
            doc_row = existing_doc
        else:
            diff_summary = {"initial_chunks": len(chunks)}
            doc_row = LegalDocumentORM(
                document_id=document_id,
                title=eff_title,
                document_number=eff_doc_num,
                document_type=eff_doc_type,
                issuing_authority=eff_authority,
                issue_date=eff_issue_date,
                effective_date=eff_effective_date,
                expiry_date=eff_expiry_date,
                status=eff_legal_status,
                source=eff_source,
                file_path=parsed.file_path,
                checksum=parsed.checksum,
                version=parsed.version or version_label,
                current_version_id=version_id,
                current_version_number=1,
                version_count=1,
                uploaded_by=actor_username,
                chunk_count=len(chunks),
                qdrant_sync_status="pending",
                qdrant_synced_chunks=0,
                needs_review=needs_review,
                review_note=review_note,
                last_error=None,
                ingestion_date=now,
                updated_at=now,
            )
            db.add(doc_row)
            db.flush()

        ver_row = DocumentVersionORM(
            version_id=version_id,
            document_id=document_id,
            version_number=version_number,
            version_label=version_label,
            status="PROCESSING",
            file_name=file_path.name,
            original_file_name=original_filename or file_path.name,
            storage_path=storage_rel,
            original_storage_path=orig_rel,
            checksum=parsed.checksum,
            raw_file_checksum=raw_chk,
            file_size_bytes=size_bytes,
            title=eff_title,
            document_number=eff_doc_num,
            document_type=eff_doc_type,
            issuing_authority=eff_authority,
            issue_date=eff_issue_date,
            effective_date=eff_effective_date,
            expiry_date=eff_expiry_date,
            legal_status=eff_legal_status,
            source=eff_source,
            change_note=change_note
            or (f"Cập nhật {version_label}" if is_update else "Tải lên tài liệu lần đầu (Version 1)"),
            change_summary_json=json.dumps(diff_summary, ensure_ascii=False),
            chunk_count=len(chunks),
            qdrant_sync_status="pending",
            qdrant_synced_chunks=0,
            uploaded_by_id=actor_user_id,
            uploaded_by_name=actor_username,
            created_at=now,
        )
        db.add(ver_row)

        # Lưu các chunk của phiên bản mới ở trạng thái chưa kích hoạt cho đến khi Qdrant xác nhận thành công
        new_chunk_orms: list[LegalChunkORM] = []
        for ch in chunks:
            c_orm = LegalChunkORM(
                chunk_id=ch.chunk_id,
                document_id=document_id,
                version_id=version_id,
                version_number=version_number,
                is_active_version=not is_update,  # Nếu bản cập nhật thì chỉ bật True sau khi Qdrant thành công
                chunk_index=ch.chunk_index,
                document_number=ch.document_number,
                document_title=ch.document_name,
                part=ch.part,
                chapter=ch.chapter,
                section=ch.section,
                article=ch.article,
                clause=ch.clause,
                point=ch.point,
                content=ch.content,
                source=ch.source,
                page_number=ch.page_number,
                effective_date=ch.effective_date,
                needs_review=ch.needs_review,
            )
            db.add(c_orm)
            new_chunk_orms.append(c_orm)
        db.flush()

        # 6. Tạo embedding tiếng Việt & lưu vào Qdrant theo version_id
        retriever = self.get_retriever()
        try:
            sync_res = retriever.upsert_document_chunks(
                document_id=document_id,
                chunks=chunks,
                version_id=version_id,
                version_number=version_number,
                activate=True,
            )

            # Kích hoạt Version mới & chuyển các Version ACTIVE trước đó sang SUPERSEDED (KHÔNG xóa chunk/file cũ!)
            if is_update:
                other_vers = db.execute(
                    select(DocumentVersionORM).where(
                        DocumentVersionORM.document_id == document_id,
                        DocumentVersionORM.version_id != version_id,
                    )
                ).scalars().all()
                for ov in other_vers:
                    if ov.status == "ACTIVE":
                        ov.status = "SUPERSEDED"
                for old_ch in prev_active_chunks:
                    old_ch.is_active_version = False
                for new_ch in new_chunk_orms:
                    new_ch.is_active_version = True

            ver_row.status = "ACTIVE"
            ver_row.qdrant_sync_status = "synced"
            ver_row.qdrant_synced_chunks = int(sync_res["synced_chunks"])
            ver_row.error_message = None
            ver_row.activated_at = datetime.now(timezone.utc)

            doc_row.title = eff_title
            doc_row.document_number = eff_doc_num
            doc_row.document_type = eff_doc_type
            doc_row.issuing_authority = eff_authority
            doc_row.issue_date = eff_issue_date
            doc_row.effective_date = eff_effective_date
            doc_row.expiry_date = eff_expiry_date
            doc_row.status = eff_legal_status
            doc_row.source = eff_source
            doc_row.checksum = parsed.checksum
            doc_row.version = parsed.version or version_label
            doc_row.current_version_id = version_id
            doc_row.current_version_number = version_number
            doc_row.version_count = version_number
            if actor_username and actor_username != "system":
                doc_row.uploaded_by = actor_username
            doc_row.chunk_count = len(chunks)
            doc_row.qdrant_sync_status = "synced"
            doc_row.qdrant_synced_chunks = int(sync_res["synced_chunks"])
            doc_row.embedding_model = str(sync_res["embedding_model"])
            doc_row.qdrant_collection = str(sync_res["collection"])
            doc_row.needs_review = needs_review
            doc_row.review_note = review_note
            doc_row.last_error = None
            doc_row.updated_at = datetime.now(timezone.utc)

            action_name: Any = "updated" if is_update else "ingested"
            msg = (
                f"{'Tạo ' + version_label + ' và kích hoạt' if is_update else 'Nạp mới (Version 1)'} thành công "
                f"'{doc_row.title}' ({len(chunks)} chunks đã xác minh trên Qdrant collection '{sync_res['collection']}')."
            )
            if needs_review:
                msg += " [Cảnh báo: chưa nhận diện được cấu trúc Điều/Khoản, cần kiểm tra.]"

            self._log_event(
                db,
                file_path=storage_rel,
                document_id=document_id,
                version_id=version_id,
                actor_username=actor_username,
                action=action_name,
                status="success",
                message=msg,
                checksum=parsed.checksum,
                chunk_count=len(chunks),
            )
            db.commit()
            return IngestionFileResult(
                file_path=rel_path,
                document_id=document_id,
                version_id=version_id,
                version_number=version_number,
                version_status="ACTIVE",
                title=doc_row.title,
                action=action_name,
                status="success",
                message=msg,
                chunk_count=len(chunks),
                qdrant_sync_status="synced",
                needs_review=needs_review,
            )
        except (QdrantConnectionError, EmbeddingError, Exception) as exc:
            ver_row.status = "FAILED"
            ver_row.qdrant_sync_status = "failed"
            ver_row.qdrant_synced_chunks = 0
            ver_row.error_message = str(exc)

            if is_update and existing_doc is not None:
                # BẢO TOÀN TUYỆT ĐỐI PHIÊN BẢN ĐANG HOẠT ĐỘNG (Mục 7.3):
                # Version 1 vẫn giữ nguyên ACTIVE, chunk cũ vẫn is_active_version=True, không mất dữ liệu đang chạy!
                for new_ch in new_chunk_orms:
                    new_ch.is_active_version = False
                existing_doc.version_count = version_number
                existing_doc.last_error = (
                    f"{version_label} xử lý thất bại ({exc}). Hệ thống vẫn giữ nguyên "
                    f"Version {existing_doc.current_version_number} đang hoạt động (ACTIVE)."
                )
                err_msg = existing_doc.last_error
            else:
                err_msg = f"Đã lưu văn bản (Version 1) vào DB nhưng đồng bộ Qdrant thất bại: {exc}"
                doc_row.qdrant_sync_status = "failed"
                doc_row.qdrant_synced_chunks = 0
                doc_row.last_error = str(exc)
                doc_row.updated_at = datetime.now(timezone.utc)

            logger.error("Qdrant sync error for document_id=%s (%s): %s", document_id, version_id, exc)
            self._log_event(
                db,
                file_path=storage_rel,
                document_id=document_id,
                version_id=version_id,
                actor_username=actor_username,
                action="qdrant_sync",
                status="error",
                message=err_msg,
                checksum=parsed.checksum,
                chunk_count=len(chunks),
            )
            db.commit()
            return IngestionFileResult(
                file_path=rel_path,
                document_id=document_id,
                version_id=version_id,
                version_number=version_number,
                version_status="FAILED",
                title=doc_row.title,
                action="error",
                status="error",
                message=err_msg,
                chunk_count=len(chunks),
                qdrant_sync_status="failed",
                needs_review=needs_review,
            )

    def _resync_existing_document_to_qdrant(
        self,
        db: Session,
        doc_row: LegalDocumentORM,
        rel_path: str,
        actor_username: str = "system",
    ) -> IngestionFileResult:
        ver_id = doc_row.current_version_id or f"{doc_row.document_id}-V001"
        ver_num = doc_row.current_version_number or 1
        chunk_rows = db.execute(
            select(LegalChunkORM)
            .where(
                LegalChunkORM.document_id == doc_row.document_id,
                LegalChunkORM.is_active_version.is_(True),
            )
            .order_by(LegalChunkORM.chunk_index)
        ).scalars().all()
        if not chunk_rows:
            chunk_rows = db.execute(
                select(LegalChunkORM)
                .where(LegalChunkORM.document_id == doc_row.document_id)
                .order_by(LegalChunkORM.chunk_index)
            ).scalars().all()

        chunks = [
            LegalDocumentChunk(
                chunk_id=r.chunk_id,
                document_id=r.document_id,
                version_id=r.version_id or ver_id,
                version_number=r.version_number or ver_num,
                document_name=r.document_title,
                document_number=r.document_number,
                document_type=doc_row.document_type,
                issuing_authority=doc_row.issuing_authority,
                issue_date=doc_row.issue_date,
                effective_date=r.effective_date,
                expiry_date=doc_row.expiry_date,
                document_status=doc_row.status,
                part=r.part,
                chapter=r.chapter,
                section=r.section,
                article=r.article,
                clause=r.clause,
                point=r.point,
                content=r.content,
                embedding_text=f"{r.document_title} | {r.chapter or ''} | {r.article or ''}\n{r.content}".strip(),
                source=r.source,
                source_file=Path(doc_row.file_path).name,
                page_number=r.page_number,
                chunk_index=r.chunk_index,
                needs_review=r.needs_review,
            )
            for r in chunk_rows
        ]
        retriever = self.get_retriever()
        ver_row = db.get(DocumentVersionORM, ver_id)
        try:
            sync_res = retriever.upsert_document_chunks(
                document_id=doc_row.document_id,
                chunks=chunks,
                version_id=ver_id,
                version_number=ver_num,
                activate=True,
            )
            doc_row.qdrant_sync_status = "synced"
            doc_row.qdrant_synced_chunks = int(sync_res["synced_chunks"])
            doc_row.embedding_model = str(sync_res["embedding_model"])
            doc_row.qdrant_collection = str(sync_res["collection"])
            doc_row.last_error = None
            doc_row.updated_at = datetime.now(timezone.utc)
            if ver_row is not None:
                ver_row.status = "ACTIVE"
                ver_row.qdrant_sync_status = "synced"
                ver_row.qdrant_synced_chunks = int(sync_res["synced_chunks"])
                ver_row.error_message = None
                ver_row.activated_at = datetime.now(timezone.utc)
            for r in chunk_rows:
                r.is_active_version = True

            msg = f"Đã đồng bộ lại thành công '{doc_row.title}' ({len(chunks)} chunks, {ver_row.version_label if ver_row else 'Version 1'}) lên Qdrant."
            self._log_event(
                db,
                file_path=rel_path,
                document_id=doc_row.document_id,
                version_id=ver_id,
                actor_username=actor_username,
                action="resync",
                status="success",
                message=msg,
                checksum=doc_row.checksum,
                chunk_count=len(chunks),
            )
            db.commit()
            return IngestionFileResult(
                file_path=rel_path,
                document_id=doc_row.document_id,
                version_id=ver_id,
                version_number=ver_num,
                version_status="ACTIVE",
                title=doc_row.title,
                action="updated",
                status="success",
                message=msg,
                chunk_count=len(chunks),
                qdrant_sync_status="synced",
                needs_review=doc_row.needs_review,
            )
        except Exception as exc:
            err_msg = f"Đồng bộ lại Qdrant thất bại cho '{doc_row.title}': {exc}"
            doc_row.qdrant_sync_status = "failed"
            doc_row.last_error = str(exc)
            if ver_row is not None:
                ver_row.qdrant_sync_status = "failed"
                ver_row.error_message = str(exc)
            self._log_event(
                db,
                file_path=rel_path,
                document_id=doc_row.document_id,
                version_id=ver_id,
                actor_username=actor_username,
                action="resync",
                status="error",
                message=err_msg,
                checksum=doc_row.checksum,
                chunk_count=len(chunks),
            )
            db.commit()
            return IngestionFileResult(
                file_path=rel_path,
                document_id=doc_row.document_id,
                version_id=ver_id,
                version_number=ver_num,
                version_status=ver_row.status if ver_row else "FAILED",
                title=doc_row.title,
                action="error",
                status="error",
                message=err_msg,
                chunk_count=len(chunks),
                qdrant_sync_status="failed",
                needs_review=doc_row.needs_review,
            )

    def scan_directory(
        self,
        db: Session,
        *,
        auto_ingest: bool = True,
        allow_update: bool = False,
        actor_username: str = "system",
    ) -> ScanAndIngestResponse:
        files = self._list_directory_files()
        dir_str = self._normalize_rel_path(self.documents_dir)

        if not files:
            return ScanAndIngestResponse(
                directory=dir_str,
                total_files_found=0,
                message=EMPTY_CORPUS_MESSAGE,
            )

        results: list[IngestionFileResult] = []
        for fpath in files:
            if auto_ingest:
                results.append(self.ingest_file(db, fpath, allow_update=allow_update, actor_username=actor_username))
            else:
                rel = self._normalize_rel_path(fpath)
                if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    results.append(
                        IngestionFileResult(
                            file_path=rel,
                            action="error",
                            status="error",
                            message=f"Định dạng '{fpath.suffix}' không được hỗ trợ (.txt, .json).",
                        )
                    )
                    continue
                try:
                    parsed = parse_legal_document_file(fpath, project_root=self._project_root)
                except LegalDocumentParseError as exc:
                    results.append(
                        IngestionFileResult(file_path=rel, action="error", status="error", message=str(exc))
                    )
                    continue

                dup = db.execute(
                    select(LegalDocumentORM).where(LegalDocumentORM.checksum == parsed.checksum)
                ).scalar_one_or_none()
                if dup is not None:
                    results.append(
                        IngestionFileResult(
                            file_path=rel,
                            document_id=dup.document_id,
                            version_id=dup.current_version_id,
                            version_number=dup.current_version_number,
                            title=dup.title,
                            action="skipped_duplicate",
                            status="skipped",
                            message="Đã nạp trước đó (trùng checksum).",
                            chunk_count=dup.chunk_count,
                            qdrant_sync_status=dup.qdrant_sync_status,
                        )
                    )
                else:
                    results.append(
                        IngestionFileResult(
                            file_path=rel,
                            title=parsed.title,
                            action="detected_new",
                            status="success",
                            message="Phát hiện tệp văn bản mới sẵn sàng nạp.",
                        )
                    )

        ingested = sum(1 for r in results if r.action == "ingested")
        updated = sum(1 for r in results if r.action == "updated")
        skipped = sum(1 for r in results if r.action == "skipped_duplicate")
        conflicts = sum(1 for r in results if r.action == "conflict_requires_update")
        errors = sum(1 for r in results if r.status == "error")

        summary_msg = (
            f"Quét thư mục hoàn tất ({len(files)} tệp): "
            f"nạp mới {ingested}, tạo phiên bản mới {updated}, bỏ qua trùng lặp {skipped}, "
            f"cần xác nhận cập nhật {conflicts}, lỗi {errors}."
        )
        return ScanAndIngestResponse(
            directory=dir_str,
            total_files_found=len(files),
            ingested_count=ingested,
            updated_count=updated,
            skipped_duplicate_count=skipped,
            conflict_count=conflicts,
            error_count=errors,
            results=results,
            message=summary_msg,
        )

    def resolve_target_file(self, file_path_str: str) -> Path:
        candidate = Path(file_path_str)
        if not candidate.is_absolute():
            if (self.documents_dir / candidate).exists():
                candidate = self.documents_dir / candidate
            elif (self._project_root / candidate).exists():
                candidate = self._project_root / candidate
            else:
                candidate = self.documents_dir / candidate.name

        resolved_dir = self.documents_dir.resolve()
        resolved_target = candidate.resolve()
        try:
            resolved_target.relative_to(resolved_dir)
        except ValueError as exc:
            raise ValueError("Đường dẫn tệp phải nằm trong thư mục data/legal_documents/.") from exc
        return resolved_target

    def save_uploaded_legal_file(
        self,
        db: Session,
        filename: str,
        content: bytes,
        *,
        allow_update: bool = False,
        target_document_id: str | None = None,
        metadata_overrides: dict[str, Any] | None = None,
        change_note: str = "",
        actor_user_id: str | None = None,
        actor_username: str = "system",
        original_filename: str | None = None,
        original_bytes: bytes | None = None,
    ) -> IngestionFileResult:
        """
        Tiếp nhận tệp tải lên và nạp theo cơ chế bất biến:
        - Kiểm tra định dạng, dung lượng, tệp rỗng.
        - TUYỆT ĐỐI KHÔNG ghi đè tệp vật lý cũ trong `data/legal_documents/`.
        - Nếu tên tệp đã tồn tại với nội dung khác và được phép cập nhật (`allow_update=True` hoặc `target_document_id`),
          hệ thống lưu tệp mới vào thư mục phiên bản riêng biệt và tạo Version 2, 3...
        """
        safe_name = _sanitize_filename(filename)
        suffix = Path(safe_name).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            msg = f"Định dạng tệp '{suffix or '(không có đuôi)'}' không được hỗ trợ. Chỉ chấp nhận .txt và .json."
            self._log_event(db, file_path=safe_name, actor_username=actor_username, action="upload", status="error", message=msg)
            db.commit()
            raise LegalDocumentParseError(msg)

        if not content or not content.strip():
            msg = f"Tệp '{original_filename or safe_name}' rỗng, không có nội dung để nạp."
            self._log_event(db, file_path=safe_name, actor_username=actor_username, action="upload", status="error", message=msg)
            db.commit()
            raise LegalDocumentParseError(msg)

        max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
        check_size = len(original_bytes) if original_bytes is not None else len(content)
        if check_size > max_bytes:
            msg = f"Dung lượng tệp ({check_size / (1024 * 1024):.1f} MB) vượt quá giới hạn cho phép ({get_settings().max_upload_size_mb} MB)."
            self._log_event(db, file_path=safe_name, actor_username=actor_username, action="upload", status="error", message=msg)
            db.commit()
            raise LegalDocumentParseError(msg)

        canonical_target = self.documents_dir / safe_name

        if canonical_target.exists():
            old_bytes = canonical_target.read_bytes()
            if old_bytes == content:
                # File trùng y hệt -> gọi ingest_file để trả kết quả skipped_duplicate hoặc resync nếu lỗi Qdrant trước đó
                return self.ingest_file(
                    db,
                    canonical_target,
                    allow_update=allow_update,
                    target_document_id=target_document_id,
                    metadata_overrides=metadata_overrides,
                    change_note=change_note,
                    actor_user_id=actor_user_id,
                    actor_username=actor_username,
                    original_filename=original_filename,
                    original_bytes=original_bytes,
                )

            # Nội dung khác với file cùng tên trên đĩa
            if not allow_update and not target_document_id:
                rel = self._normalize_rel_path(canonical_target)
                existing_by_path = db.execute(
                    select(LegalDocumentORM).where(LegalDocumentORM.file_path == rel)
                ).scalar_one_or_none()
                msg = (
                    f"Tệp '{safe_name}' đã tồn tại với nội dung khác. "
                    f"Hệ thống không ghi đè tệp cũ; hãy bật tùy chọn tạo phiên bản mới (allow_update=true) hoặc chọn văn bản cần cập nhật."
                )
                self._log_event(
                    db,
                    file_path=rel,
                    document_id=existing_by_path.document_id if existing_by_path else None,
                    actor_username=actor_username,
                    action="conflict",
                    status="conflict",
                    message=msg,
                )
                db.commit()
                return IngestionFileResult(
                    file_path=rel,
                    document_id=existing_by_path.document_id if existing_by_path else None,
                    version_id=existing_by_path.current_version_id if existing_by_path else None,
                    version_number=existing_by_path.current_version_number if existing_by_path else None,
                    action="conflict_requires_update",
                    status="conflict",
                    message=msg,
                )

            # KHÔNG GHI ĐÈ canonical_target! Lưu bản tải lên vào thư mục staging phiên bản riêng biệt
            resolved_doc_id = target_document_id
            if not resolved_doc_id:
                rel_canonical = self._normalize_rel_path(canonical_target)
                matched = db.execute(
                    select(LegalDocumentORM).where(LegalDocumentORM.file_path == rel_canonical)
                ).scalar_one_or_none()
                if matched:
                    resolved_doc_id = matched.document_id

            staging_dir = self.versions_dir / "_incoming"
            staging_dir.mkdir(parents=True, exist_ok=True)
            staged_file = staging_dir / f"{uuid.uuid4().hex[:8]}_{safe_name}"
            staged_file.write_bytes(content)
            try:
                return self.ingest_file(
                    db,
                    staged_file,
                    allow_update=True,
                    target_document_id=resolved_doc_id,
                    metadata_overrides=metadata_overrides,
                    change_note=change_note,
                    actor_user_id=actor_user_id,
                    actor_username=actor_username,
                    original_filename=original_filename,
                    original_bytes=original_bytes,
                )
            finally:
                if staged_file.exists():
                    try:
                        staged_file.unlink()
                    except Exception:
                        pass

        # Nếu là bản cập nhật đích danh một văn bản có sẵn (kể cả khi tên file mới khác tên file cũ) -> không ghi vào thư mục gốc nếu không cần, dùng staging bất biến
        if target_document_id:
            staging_dir = self.versions_dir / "_incoming"
            staging_dir.mkdir(parents=True, exist_ok=True)
            staged_file = staging_dir / f"{uuid.uuid4().hex[:8]}_{safe_name}"
            staged_file.write_bytes(content)
            try:
                return self.ingest_file(
                    db,
                    staged_file,
                    allow_update=True,
                    target_document_id=target_document_id,
                    metadata_overrides=metadata_overrides,
                    change_note=change_note,
                    actor_user_id=actor_user_id,
                    actor_username=actor_username,
                    original_filename=original_filename,
                    original_bytes=original_bytes,
                )
            finally:
                if staged_file.exists():
                    try:
                        staged_file.unlink()
                    except Exception:
                        pass

        # Văn bản hoàn toàn mới -> lưu vào thư mục kho gốc và tạo bản chụp bất biến Version 1
        canonical_target.write_bytes(content)
        return self.ingest_file(
            db,
            canonical_target,
            allow_update=allow_update,
            metadata_overrides=metadata_overrides,
            change_note=change_note,
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            original_filename=original_filename,
            original_bytes=original_bytes,
        )

    # -----------------------------------------------------------------------
    # Version Management Operations (Section 7.5, 7.6, 7.7)
    # -----------------------------------------------------------------------
    @staticmethod
    def _to_version_item(v: DocumentVersionORM) -> DocumentVersionItem:
        try:
            summary = json.loads(v.change_summary_json or "{}")
        except Exception:
            summary = {}
        return DocumentVersionItem(
            version_id=v.version_id,
            document_id=v.document_id,
            version_number=v.version_number,
            version_label=v.version_label,
            status=v.status,  # type: ignore[arg-type]
            file_name=v.file_name,
            original_file_name=v.original_file_name,
            storage_path=v.storage_path,
            checksum=v.checksum,
            raw_file_checksum=v.raw_file_checksum,
            file_size_bytes=v.file_size_bytes,
            title=v.title,
            document_number=v.document_number,
            document_type=v.document_type,
            issuing_authority=v.issuing_authority,
            issue_date=v.issue_date,
            effective_date=v.effective_date,
            expiry_date=v.expiry_date,
            legal_status=v.legal_status,
            source=v.source,
            change_note=v.change_note or "",
            change_summary=summary,
            chunk_count=v.chunk_count,
            qdrant_sync_status=v.qdrant_sync_status,
            qdrant_synced_chunks=v.qdrant_synced_chunks,
            error_message=v.error_message,
            uploaded_by_id=v.uploaded_by_id,
            uploaded_by_name=v.uploaded_by_name or "system",
            restored_from_version_id=v.restored_from_version_id,
            created_at=v.created_at,
            activated_at=v.activated_at,
        )

    def list_document_versions(self, db: Session, document_id: str) -> DocumentVersionListResponse | None:
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None
        rows = db.execute(
            select(DocumentVersionORM)
            .where(DocumentVersionORM.document_id == document_id)
            .order_by(desc(DocumentVersionORM.version_number))
        ).scalars().all()
        return DocumentVersionListResponse(
            document_id=doc.document_id,
            document_title=doc.title,
            document_number=doc.document_number,
            current_version_id=doc.current_version_id,
            current_version_number=doc.current_version_number or 1,
            total_versions=len(rows),
            items=[self._to_version_item(r) for r in rows],
        )

    def list_all_versions(
        self,
        db: Session,
        *,
        status: str | None = None,
        limit: int = 200,
    ) -> list[DocumentVersionItem]:
        stmt = select(DocumentVersionORM).order_by(desc(DocumentVersionORM.created_at)).limit(limit)
        if status and status.strip():
            stmt = (
                select(DocumentVersionORM)
                .where(DocumentVersionORM.status == status.strip().upper())
                .order_by(desc(DocumentVersionORM.created_at))
                .limit(limit)
            )
        rows = db.execute(stmt).scalars().all()
        return [self._to_version_item(r) for r in rows]

    def compare_versions(
        self,
        db: Session,
        document_id: str,
        base_version_id: str,
        target_version_id: str,
    ) -> DocumentVersionCompareResponse | None:
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None
        base_ver = db.get(DocumentVersionORM, base_version_id)
        target_ver = db.get(DocumentVersionORM, target_version_id)
        if base_ver is None or target_ver is None:
            raise ValueError("Không tìm thấy phiên bản cần so sánh.")
        if base_ver.document_id != document_id or target_ver.document_id != document_id:
            raise ValueError("Hai phiên bản phải thuộc cùng một tài liệu pháp luật.")

        base_chunks = db.execute(
            select(LegalChunkORM)
            .where(LegalChunkORM.document_id == document_id, LegalChunkORM.version_id == base_version_id)
            .order_by(LegalChunkORM.chunk_index)
        ).scalars().all()
        target_chunks = db.execute(
            select(LegalChunkORM)
            .where(LegalChunkORM.document_id == document_id, LegalChunkORM.version_id == target_version_id)
            .order_by(LegalChunkORM.chunk_index)
        ).scalars().all()

        def _group_chunks(rows: list[LegalChunkORM]) -> dict[str, str]:
            grouped: dict[str, list[str]] = {}
            for r in rows:
                key = " · ".join(p for p in [r.article, r.clause, r.point] if p) or f"Đoạn #{r.chunk_index}"
                grouped.setdefault(key, []).append(r.content)
            return {k: "\n".join(v) for k, v in grouped.items()}

        base_map = _group_chunks(base_chunks)
        target_map = _group_chunks(target_chunks)
        all_keys = list(dict.fromkeys(list(base_map.keys()) + list(target_map.keys())))

        diffs: list[VersionArticleDiffItem] = []
        added_cnt = removed_cnt = modified_cnt = unchanged_cnt = 0
        for key in all_keys:
            b_txt = base_map.get(key)
            t_txt = target_map.get(key)
            if b_txt is None and t_txt is not None:
                added_cnt += 1
                diffs.append(
                    VersionArticleDiffItem(
                        article_key=key,
                        change_type="added",
                        base_excerpt=None,
                        target_excerpt=t_txt[:400],
                    )
                )
            elif b_txt is not None and t_txt is None:
                removed_cnt += 1
                diffs.append(
                    VersionArticleDiffItem(
                        article_key=key,
                        change_type="removed",
                        base_excerpt=b_txt[:400],
                        target_excerpt=None,
                    )
                )
            elif b_txt != t_txt:
                modified_cnt += 1
                diffs.append(
                    VersionArticleDiffItem(
                        article_key=key,
                        change_type="modified",
                        base_excerpt=(b_txt or "")[:400],
                        target_excerpt=(t_txt or "")[:400],
                    )
                )
            else:
                unchanged_cnt += 1

        meta_fields = [
            ("title", "Tên tài liệu"),
            ("document_number", "Số hiệu"),
            ("document_type", "Loại văn bản"),
            ("issuing_authority", "Cơ quan ban hành"),
            ("issue_date", "Ngày ban hành"),
            ("effective_date", "Ngày có hiệu lực"),
            ("expiry_date", "Ngày hết hiệu lực"),
            ("legal_status", "Trạng thái pháp lý"),
        ]
        meta_changes: list[dict[str, Any]] = []
        for field_key, label in meta_fields:
            old_v = getattr(base_ver, field_key)
            new_v = getattr(target_ver, field_key)
            if old_v != new_v:
                meta_changes.append({"field": field_key, "label": label, "base": old_v, "target": new_v})

        base_lines = "\n".join(r.content for r in base_chunks).splitlines()
        target_lines = "\n".join(r.content for r in target_chunks).splitlines()
        unified = "\n".join(
            list(
                difflib.unified_diff(
                    base_lines[:400],
                    target_lines[:400],
                    fromfile=base_ver.version_label,
                    tofile=target_ver.version_label,
                    lineterm="",
                )
            )[:120]
        )

        return DocumentVersionCompareResponse(
            document_id=document_id,
            document_title=doc.title,
            base_version=self._to_version_item(base_ver),
            target_version=self._to_version_item(target_ver),
            checksum_identical=(base_ver.checksum == target_ver.checksum),
            chunk_delta=target_ver.chunk_count - base_ver.chunk_count,
            added_count=added_cnt,
            removed_count=removed_cnt,
            modified_count=modified_cnt,
            unchanged_count=unchanged_cnt,
            metadata_changes=meta_changes,
            article_diffs=diffs[:60],
            unified_diff_preview=unified,
        )

    def restore_version(
        self,
        db: Session,
        document_id: str,
        target_version_id: str,
        *,
        reason: str = "Khôi phục phiên bản cũ theo yêu cầu quản trị viên",
        actor_username: str = "admin",
    ) -> DocumentVersionRestoreResponse:
        """
        Khôi phục (Rollback) một phiên bản cũ (vd: từ Version 3 quay về Version 1):
        - Kiểm tra Version 1 còn hợp lệ và có đầy đủ chunk/vector.
        - Kích hoạt lại Version 1 (ACTIVE), đặt các phiên bản đang ACTIVE khác thành SUPERSEDED.
        - TUYỆT ĐỐI KHÔNG xóa Version 2 hay Version 3.
        - Đồng bộ Qdrant để RAG truy xuất đúng Version 1 vừa được kích hoạt.
        """
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            raise LookupError("Không tìm thấy văn bản pháp luật.")
        target_ver = db.get(DocumentVersionORM, target_version_id)
        if target_ver is None or target_ver.document_id != document_id:
            raise LookupError("Không tìm thấy phiên bản cần khôi phục.")
        if target_ver.status in {"PROCESSING", "PENDING"}:
            raise ValueError(f"Không thể khôi phục phiên bản đang ở trạng thái {target_ver.status}.")

        target_chunks = db.execute(
            select(LegalChunkORM)
            .where(LegalChunkORM.document_id == document_id, LegalChunkORM.version_id == target_version_id)
            .order_by(LegalChunkORM.chunk_index)
        ).scalars().all()

        if not target_chunks:
            stored_file = self._resolve_stored_path(target_ver.storage_path)
            if not stored_file.exists():
                raise ValueError("Phiên bản cần khôi phục không còn dữ liệu chunk và không tìm thấy tệp lưu trữ gốc.")
            parsed = parse_legal_document_file(stored_file, project_root=self._project_root)
            rebuilt = self._build_chunks_for_parsed(
                parsed,
                document_id=document_id,
                filename=target_ver.file_name,
                version_id=target_version_id,
                version_number=target_ver.version_number,
            )
            if not rebuilt:
                raise ValueError("Không thể phân tích lại nội dung của phiên bản cần khôi phục.")
            for ch in rebuilt:
                c_orm = LegalChunkORM(
                    chunk_id=ch.chunk_id,
                    document_id=document_id,
                    version_id=target_version_id,
                    version_number=target_ver.version_number,
                    is_active_version=False,
                    chunk_index=ch.chunk_index,
                    document_number=ch.document_number,
                    document_title=ch.document_name,
                    part=ch.part,
                    chapter=ch.chapter,
                    section=ch.section,
                    article=ch.article,
                    clause=ch.clause,
                    point=ch.point,
                    content=ch.content,
                    source=ch.source,
                    page_number=ch.page_number,
                    effective_date=ch.effective_date,
                    needs_review=ch.needs_review,
                )
                db.add(c_orm)
                target_chunks.append(c_orm)
            db.flush()

        # Đảm bảo Qdrant có đầy đủ vector của phiên bản được khôi phục và kích hoạt đúng phiên bản đó
        retriever = self.get_retriever()
        existing_q_count = retriever.count_version_vectors(document_id, target_version_id)
        if existing_q_count == len(target_chunks) and existing_q_count > 0:
            synced_cnt = retriever.activate_version_vectors(document_id, target_version_id)
        else:
            q_chunks = [
                LegalDocumentChunk(
                    chunk_id=r.chunk_id,
                    document_id=r.document_id,
                    version_id=target_version_id,
                    version_number=target_ver.version_number,
                    document_name=target_ver.title,
                    document_number=target_ver.document_number,
                    document_type=target_ver.document_type,
                    issuing_authority=target_ver.issuing_authority,
                    issue_date=target_ver.issue_date,
                    effective_date=r.effective_date or target_ver.effective_date,
                    expiry_date=target_ver.expiry_date,
                    document_status=target_ver.legal_status,
                    part=r.part,
                    chapter=r.chapter,
                    section=r.section,
                    article=r.article,
                    clause=r.clause,
                    point=r.point,
                    content=r.content,
                    embedding_text=f"{target_ver.title} | {r.chapter or ''} | {r.article or ''}\n{r.content}".strip(),
                    source=r.source or target_ver.source,
                    source_file=target_ver.file_name,
                    page_number=r.page_number,
                    chunk_index=r.chunk_index,
                    needs_review=r.needs_review,
                )
                for r in target_chunks
            ]
            sync_res = retriever.upsert_document_chunks(
                document_id=document_id,
                chunks=q_chunks,
                version_id=target_version_id,
                version_number=target_ver.version_number,
                activate=True,
            )
            synced_cnt = int(sync_res["synced_chunks"])

        prev_active_id = doc.current_version_id
        now = datetime.now(timezone.utc)

        # Cập nhật trạng thái tất cả phiên bản của tài liệu (KHÔNG XÓA phiên bản mới hơn!)
        all_vers = db.execute(
            select(DocumentVersionORM).where(DocumentVersionORM.document_id == document_id)
        ).scalars().all()
        for v in all_vers:
            if v.version_id == target_version_id:
                v.status = "ACTIVE"
                v.qdrant_sync_status = "synced"
                v.qdrant_synced_chunks = synced_cnt
                v.error_message = None
                v.activated_at = now
                if reason:
                    v.change_note = f"{v.change_note} | [Khôi phục: {reason}]".strip(" |")
            elif v.status == "ACTIVE":
                v.status = "SUPERSEDED"

        # Cập nhật cờ is_active_version trên bảng chunk
        all_doc_chunks = db.execute(
            select(LegalChunkORM).where(LegalChunkORM.document_id == document_id)
        ).scalars().all()
        for ch in all_doc_chunks:
            ch.is_active_version = ch.version_id == target_version_id

        # Đồng bộ lại bản ghi đại diện LegalDocumentORM
        doc.title = target_ver.title
        doc.document_number = target_ver.document_number
        doc.document_type = target_ver.document_type
        doc.issuing_authority = target_ver.issuing_authority
        doc.issue_date = target_ver.issue_date
        doc.effective_date = target_ver.effective_date
        doc.expiry_date = target_ver.expiry_date
        doc.status = target_ver.legal_status
        doc.source = target_ver.source
        doc.checksum = target_ver.checksum
        doc.version = target_ver.version_label
        doc.current_version_id = target_ver.version_id
        doc.current_version_number = target_ver.version_number
        doc.version_count = len(all_vers)
        doc.chunk_count = len(target_chunks)
        doc.qdrant_sync_status = "synced"
        doc.qdrant_synced_chunks = synced_cnt
        doc.last_error = None
        doc.updated_at = now

        msg = (
            f"Đã khôi phục và kích hoạt '{target_ver.version_label}' cho văn bản '{doc.title}' "
            f"(giữ nguyên đầy đủ {len(all_vers)} phiên bản lịch sử; {synced_cnt} chunks đang hoạt động trên Qdrant). Lý do: {reason}"
        )
        self._log_event(
            db,
            file_path=target_ver.storage_path,
            document_id=document_id,
            version_id=target_version_id,
            actor_username=actor_username,
            action="restore_version",
            status="success",
            message=msg,
            checksum=target_ver.checksum,
            chunk_count=len(target_chunks),
        )
        db.commit()

        return DocumentVersionRestoreResponse(
            status="restored",
            document_id=document_id,
            restored_version_id=target_version_id,
            restored_version_number=target_ver.version_number,
            previous_active_version_id=prev_active_id,
            qdrant_synced_chunks=synced_cnt,
            message=msg,
        )

    def retry_failed_version(
        self,
        db: Session,
        document_id: str,
        version_id: str,
        *,
        actor_username: str = "admin",
    ) -> IngestionFileResult:
        """Cho phép Admin thử xử lý và đồng bộ lại một phiên bản từng bị lỗi (FAILED / PENDING)."""
        doc = db.get(LegalDocumentORM, document_id)
        ver = db.get(DocumentVersionORM, version_id)
        if doc is None or ver is None or ver.document_id != document_id:
            raise LookupError("Không tìm thấy tài liệu hoặc phiên bản cần thử lại.")

        ver_chunks = db.execute(
            select(LegalChunkORM)
            .where(LegalChunkORM.document_id == document_id, LegalChunkORM.version_id == version_id)
            .order_by(LegalChunkORM.chunk_index)
        ).scalars().all()

        if not ver_chunks:
            stored = self._resolve_stored_path(ver.storage_path)
            if not stored.exists():
                raise LegalDocumentParseError("Không tìm thấy tệp lưu trữ của phiên bản này để xử lý lại.")
            parsed = parse_legal_document_file(stored, project_root=self._project_root)
            built = self._build_chunks_for_parsed(
                parsed,
                document_id=document_id,
                filename=ver.file_name,
                version_id=version_id,
                version_number=ver.version_number,
            )
            valid, errs = validate_chunks(parsed.content, built)
            if not valid:
                ver.status = "FAILED"
                ver.error_message = "; ".join(errs)
                db.commit()
                return IngestionFileResult(
                    file_path=ver.storage_path,
                    document_id=document_id,
                    version_id=version_id,
                    version_number=ver.version_number,
                    version_status="FAILED",
                    title=ver.title,
                    action="error",
                    status="error",
                    message=ver.error_message,
                )
            for ch in built:
                c_orm = LegalChunkORM(
                    chunk_id=ch.chunk_id,
                    document_id=document_id,
                    version_id=version_id,
                    version_number=ver.version_number,
                    is_active_version=False,
                    chunk_index=ch.chunk_index,
                    document_number=ch.document_number,
                    document_title=ch.document_name,
                    part=ch.part,
                    chapter=ch.chapter,
                    section=ch.section,
                    article=ch.article,
                    clause=ch.clause,
                    point=ch.point,
                    content=ch.content,
                    source=ch.source,
                    page_number=ch.page_number,
                    effective_date=ch.effective_date,
                    needs_review=ch.needs_review,
                )
                db.add(c_orm)
                ver_chunks.append(c_orm)
            ver.chunk_count = len(ver_chunks)
            db.flush()

        res = self.restore_version(
            db,
            document_id=document_id,
            target_version_id=version_id,
            reason="Xử lý lại thành công phiên bản lỗi",
            actor_username=actor_username,
        )
        return IngestionFileResult(
            file_path=ver.storage_path,
            document_id=document_id,
            version_id=version_id,
            version_number=ver.version_number,
            version_status="ACTIVE",
            title=doc.title,
            action="updated",
            status="success",
            message=res.message,
            chunk_count=len(ver_chunks),
            qdrant_sync_status="synced",
            needs_review=doc.needs_review,
        )

    def update_legal_status(
        self,
        db: Session,
        document_id: str,
        *,
        legal_status: str,
        effective_date: str | None = None,
        expiry_date: str | None = None,
        note: str = "",
        actor_username: str = "admin",
    ) -> LegalDocumentSummary | None:
        """
        Cập nhật trạng thái hiệu lực pháp lý (Còn hiệu lực / Hết hiệu lực / Hết hiệu lực một phần /
        Bị sửa đổi, bổ sung / Ngừng sử dụng) tách biệt hoàn toàn với phiên bản tệp dữ liệu.
        Không xóa văn bản cũ.
        """
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None

        old_status = doc.status or "Chưa xác định"
        doc.status = legal_status.strip()
        if effective_date is not None and effective_date.strip():
            norm_eff = normalize_date_str(effective_date)
            if norm_eff is None:
                raise LegalDocumentParseError(f"Ngày hiệu lực không hợp lệ: '{effective_date}'.")
            doc.effective_date = norm_eff
        if expiry_date is not None and expiry_date.strip():
            norm_exp = normalize_date_str(expiry_date)
            if norm_exp is None:
                raise LegalDocumentParseError(f"Ngày hết hiệu lực không hợp lệ: '{expiry_date}'.")
            doc.expiry_date = norm_exp
        doc.updated_at = datetime.now(timezone.utc)

        if doc.current_version_id:
            cur_ver = db.get(DocumentVersionORM, doc.current_version_id)
            if cur_ver is not None:
                cur_ver.legal_status = doc.status
                cur_ver.effective_date = doc.effective_date
                cur_ver.expiry_date = doc.expiry_date

        retriever = self.get_retriever()
        retriever.update_document_payload_metadata(
            document_id,
            {
                "legal_status": doc.status,
                "document_status": doc.status,
                "effective_date": doc.effective_date,
                "expiry_date": doc.expiry_date,
            },
        )

        msg = (
            f"Cập nhật trạng thái pháp lý cho '{doc.title}': '{old_status}' → '{doc.status}'"
            + (f" ({note})" if note else "")
        )
        self._log_event(
            db,
            file_path=doc.file_path,
            document_id=document_id,
            version_id=doc.current_version_id,
            actor_username=actor_username,
            action="legal_status_updated",
            status="success",
            message=msg,
            checksum=doc.checksum,
            chunk_count=doc.chunk_count,
        )
        db.commit()
        db.refresh(doc)
        return self._to_summary(doc)

    def resolve_version_download_path(
        self,
        db: Session,
        document_id: str,
        version_id: str | None = None,
    ) -> tuple[Path, str] | None:
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None
        target_vid = version_id or doc.current_version_id
        ver = db.get(DocumentVersionORM, target_vid) if target_vid else None

        if ver is not None:
            # Ưu tiên trả về tệp gốc nếu Admin từng upload .pdf/.docx, hoặc tệp chuẩn hóa của phiên bản
            if ver.original_storage_path:
                orig_p = self._resolve_stored_path(ver.original_storage_path)
                if orig_p.exists() and orig_p.is_file():
                    return orig_p, f"v{ver.version_number}_{ver.original_file_name or orig_p.name}"
            snap_p = self._resolve_stored_path(ver.storage_path)
            if snap_p.exists() and snap_p.is_file():
                return snap_p, f"v{ver.version_number}_{ver.file_name}"

        fallback_p = self._resolve_stored_path(doc.file_path)
        if fallback_p.exists() and fallback_p.is_file():
            return fallback_p, fallback_p.name
        return None

    # -----------------------------------------------------------------------
    # Standard Queries & Helpers
    # -----------------------------------------------------------------------
    @staticmethod
    def _to_summary(row: LegalDocumentORM) -> LegalDocumentSummary:
        return LegalDocumentSummary(
            document_id=row.document_id,
            title=row.title,
            document_number=row.document_number,
            document_type=row.document_type,
            issuing_authority=row.issuing_authority,
            issue_date=row.issue_date,
            effective_date=row.effective_date,
            expiry_date=row.expiry_date,
            status=row.status,
            source=row.source,
            file_path=row.file_path,
            checksum=row.checksum,
            ingestion_date=row.ingestion_date,
            updated_at=row.updated_at,
            version=row.version,
            current_version_id=row.current_version_id,
            current_version_number=row.current_version_number or 1,
            version_count=row.version_count or 1,
            uploaded_by=row.uploaded_by or "system",
            chunk_count=row.chunk_count,
            qdrant_sync_status=row.qdrant_sync_status,
            qdrant_synced_chunks=row.qdrant_synced_chunks,
            embedding_model=row.embedding_model,
            qdrant_collection=row.qdrant_collection,
            needs_review=row.needs_review,
            review_note=row.review_note,
            last_error=row.last_error,
        )

    @staticmethod
    def _to_chunk(row: LegalChunkORM) -> LegalChunk:
        return LegalChunk(
            chunk_id=row.chunk_id,
            document_id=row.document_id,
            version_id=row.version_id,
            version_number=row.version_number or 1,
            is_active_version=bool(row.is_active_version),
            document_number=row.document_number,
            document_title=row.document_title,
            part=row.part,
            chapter=row.chapter,
            section=row.section,
            article=row.article,
            clause=row.clause,
            point=row.point,
            content=row.content,
            source=row.source,
            page_number=row.page_number,
            effective_date=row.effective_date,
            chunk_index=row.chunk_index,
            needs_review=row.needs_review,
        )

    def list_documents(
        self,
        db: Session,
        *,
        search: str | None = None,
        document_type: str | None = None,
        issuing_authority: str | None = None,
        status: str | None = None,
        qdrant_sync_status: str | None = None,
    ) -> LegalDocumentListResponse:
        all_rows = db.execute(
            select(LegalDocumentORM).order_by(desc(LegalDocumentORM.ingestion_date))
        ).scalars().all()
        total_vers = db.query(DocumentVersionORM).count()

        dir_files = self._list_directory_files()
        known_paths = {r.file_path for r in all_rows}
        pending_files = sum(1 for f in dir_files if self._normalize_rel_path(f) not in known_paths)

        all_types = sorted({r.document_type for r in all_rows if r.document_type})
        all_authorities = sorted({r.issuing_authority for r in all_rows if r.issuing_authority})
        all_statuses = sorted({r.status for r in all_rows if r.status})

        if not all_rows:
            return LegalDocumentListResponse(
                loaded=False,
                total_documents=0,
                total_versions=0,
                total_chunks=0,
                synced_documents=0,
                failed_documents=0,
                pending_files_in_dir=pending_files,
                document_types=[],
                issuing_authorities=[],
                statuses=[],
                items=[],
                note=EMPTY_CORPUS_MESSAGE,
            )

        filtered = list(all_rows)
        if document_type and document_type.strip():
            dt = document_type.strip().lower()
            filtered = [r for r in filtered if (r.document_type or "chưa xác định").lower() == dt]

        if issuing_authority and issuing_authority.strip():
            ia = issuing_authority.strip().lower()
            filtered = [r for r in filtered if (r.issuing_authority or "chưa xác định").lower() == ia]

        if status and status.strip():
            st = status.strip().lower()
            filtered = [r for r in filtered if (r.status or "chưa xác định").lower() == st]

        if qdrant_sync_status and qdrant_sync_status.strip():
            qs = qdrant_sync_status.strip().lower()
            filtered = [r for r in filtered if (r.qdrant_sync_status or "").lower() == qs]

        if search and search.strip():
            term = search.strip().lower()
            filtered = [
                r
                for r in filtered
                if term in r.title.lower()
                or (r.document_number and term in r.document_number.lower())
                or (r.issuing_authority and term in r.issuing_authority.lower())
                or (r.document_type and term in r.document_type.lower())
                or term in r.file_path.lower()
            ]

        synced_cnt = sum(1 for r in all_rows if r.qdrant_sync_status == "synced")
        failed_cnt = sum(1 for r in all_rows if r.qdrant_sync_status == "failed")
        total_chunks_filtered = sum(r.chunk_count for r in filtered)

        return LegalDocumentListResponse(
            loaded=True,
            total_documents=len(filtered),
            total_versions=max(total_vers, len(all_rows)),
            total_chunks=total_chunks_filtered,
            synced_documents=synced_cnt,
            failed_documents=failed_cnt,
            pending_files_in_dir=pending_files,
            document_types=all_types,
            issuing_authorities=all_authorities,
            statuses=all_statuses,
            items=[self._to_summary(r) for r in filtered],
            note=(
                f"Đang quản lý {len(all_rows)} văn bản pháp luật thực tế với {max(total_vers, len(all_rows))} phiên bản dữ liệu "
                f"({synced_cnt} đồng bộ Qdrant thành công, {failed_cnt} lỗi)."
            ),
        )

    def get_document_detail(
        self,
        db: Session,
        document_id: str,
        *,
        version_id: str | None = None,
    ) -> LegalDocumentDetailResponse | None:
        row = db.get(LegalDocumentORM, document_id)
        if row is None:
            return None
        if version_id:
            chunk_rows = db.execute(
                select(LegalChunkORM)
                .where(LegalChunkORM.document_id == document_id, LegalChunkORM.version_id == version_id)
                .order_by(LegalChunkORM.chunk_index)
            ).scalars().all()
        else:
            chunk_rows = db.execute(
                select(LegalChunkORM)
                .where(LegalChunkORM.document_id == document_id, LegalChunkORM.is_active_version.is_(True))
                .order_by(LegalChunkORM.chunk_index)
            ).scalars().all()

        ver_rows = db.execute(
            select(DocumentVersionORM)
            .where(DocumentVersionORM.document_id == document_id)
            .order_by(desc(DocumentVersionORM.version_number))
        ).scalars().all()

        summary = self._to_summary(row)
        return LegalDocumentDetailResponse(
            **summary.model_dump(),
            chunks=[self._to_chunk(c) for c in chunk_rows],
            versions=[self._to_version_item(v) for v in ver_rows],
        )

    def get_document_chunks(
        self,
        db: Session,
        document_id: str,
        *,
        version_id: str | None = None,
        search: str | None = None,
        article: str | None = None,
    ) -> LegalDocumentChunksResponse | None:
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None

        resolved_ver_id = version_id or doc.current_version_id
        resolved_ver_num = doc.current_version_number or 1
        if version_id:
            ver_obj = db.get(DocumentVersionORM, version_id)
            if ver_obj:
                resolved_ver_num = ver_obj.version_number
            rows = db.execute(
                select(LegalChunkORM)
                .where(LegalChunkORM.document_id == document_id, LegalChunkORM.version_id == version_id)
                .order_by(LegalChunkORM.chunk_index)
            ).scalars().all()
        else:
            rows = db.execute(
                select(LegalChunkORM)
                .where(LegalChunkORM.document_id == document_id, LegalChunkORM.is_active_version.is_(True))
                .order_by(LegalChunkORM.chunk_index)
            ).scalars().all()

        if article and article.strip():
            art_raw = article.strip().lower()
            art_num_m = re.search(r"(?:điều\s+)?(\d+[a-z]?)(?:\b|$)", art_raw, re.IGNORECASE)
            if art_num_m:
                target_num = art_num_m.group(1).lower()

                def _matches_exact_article(val: str | None) -> bool:
                    if not val:
                        return False
                    v_low = val.strip().lower()
                    m = re.search(r"(?:điều\s+)?(\d+[a-z]?)(?:\b|$)", v_low, re.IGNORECASE)
                    if m:
                        return m.group(1).lower() == target_num
                    return v_low == art_raw

                rows = [r for r in rows if _matches_exact_article(r.article)]
            else:
                rows = [r for r in rows if r.article and r.article.strip().lower() == art_raw]
        if search and search.strip():
            term = search.strip().lower()
            rows = [
                r
                for r in rows
                if term in r.content.lower()
                or (r.article and term in r.article.lower())
                or (r.chapter and term in r.chapter.lower())
                or (r.clause and term in r.clause.lower())
            ]

        return LegalDocumentChunksResponse(
            document_id=doc.document_id,
            version_id=resolved_ver_id,
            version_number=resolved_ver_num,
            document_title=doc.title,
            document_number=doc.document_number,
            total_chunks=len(rows),
            needs_review=doc.needs_review,
            items=[self._to_chunk(r) for r in rows],
        )

    def delete_document(
        self,
        db: Session,
        document_id: str,
        *,
        delete_source_file: bool = False,
        actor_username: str = "admin",
    ) -> dict[str, Any] | None:
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None

        retriever = self.get_retriever()
        deleted_vectors = 0
        qdrant_warning: str | None = None
        try:
            deleted_vectors = retriever.delete_document_vectors(document_id)
        except Exception as exc:
            if doc.qdrant_sync_status == "synced":
                raise QdrantConnectionError(
                    f"Không thể xóa vector của văn bản '{doc.title}' trên Qdrant: {exc}"
                ) from exc
            qdrant_warning = str(exc)

        deleted_chunks = (
            db.query(LegalChunkORM).filter(LegalChunkORM.document_id == document_id).delete()
        )
        db.query(DocumentVersionORM).filter(DocumentVersionORM.document_id == document_id).delete()
        file_path_str = doc.file_path
        title = doc.title
        db.delete(doc)

        file_deleted = False
        if delete_source_file:
            candidate = self._project_root / file_path_str
            if candidate.exists() and candidate.is_file():
                try:
                    candidate.resolve().relative_to(self.documents_dir.resolve())
                    candidate.unlink()
                    file_deleted = True
                except Exception:
                    file_deleted = False

        self._log_event(
            db,
            file_path=file_path_str,
            document_id=document_id,
            actor_username=actor_username,
            action="deleted",
            status="success",
            message=f"Đã xóa văn bản '{title}' ({deleted_chunks} chunks DB, {deleted_vectors} vectors Qdrant).",
            chunk_count=deleted_chunks,
        )
        db.commit()
        return {
            "status": "deleted",
            "document_id": document_id,
            "title": title,
            "deleted_chunks": deleted_chunks,
            "deleted_vectors": deleted_vectors,
            "source_file_deleted": file_deleted,
            "qdrant_warning": qdrant_warning,
        }

    def get_stats(self, db: Session, log_limit: int = 25) -> LegalDocumentsStatsResponse:
        rows = db.execute(select(LegalDocumentORM)).scalars().all()
        total_vers = db.query(DocumentVersionORM).count()
        logs = db.execute(
            select(IngestionLogORM).order_by(desc(IngestionLogORM.created_at)).limit(log_limit)
        ).scalars().all()

        retriever = self.get_retriever()
        q_stats = retriever.get_collection_stats()
        settings = get_settings()

        # Khi chạy trên Vercel serverless (Qdrant local rỗng 0 điểm) nhưng có Supabase pgvector,
        # phản ánh đúng trạng thái kho vector thực tế trên Supabase Cloud thay vì báo 0 chunks.
        if int(q_stats.get("points_count") or 0) == 0 and (os.getenv("SUPABASE_DB_URL") or "").strip():
            try:
                from rag.pgvector_retriever import get_pgvector_stats

                pg_stats = get_pgvector_stats()
                if pg_stats.get("connected") and int(pg_stats.get("total_chunks") or 0) > 0:
                    q_stats = {
                        "connected": True,
                        "backend": "supabase_pgvector",
                        "collection": str(pg_stats.get("table") or "public.phap_luat_chunks"),
                        "points_count": int(pg_stats["total_chunks"]),
                        "detail": (
                            f"Kết nối Supabase Cloud pgvector thành công — "
                            f"{int(pg_stats['total_documents'])} văn bản / {int(pg_stats['total_chunks']):,} chunks sẵn sàng."
                        ),
                    }
            except Exception:
                pass

        synced = sum(1 for r in rows if r.qdrant_sync_status == "synced")
        failed = sum(1 for r in rows if r.qdrant_sync_status == "failed")
        pending = sum(1 for r in rows if r.qdrant_sync_status not in {"synced", "failed"})
        needs_review = sum(1 for r in rows if r.needs_review)
        total_chunks = sum(r.chunk_count for r in rows)

        active_model = next((r.embedding_model for r in rows if r.embedding_model), settings.embedding_model)
        files_in_dir = len(self._list_directory_files())

        return LegalDocumentsStatsResponse(
            total_documents=len(rows),
            total_versions=max(total_vers, len(rows)),
            total_chunks=total_chunks,
            synced_documents=synced,
            failed_documents=failed,
            pending_documents=pending,
            needs_review_documents=needs_review,
            qdrant_connected=bool(q_stats["connected"]),
            qdrant_backend=str(q_stats["backend"]),
            qdrant_collection=str(q_stats["collection"]),
            qdrant_points_count=int(q_stats["points_count"]),
            qdrant_detail=str(q_stats["detail"]),
            embedding_model=active_model,
            documents_dir=self._normalize_rel_path(self.documents_dir),
            files_in_dir=files_in_dir,
            document_types=sorted({r.document_type for r in rows if r.document_type}),
            issuing_authorities=sorted({r.issuing_authority for r in rows if r.issuing_authority}),
            recent_logs=[
                IngestionLogItem(
                    id=lg.id,
                    file_path=lg.file_path,
                    document_id=lg.document_id,
                    version_id=lg.version_id,
                    actor_username=lg.actor_username or "system",
                    action=lg.action,
                    status=lg.status,
                    message=lg.message,
                    checksum=lg.checksum,
                    chunk_count=lg.chunk_count,
                    created_at=lg.created_at,
                )
                for lg in logs
            ],
        )

    def update_document_metadata(
        self,
        db: Session,
        document_id: str,
        updates: dict[str, Any],
        *,
        actor_username: str = "admin",
    ) -> LegalDocumentSummary | None:
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None

        allowed_fields = {
            "title",
            "document_number",
            "document_type",
            "issuing_authority",
            "issue_date",
            "effective_date",
            "expiry_date",
            "status",
            "source",
            "version",
        }
        changed = False
        for key, val in updates.items():
            if key in allowed_fields and val is not None:
                cleaned = val.strip() if isinstance(val, str) else val
                setattr(doc, key, cleaned or None if key != "title" else (cleaned or doc.title))
                changed = True

        if changed:
            doc.updated_at = datetime.now(timezone.utc)
            if doc.current_version_id:
                cur_ver = db.get(DocumentVersionORM, doc.current_version_id)
                if cur_ver is not None:
                    cur_ver.title = doc.title
                    cur_ver.document_number = doc.document_number
                    cur_ver.document_type = doc.document_type
                    cur_ver.issuing_authority = doc.issuing_authority
                    cur_ver.issue_date = doc.issue_date
                    cur_ver.effective_date = doc.effective_date
                    cur_ver.expiry_date = doc.expiry_date
                    cur_ver.legal_status = doc.status
                    cur_ver.source = doc.source
                    if updates.get("change_note"):
                        cur_ver.change_note = str(updates["change_note"])

            chunks = db.execute(
                select(LegalChunkORM).where(
                    LegalChunkORM.document_id == document_id,
                    LegalChunkORM.is_active_version.is_(True),
                )
            ).scalars().all()
            for ch in chunks:
                ch.document_title = doc.title
                ch.document_number = doc.document_number
                if doc.effective_date:
                    ch.effective_date = doc.effective_date
                if doc.source:
                    ch.source = doc.source

            self.get_retriever().update_document_payload_metadata(
                document_id,
                {
                    "document_title": doc.title,
                    "document_name": doc.title,
                    "document_number": doc.document_number,
                    "document_type": doc.document_type,
                    "issuing_authority": doc.issuing_authority,
                    "issue_date": doc.issue_date,
                    "effective_date": doc.effective_date,
                    "expiry_date": doc.expiry_date,
                    "legal_status": doc.status,
                    "document_status": doc.status,
                    "source": doc.source,
                },
            )

            self._log_event(
                db,
                file_path=doc.file_path,
                document_id=document_id,
                version_id=doc.current_version_id,
                actor_username=actor_username,
                action="metadata_updated",
                status="success",
                message=f"Đã cập nhật metadata cho văn bản '{doc.title}'.",
                checksum=doc.checksum,
                chunk_count=doc.chunk_count,
            )
            db.commit()
            db.refresh(doc)
        return self._to_summary(doc)

    def reingest_document(self, db: Session, document_id: str, actor_username: str = "admin") -> IngestionFileResult | None:
        doc = db.get(LegalDocumentORM, document_id)
        if doc is None:
            return None
        candidate = self._resolve_stored_path(doc.file_path)
        if candidate.exists() and candidate.is_file():
            raw_chk = compute_checksum(candidate.read_bytes())
            if raw_chk != doc.checksum:
                return self.ingest_file(db, candidate, allow_update=True, target_document_id=document_id, actor_username=actor_username)
        return self._resync_existing_document_to_qdrant(db, doc, doc.file_path, actor_username=actor_username)

    def resync_failed_documents(self, db: Session, actor_username: str = "admin") -> ScanAndIngestResponse:
        rows = db.execute(
            select(LegalDocumentORM).where(LegalDocumentORM.qdrant_sync_status != "synced")
        ).scalars().all()
        results: list[IngestionFileResult] = []
        for doc in rows:
            results.append(self._resync_existing_document_to_qdrant(db, doc, doc.file_path, actor_username=actor_username))

        updated = sum(1 for r in results if r.status == "success")
        errors = sum(1 for r in results if r.status == "error")
        msg = (
            f"Đã đồng bộ lại {len(rows)} văn bản chưa đồng bộ Qdrant: thành công {updated}, lỗi {errors}."
            if rows
            else "Tất cả văn bản hiện đều đã đồng bộ Qdrant thành công."
        )
        return ScanAndIngestResponse(
            directory=self._normalize_rel_path(self.documents_dir),
            total_files_found=len(rows),
            updated_count=updated,
            error_count=errors,
            results=results,
            message=msg,
        )


legal_ingestion_service = LegalIngestionService()
