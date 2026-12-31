"""Hệ thống truy xuất đa văn bản (Multi-document Retrieval) và cầu nối RAG/Qdrant."""

from __future__ import annotations

from agent.conversation_context import eligible_at, normalize_as_of_date
from agent.evidence_priority import (exact_target_match, prioritized_chunks,
                                     clause_priority, has_explicit_target)

from abc import ABC, abstractmethod
from collections import Counter
import math
import re
from pathlib import Path
from typing import Any, Callable, Iterable

import httpx

from agent.config import AgentConfig
from agent.corpus import load_legal_catalog, load_seed_corpus
from agent.schemas import LegalDocumentChunk, LegalIssue
from agent.text_utils import (
    extract_article_refs,
    extract_doc_codes,
    extract_doc_numbers,
    normalize_vi,
    tokenize_vi,
)

_CONCRETE_DOMAINS = frozenset({"dan_su", "giao_thong", "giao_duc", "lao_dong"})


def _is_motorbike_without_special_vehicle(question: str) -> bool:
    """True khi câu hỏi nói về 'xe máy'/'xe mô tô'/'xe gắn máy' mà không nhắc chuyên dùng, xe đạp, ô tô."""
    q = normalize_vi(question)
    if not re.search(r"\b(?:xe may|xe mo to|xe gan may)\b", q):
        return False
    if re.search(r"\b(?:xe may chuyen dung|chuyen dung|xe dap|o to)\b", q):
        return False
    return True


def _nd168_article_number(chunk: LegalDocumentChunk) -> str | None:
    """Trả về số Điều nếu chunk thuộc Nghị định 168/2024/NĐ-CP."""
    doc_num = normalize_vi(chunk.document_number or "")
    if "168/2024/nd-cp" not in doc_num and chunk.doc_code != "GT06":
        return None
    art_raw = normalize_vi(chunk.article or "")
    match = re.match(r"^(?:dieu\s+)?(\d+[a-z]?)\b", art_raw)
    return match.group(1) if match else None


class BaseRetriever(ABC):
    """Giao diện chuẩn để Agent tích hợp với bất kỳ hệ thống RAG nào."""

    @abstractmethod
    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[LegalDocumentChunk]:
        """Truy xuất top_k đoạn văn bản pháp luật liên quan đến truy vấn."""


class InMemoryLegalRetriever(BaseRetriever):
    """Bộ truy xuất cục bộ kết hợp BM25 nhẹ và khớp chính xác Điều/Khoản/Số hiệu.

    Dùng khi chạy offline, unit test hoặc chưa bật dịch vụ Qdrant.
    """

    def __init__(self, chunks: Iterable[LegalDocumentChunk] | None = None) -> None:
        self.chunks: list[LegalDocumentChunk] = list(chunks) if chunks is not None else load_seed_corpus()
        self._doc_tokens: list[Counter[str]] = []
        self._doc_lengths: list[int] = []
        self._df: Counter[str] = Counter()
        self._avgdl: float = 1.0
        self._build_index()

    def _build_index(self) -> None:
        self._doc_tokens.clear()
        self._doc_lengths.clear()
        self._df.clear()
        for chunk in self.chunks:
            searchable = " ".join(
                filter(
                    None,
                    [
                        chunk.doc_code,
                        chunk.document_name,
                        chunk.document_number,
                        chunk.topic,
                        chunk.article,
                        chunk.clause,
                        chunk.point,
                        chunk.content,
                    ],
                )
            )
            tokens = tokenize_vi(searchable, keep_stopwords=True)
            tf = Counter(tokens)
            self._doc_tokens.append(tf)
            self._doc_lengths.append(max(len(tokens), 1))
            for tok in tf:
                self._df[tok] += 1
        total_len = sum(self._doc_lengths)
        self._avgdl = total_len / max(len(self.chunks), 1)

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[LegalDocumentChunk]:
        if not query.strip() or not self.chunks:
            return []

        filters = filters or {}
        filter_domain = filters.get("domain")
        filter_doc_codes = set(filters.get("doc_codes") or [])
        filter_so_hieu = set(filters.get("so_hieu") or [])

        q_tokens = tokenize_vi(query)
        if not q_tokens:
            q_tokens = tokenize_vi(query, keep_stopwords=True)

        q_articles = {normalize_vi(a) for a in extract_article_refs(query)}
        q_doc_codes = set(extract_doc_codes(query))
        q_doc_numbers = {normalize_vi(n) for n in extract_doc_numbers(query)}
        q_norm = normalize_vi(query)

        n_docs = len(self.chunks)
        k1 = 1.4
        b = 0.75
        scored: list[tuple[float, LegalDocumentChunk]] = []

        for idx, chunk in enumerate(self.chunks):
            if filter_domain and filter_domain != "tong_hop" and chunk.domain != filter_domain:
                continue
            if filter_doc_codes and chunk.doc_code not in filter_doc_codes:
                continue
            if filter_so_hieu and (chunk.document_number or "") not in filter_so_hieu:
                continue

            tf = self._doc_tokens[idx]
            dl = self._doc_lengths[idx]
            bm25_score = 0.0
            matched_distinct = 0

            for tok in q_tokens:
                freq = tf.get(tok, 0)
                if freq <= 0:
                    continue
                matched_distinct += 1
                df = self._df.get(tok, 0)
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                denom = freq + k1 * (1.0 - b + b * (dl / max(self._avgdl, 1.0)))
                bm25_score += idf * ((freq * (k1 + 1.0)) / denom)

            # Thưởng cho khớp chính xác Điều, Mã văn bản, Số hiệu văn bản
            bonus = 0.0
            chunk_art_norm = normalize_vi(chunk.article or "")
            if q_articles and any(art in chunk_art_norm for art in q_articles):
                bonus += 4.5
            if q_doc_codes and chunk.doc_code in q_doc_codes:
                bonus += 4.0
            if q_doc_numbers and chunk.document_number:
                if normalize_vi(chunk.document_number) in q_doc_numbers:
                    bonus += 3.5

            # Khớp cụm từ quan trọng trong nội dung
            if len(q_tokens) > 0:
                coverage = matched_distinct / len(set(q_tokens))
            else:
                coverage = 0.0

            # Chuẩn hóa điểm về thang gần [0, 1+] để dễ lọc ngưỡng
            raw_score = (bm25_score * 0.12) + (coverage * 0.45) + (bonus * 0.15)
            if "238/2026" in q_norm and chunk.doc_code == "GT07":
                raw_score += 0.5
            if "13/2026" in q_norm and chunk.doc_code == "GD06":
                raw_score += 0.5

            if raw_score > 0.12 and (matched_distinct >= 1 or bonus > 0):
                scored.append((raw_score, chunk.model_copy(update={"score": round(raw_score, 4)})))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [chunk for _, chunk in scored[:top_k]]


class RagCallableAdapter(BaseRetriever):
    """Cầu nối linh hoạt tới module rag/ của TV1 (callable hoặc LangChain retriever)."""

    def __init__(self, rag_backend: Any) -> None:
        self.rag_backend = rag_backend

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[LegalDocumentChunk]:
        raw_results: Any
        if callable(self.rag_backend):
            try:
                raw_results = self.rag_backend(query, top_k=top_k, filters=filters)
            except TypeError:
                try:
                    linh_vuc = (filters or {}).get("domain")
                    if linh_vuc == "tong_hop":
                        linh_vuc = None
                    raw_results = self.rag_backend(query, k=top_k, linh_vuc=linh_vuc)
                except TypeError:
                    raw_results = self.rag_backend(query)
        elif hasattr(self.rag_backend, "retrieve"):
            raw_results = self.rag_backend.retrieve(query, top_k=top_k, filters=filters)
        elif hasattr(self.rag_backend, "similarity_search_with_score"):
            raw_results = self.rag_backend.similarity_search_with_score(query, k=top_k)
        elif hasattr(self.rag_backend, "invoke"):
            raw_results = self.rag_backend.invoke(query)
        else:
            raise TypeError("rag_backend không hỗ trợ giao diện retrieve/invoke/callable.")

        chunks: list[LegalDocumentChunk] = []
        for idx, item in enumerate(raw_results or []):
            if isinstance(item, LegalDocumentChunk):
                chunks.append(item)
            elif isinstance(item, tuple) and len(item) == 2:
                doc, score = item
                chunk = LegalDocumentChunk.from_langchain_document(doc, fallback_index=idx)
                chunks.append(chunk.model_copy(update={"score": float(score)}))
            elif isinstance(item, dict):
                chunks.append(LegalDocumentChunk.from_rag_payload(item, fallback_index=idx))
            else:
                chunks.append(LegalDocumentChunk.from_langchain_document(item, fallback_index=idx))
        return chunks[:top_k]


class QdrantRAGRetriever(BaseRetriever):
    """Adapter truy xuất trực tiếp từ Qdrant (collection phap_luat, BAAI/bge-m3 hoặc API embedding)."""

    def __init__(
        self,
        qdrant_url: str | None = None,
        collection_name: str = "phap_luat",
        api_key: str | None = None,
        embed_fn: Callable[[str], list[float]] | None = None,
        config: AgentConfig | None = None,
        qdrant_path: str | None = None,
    ) -> None:
        from qdrant_client import QdrantClient

        self.config = config or AgentConfig.from_env()
        self.collection_name = collection_name or self.config.qdrant_collection
        if qdrant_url:
            self.client = QdrantClient(url=qdrant_url, api_key=api_key, check_compatibility=False)
        elif qdrant_path:
            self.client = QdrantClient(path=qdrant_path)
        else:
            raise ValueError("QdrantRAGRetriever cần qdrant_url hoặc qdrant_path.")
        self.embed_fn = embed_fn or self._default_embed_fn()

    def _default_embed_fn(self) -> Callable[[str], list[float]]:
        model_name = self.config.embedding_model or "BAAI/bge-m3"
        if "bge-m3" in model_name.lower() or "/" in model_name and not model_name.startswith("models/"):
            try:
                from sentence_transformers import SentenceTransformer

                st_model = SentenceTransformer(model_name)
                st_model.max_seq_length = 1024 if "bge-m3" in model_name.lower() else 512

                def _st_embed(text: str) -> list[float]:
                    return st_model.encode([text], normalize_embeddings=True)[0].tolist()

                return _st_embed
            except ImportError:
                pass

        provider = self.config.resolve_provider()
        api_key = self.config.resolve_api_key(provider)
        if provider == "gemini" and api_key:
            raw_model = (self.config.embedding_model or "").strip()
            if raw_model.startswith(("models/", "gemini-")):
                model = raw_model if raw_model.startswith("models/") else f"models/{raw_model}"
            else:
                model = "models/gemini-embedding-001"

            def _gemini_embed(text: str) -> list[float]:
                url = f"https://generativelanguage.googleapis.com/v1beta/{model}:embedContent"
                payload = {"model": model, "content": {"parts": [{"text": text}]}}
                headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
                with httpx.Client(timeout=self.config.timeout_seconds) as client:
                    resp = client.post(url, json=payload, headers=headers)
                    resp.raise_for_status()
                    return list((resp.json().get("embedding") or {}).get("values") or [])

            return _gemini_embed

        if provider == "openai" and api_key:
            model = self.config.embedding_model or "text-embedding-3-small"
            base = self.config.openai_base_url

            def _openai_embed(text: str) -> list[float]:
                headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
                with httpx.Client(timeout=self.config.timeout_seconds) as client:
                    resp = client.post(
                        f"{base}/embeddings",
                        json={"model": model, "input": text},
                        headers=headers,
                    )
                    resp.raise_for_status()
                    data = resp.json().get("data") or []
                    return list(data[0].get("embedding") or []) if data else []

            return _openai_embed

        raise ValueError(
            "QdrantRAGRetriever cần embed_fn, sentence-transformers (BAAI/bge-m3) hoặc API key embedding."
        )

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[LegalDocumentChunk]:
        from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue

        vector = self.embed_fn(query)
        if not vector:
            return []

        conditions: list[FieldCondition] = []
        if filters:
            linh_vuc = filters.get("domain")
            if linh_vuc and linh_vuc != "tong_hop":
                conditions.append(FieldCondition(key="linh_vuc", match=MatchValue(value=linh_vuc)))
            so_hieu_list = list(filters.get("so_hieu") or [])
            if not so_hieu_list and filters.get("doc_codes"):
                catalog = load_legal_catalog(self.config.catalog_path)
                for code in filters["doc_codes"]:
                    entry = catalog.get(code)
                    target_sh = (entry or {}).get("so_hieu") or (entry or {}).get("document_number")
                    if target_sh and target_sh not in so_hieu_list:
                        so_hieu_list.append(target_sh)
            if so_hieu_list:
                conditions.append(FieldCondition(key="so_hieu", match=MatchAny(any=so_hieu_list)))

        query_filter = Filter(must=conditions) if conditions else None
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=vector,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        )
        points = getattr(response, "points", response)
        chunks: list[LegalDocumentChunk] = []
        for idx, point in enumerate(points):
            payload = dict(getattr(point, "payload", None) or {})
            payload.setdefault("id", getattr(point, "id", f"qdrant_{idx}"))
            score = float(getattr(point, "score", 0.0) or 0.0)
            chunks.append(
                LegalDocumentChunk.from_rag_payload(payload, score=score, fallback_index=idx)
            )
        return chunks


class MultiDocumentRetriever:
    """Bộ điều phối truy xuất đa văn bản cho tình huống pháp luật phức tạp.

    - Truy xuất song song theo từng vấn đề pháp lý con (sub-queries).
    - Tự động mở rộng văn bản sửa đổi/bổ sung hoặc hướng dẫn liên quan theo danh mục.
    - Hợp nhất bằng Reciprocal Rank Fusion (RRF) và đảm bảo đa dạng văn bản nguồn.
    """

    def __init__(
        self,
        base_retriever: BaseRetriever | None = None,
        catalog_path: Path | None = None,
        top_k: int = 6,
        per_issue_k: int = 3,
        enable_amendment_expansion: bool = True,
    ) -> None:
        self.base_retriever = base_retriever or InMemoryLegalRetriever()
        self.catalog = load_legal_catalog(catalog_path)
        self.top_k = top_k
        self.per_issue_k = per_issue_k
        self.enable_amendment_expansion = enable_amendment_expansion

    def _resolve_chunk_domain(self, chunk: LegalDocumentChunk) -> str:
        """Xác định lĩnh vực thực tế của chunk (ưu tiên domain cụ thể, sau đó tra danh mục 65 văn bản)."""
        if chunk.domain in _CONCRETE_DOMAINS:
            return chunk.domain
        for key in (chunk.document_number, chunk.doc_code):
            if not key:
                continue
            entry = self.catalog.get(key)
            if entry and entry.get("domain") in _CONCRETE_DOMAINS:
                return str(entry["domain"])
        return chunk.domain or "tong_hop"

    def _resolve_effective_domains(
        self,
        question: str,
        issues: list[LegalIssue],
        allowed_domains: list[str] | None,
    ) -> set[str]:
        effective: set[str] = set()
        if allowed_domains is not None:
            if "tong_hop" not in allowed_domains:
                effective.update(d for d in allowed_domains if d in _CONCRETE_DOMAINS)
        else:
            issue_domains = [iss.domain for iss in issues if iss.domain]
            if issue_domains and "tong_hop" not in issue_domains:
                effective.update(d for d in issue_domains if d in _CONCRETE_DOMAINS)

        # Nếu câu hỏi nêu đích danh số hiệu/mã văn bản trong catalog thì cho phép thêm lĩnh vực đó
        if effective:
            for ref in (*extract_doc_numbers(question), *extract_doc_codes(question)):
                entry = self.catalog.get(ref)
                if entry and entry.get("domain") in _CONCRETE_DOMAINS:
                    effective.add(str(entry["domain"]))
        return effective

    def _filter_domain_and_relevance(
        self,
        chunks: list[LegalDocumentChunk],
        allowed_domains: list[str] | None,
        question: str,
        issues: list[LegalIssue],
    ) -> list[LegalDocumentChunk]:
        """Lọc bỏ nguồn ngoài lĩnh vực và nguồn nhiễu lạc đề trước khi tổng hợp/đưa vào citations."""
        if not chunks:
            return []

        effective_domains = self._resolve_effective_domains(question, issues, allowed_domains)
        if effective_domains:
            domain_kept = [
                ch
                for ch in chunks
                if (resolved := self._resolve_chunk_domain(ch)) not in _CONCRETE_DOMAINS
                or resolved in effective_domains
            ]
        else:
            domain_kept = list(chunks)

        if not domain_kept:
            return []

        query_text = " ".join([question, *(iss.sub_query for iss in issues)])
        q_tokens = set(tokenize_vi(query_text))
        explicit_refs = {
            normalize_vi(r)
            for r in (
                *extract_doc_numbers(query_text),
                *extract_doc_codes(query_text),
                *extract_article_refs(query_text),
            )
        }

        def _is_relevant_candidate(ch: LegalDocumentChunk) -> tuple[bool, bool]:
            ch_text = " ".join(
                filter(None, [ch.doc_code, ch.document_name, ch.document_number, ch.article, ch.topic, ch.content])
            )
            ch_tokens = set(tokenize_vi(ch_text))
            has_overlap = bool(q_tokens & ch_tokens) if q_tokens else True
            has_explicit = bool(
                explicit_refs
                and any(
                    r in normalize_vi(f"{ch.doc_code} {ch.document_number or ''} {ch.article or ''}")
                    for r in explicit_refs
                )
            )
            is_low_noise = (not has_overlap) and (not has_explicit) and (ch.score > 0.0 and ch.score < 0.35)
            return (has_overlap or has_explicit), (not is_low_noise)

        flags = [_is_relevant_candidate(ch) for ch in domain_kept]
        if any(strong for strong, _ in flags):
            return [ch for ch, (_, keep) in zip(domain_kept, flags) if keep]
        return domain_kept

    def retrieve_for_issues(
        self,
        question: str,
        issues: list[LegalIssue],
        extra_queries: list[str] | None = None,
        existing_docs: list[LegalDocumentChunk] | None = None,
        top_k: int | None = None,
        allowed_domains: list[str] | None = None,
        *,
        as_of_date: str | None = None,
    ) -> tuple[list[LegalDocumentChunk], dict[str, list[str]]]:
        """Truy xuất và hợp nhất tài liệu từ nhiều văn bản cho danh sách vấn đề."""
        as_of_date = normalize_as_of_date(as_of_date)
        target_k = top_k or self.top_k
        rrf_scores: dict[str, float] = {}
        best_chunks: dict[str, LegalDocumentChunk] = {}
        evidence_by_issue: dict[str, list[str]] = {}
        priority: dict[tuple[str, str], set[str]] = {}

        effective_domains = self._resolve_effective_domains(question, issues, allowed_domains)
        domain_filter: dict[str, Any] | None = (
            {"domain": next(iter(effective_domains))} if len(effective_domains) == 1 else None
        )

        if as_of_date:
            domain_filter = {**(domain_filter or {}), "as_of_date": as_of_date}

        def _ingest(issue_key: str, results: list[LegalDocumentChunk], weight: float = 1.0) -> None:
            ids: list[str] = evidence_by_issue.setdefault(issue_key, [])
            for rank, chunk in enumerate(results, start=1):
                # Legacy RAG adapters may ignore filters; enforce locally as well.
                if not eligible_at(chunk, as_of_date):
                    continue
                cid = chunk.chunk_id
                rrf = weight / (20.0 + rank)
                rrf_scores[cid] = rrf_scores.get(cid, 0.0) + rrf
                prev = best_chunks.get(cid)
                if prev is None or chunk.score > prev.score:
                    best_chunks[cid] = chunk
                if cid not in ids:
                    ids.append(cid)

        # Giữ lại các tài liệu đã có khi self-correction để tránh mất nguồn đúng
        if existing_docs:
            _ingest("previous", existing_docs, weight=0.6)

        # 1. Truy xuất câu hỏi tổng thể (ưu tiên lọc đúng lĩnh vực nếu xác định rõ)
        overall_hits = self.base_retriever.retrieve(
            question,
            top_k=max(target_k, 4),
            filters=domain_filter,
        )
        _ingest("overall", overall_hits, weight=1.1)

        # 2. Truy xuất theo từng vấn đề con đã phân rã
        for issue in issues:
            filters: dict[str, Any] | None = dict(domain_filter) if domain_filter else None
            if issue.target_doc_codes:
                filters = {**(filters or {}), "doc_codes": issue.target_doc_codes}
            targeted = issue.issue_id.startswith("target_") or has_explicit_target(issue)
            issue_hits = self.base_retriever.retrieve(
                issue.sub_query,
                top_k=max(self.per_issue_k, 8) if targeted else self.per_issue_k,
                filters=filters,
            )
            if not issue_hits and issue.target_doc_codes and domain_filter is not None:
                issue_hits = self.base_retriever.retrieve(
                    issue.sub_query, top_k=max(self.per_issue_k, 8) if targeted else self.per_issue_k,
                    filters=domain_filter,
                )
            if not issue_hits and filters is not None:
                issue_hits = self.base_retriever.retrieve(issue.sub_query,
                    top_k=max(self.per_issue_k, 8) if targeted else self.per_issue_k,
                    **({"filters": {"as_of_date": as_of_date}} if as_of_date else {}))
            if targeted:
                # Metadata match after every fallback. Never treat a body cross-reference
                # or an article in a different document as the target article.
                exact = []
                for ch in issue_hits:
                    if not eligible_at(ch, as_of_date):
                        continue
                    matched = exact_target_match(issue, ch)
                    if matched:
                        exact.append(ch)
                if exact:
                    for key, ids in clause_priority(issue, exact).items():
                        priority.setdefault((issue.issue_id, key), set()).update(ids)
                    _ingest(issue.issue_id + "_exact", exact, weight=2.2)
            _ingest(issue.issue_id, issue_hits, weight=1.2)

        # 3. Truy xuất bổ sung từ phản hồi của Citation Validator (khi self-correction)
        for idx, query in enumerate(extra_queries or []):
            extra_hits = self.base_retriever.retrieve(
                query,
                top_k=self.per_issue_k,
                filters=domain_filter,
            )
            _ingest(f"correction_{idx}", extra_hits, weight=1.35)

        # 4. Mở rộng văn bản sửa đổi / liên quan theo so_hieu hoặc doc_code
        if self.enable_amendment_expansion:
            seen_keys = {
                key
                for c in best_chunks.values()
                for key in (c.document_number, c.doc_code)
                if key
            }
            amendment_so_hieu: list[str] = []
            for key in sorted(seen_keys):
                entry = self.catalog.get(key)
                if not entry:
                    continue
                for amend_id in entry.get("amended_by", []):
                    amend_entry = self.catalog.get(amend_id)
                    target_sh = (amend_entry or {}).get("so_hieu") or amend_id
                    if target_sh not in amendment_so_hieu:
                        amendment_so_hieu.append(target_sh)
            if amendment_so_hieu:
                amend_hits = self.base_retriever.retrieve(
                    question,
                    top_k=2,
                    filters={"so_hieu": amendment_so_hieu, **({"as_of_date": as_of_date} if as_of_date else {})},
                )
                _ingest("amendment_expansion", amend_hits, weight=1.05)

        # 4b. Khi hỏi "xe máy" (không nói chuyên dùng/xe đạp/ô tô), bổ sung Điều 7 NĐ 168/2024 nếu thiếu
        motorbike_query = _is_motorbike_without_special_vehicle(question)
        if motorbike_query and not any(_nd168_article_number(c) == "7" for c in best_chunks.values()):
            mb_filters: dict[str, Any] = {"so_hieu": ["168/2024/NĐ-CP"]}
            if as_of_date:
                mb_filters["as_of_date"] = as_of_date
            mb_hits = self.base_retriever.retrieve(
                f"Điều 7 xe mô tô xe gắn máy {question}",
                top_k=max(self.per_issue_k, 8),
                filters=mb_filters,
            )
            mb_dieu7 = [c for c in mb_hits if _nd168_article_number(c) == "7"]
            if mb_dieu7:
                _ingest("motorbike_dieu7", mb_dieu7, weight=2.2)

        # 5. Lọc nghiêm ngặt theo lĩnh vực và độ liên quan trước khi xếp hạng RRF
        filtered_chunks = self._filter_domain_and_relevance(
            list(best_chunks.values()),
            allowed_domains=allowed_domains,
            question=question,
            issues=issues,
        )

        # 5b. Ưu tiên Điều 7 (xe mô tô, xe gắn máy) và loại bỏ Điều 8 (chuyên dùng) / Điều 9 (xe đạp)
        if motorbike_query and any(_nd168_article_number(c) == "7" for c in filtered_chunks):
            for ch in filtered_chunks:
                if _nd168_article_number(ch) == "7":
                    rrf_scores[ch.chunk_id] = rrf_scores.get(ch.chunk_id, 0.0) * 1.8 + 0.08
            filtered_chunks = [
                ch for ch in filtered_chunks
                if _nd168_article_number(ch) not in {"8", "9"}
            ]

        # 6. Sắp xếp RRF kèm cân bằng đa dạng doc_code (multi-document diversity)
        ranked = sorted(
            filtered_chunks,
            key=lambda ch: (-rrf_scores.get(ch.chunk_id, 0.0), -ch.score, ch.chunk_id),
        )

        selected: list[LegalDocumentChunk] = prioritized_chunks(ranked, priority, target_k)
        selected_ids = {ch.chunk_id for ch in selected}
        per_doc_counts: Counter[str] = Counter(
            ch.document_number or ch.doc_code or ch.document_name for ch in selected)
        # Vòng 1: ưu tiên tối đa 2 chunk/văn bản để nhường chỗ cho nhiều văn bản liên quan
        for chunk in ranked:
            if len(selected) >= target_k:
                break
            if chunk.chunk_id in selected_ids:
                continue
            code = chunk.document_number or chunk.doc_code or chunk.document_name
            if per_doc_counts[code] < 2:
                selected.append(chunk)
                per_doc_counts[code] += 1
            if len(selected) >= target_k:
                break
        # Vòng 2: bù thêm nếu chưa đủ target_k
        if len(selected) < target_k:
            selected_ids = {c.chunk_id for c in selected}
            for chunk in ranked:
                if chunk.chunk_id not in selected_ids:
                    selected.append(chunk)
                    if len(selected) >= target_k:
                        break

        return selected, evidence_by_issue


def build_retriever(config: AgentConfig | None = None) -> BaseRetriever:
    """Khởi tạo retriever phù hợp với môi trường hiện tại (Qdrant phap_luat nếu cấu hình đủ, ngược lại InMemory)."""
    cfg = config or AgentConfig.from_env()
    if cfg.qdrant_url and cfg.resolve_provider() != "mock":
        try:
            return QdrantRAGRetriever(
                qdrant_url=cfg.qdrant_url,
                collection_name=cfg.qdrant_collection,
                api_key=cfg.qdrant_api_key,
                config=cfg,
            )
        except Exception:
            pass
    if cfg.qdrant_path and cfg.llm_provider != "mock":
        try:
            return QdrantRAGRetriever(
                qdrant_path=cfg.qdrant_path,
                collection_name=cfg.qdrant_collection,
                config=cfg,
            )
        except Exception:
            pass
    return InMemoryLegalRetriever(load_seed_corpus(cfg.seed_corpus_path))
