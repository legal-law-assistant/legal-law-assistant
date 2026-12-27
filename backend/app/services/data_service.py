from __future__ import annotations

import json
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import (
    CitationRecordORM,
    DocumentVersionORM,
    EvaluationRunORM,
    LegalChunkORM,
    LegalDocumentORM,
    QueryHistoryORM,
)
from backend.app.schemas.legal import (
    CitationLogItem,
    DocumentsResponse,
    EvaluationResultsResponse,
    EvaluationRunRequest,
    EvaluationVariantMetric,
    LegalChunk,
    LegalDocumentItem,
    QuestionCategory,
    QuestionItem,
    QuestionsResponse,
    StatisticsResponse,
)
from backend.app.services.docx_parser import export_questions_json, parse_legal_questions_docx
from backend.app.services.legal_ingestion_service import EMPTY_CORPUS_MESSAGE
try:
    from evaluation.runner import DIFFICULTY_SPLITS, EVALUATION_VARIANTS
except ImportError:
    from backend.app._compat.eval_runner import DIFFICULTY_SPLITS, EVALUATION_VARIANTS


class LegalDataService:
    def __init__(self) -> None:
        self._cached_docx_mtime: float | None = None
        self._cached_docx_path: Path | None = None
        self._categories: list[QuestionCategory] = []
        self._questions: list[QuestionItem] = []

    def _find_question_docx(self) -> Path | None:
        settings = get_settings()
        candidates = sorted(settings.questions_dir.glob("*.docx"))
        if candidates:
            return candidates[0]
        return None

    def _find_question_json(self) -> Path | None:
        settings = get_settings()
        repo_root = Path(__file__).resolve().parents[3]
        candidates = [
            settings.questions_dir / "questions_dataset.json",
            repo_root / "backend" / "data_bundle" / "questions_dataset.json",
            repo_root / "frontend" / "packaged_ui" / "data" / "questions_dataset.json",
        ]
        for path in candidates:
            if path.exists() and path.is_file():
                return path
        return None

    def _load_questions_if_needed(self) -> tuple[bool, Path | None]:
        docx_path = self._find_question_docx()
        if docx_path is not None and docx_path.exists():
            mtime = docx_path.stat().st_mtime
            if self._cached_docx_path == docx_path and self._cached_docx_mtime == mtime:
                return True, docx_path

            categories, questions = parse_legal_questions_docx(docx_path)
            self._categories = categories
            self._questions = questions
            self._cached_docx_path = docx_path
            self._cached_docx_mtime = mtime

            # Tự động đồng bộ JSON dataset (chỉ là QUESTION DATASET, tuyệt đối không nạp vào Qdrant)
            try:
                export_questions_json(docx_path, docx_path.parent)
            except Exception:
                pass

            return True, docx_path

        json_path = self._find_question_json()
        if json_path is not None and json_path.exists():
            mtime = json_path.stat().st_mtime
            if self._cached_docx_path == json_path and self._cached_docx_mtime == mtime:
                return True, json_path

            raw = json.loads(json_path.read_text(encoding="utf-8"))
            raw_cats = raw.get("categories") or []
            raw_qs = raw.get("questions") or []
            self._categories = [QuestionCategory(**c) for c in raw_cats]
            self._questions = [QuestionItem(**q) for q in raw_qs]
            self._cached_docx_path = json_path
            self._cached_docx_mtime = mtime
            return True, json_path

        self._cached_docx_mtime = None
        self._cached_docx_path = None
        self._categories = []
        self._questions = []
        return False, None

    def get_categories(self) -> tuple[bool, list[QuestionCategory], str | None]:
        loaded, path = self._load_questions_if_needed()
        return loaded, self._categories, (path.name if path else None)

    def get_questions(
        self,
        search: str | None = None,
        category_id: int | None = None,
        domain: str | None = None,
        difficulty: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> QuestionsResponse:
        loaded, path = self._load_questions_if_needed()
        if not loaded:
            return QuestionsResponse(
                loaded=False,
                source_file=None,
                expected_categories=17,
                total_domains=0,
                total_categories=0,
                total_questions=0,
                domains=[],
                difficulties=[],
                page=page,
                page_size=page_size,
                items=[],
                note=(
                    "Chưa tìm thấy tệp 'Bộ câu hỏi pháp luật.docx' trong thư mục data/questions/. "
                    "Bạn có thể tải tệp .docx lên trực tiếp hoặc chép vào data/questions/ để tự động phân loại."
                ),
            )

        all_domains = sorted({c.domain for c in self._categories})
        all_difficulties = ["Easy", "Medium", "Multi-document", "Hard", "Citation-focused"]

        filtered = self._questions
        if domain and domain.strip():
            dom_q = domain.strip().lower()
            filtered = [q for q in filtered if q.domain.lower() == dom_q]
        if category_id is not None:
            filtered = [q for q in filtered if q.category_id == category_id]
        if difficulty and difficulty.strip():
            diff_q = difficulty.strip().lower()
            filtered = [q for q in filtered if q.difficulty.lower() == diff_q]
        if search and search.strip():
            term = search.strip().lower()
            filtered = [
                q
                for q in filtered
                if term in q.question.lower()
                or term in q.category_name.lower()
                or term in q.domain.lower()
            ]

        total = len(filtered)
        start = max((page - 1) * page_size, 0)
        end = start + page_size
        return QuestionsResponse(
            loaded=True,
            source_file=path.name if path else None,
            expected_categories=len(self._categories),
            total_domains=len(all_domains),
            total_categories=len(self._categories),
            total_questions=total,
            domains=all_domains,
            difficulties=all_difficulties,
            page=page,
            page_size=page_size,
            items=filtered[start:end],
            note=(
                f"Đã đọc trực tiếp từ {path.name} ({len(all_domains)} lĩnh vực lớn, "
                f"{len(self._categories)} nhóm chủ đề, {len(self._questions)} câu hỏi — QUESTION DATASET, không nạp vào Qdrant)."
            ),
        )

    def save_uploaded_question_docx(self, filename: str, content: bytes) -> QuestionsResponse:
        settings = get_settings()
        safe_name = Path(filename).name
        if not safe_name.lower().endswith(".docx"):
            raise ValueError("Chỉ hỗ trợ tệp định dạng .docx (Bộ câu hỏi pháp luật.docx).")
        target = settings.questions_dir / safe_name
        target.write_bytes(content)
        self._cached_docx_mtime = None
        return self.get_questions(page=1, page_size=20)

    def get_documents(
        self,
        db: Session | None = None,
        search: str | None = None,
        doc_type: str | None = None,
    ) -> DocumentsResponse:
        if db is None:
            from backend.app.core.database import SessionLocal

            with SessionLocal() as local_db:
                return self.get_documents(db=local_db, search=search, doc_type=doc_type)

        rows = db.execute(
            select(LegalDocumentORM).order_by(desc(LegalDocumentORM.ingestion_date))
        ).scalars().all()

        if not rows:
            return DocumentsResponse(
                loaded=False,
                total_documents=0,
                total_chunks=0,
                document_types=[],
                items=[],
                note=EMPTY_CORPUS_MESSAGE,
            )

        types_set = sorted({r.document_type or "Chưa xác định" for r in rows})
        filtered_rows = list(rows)
        if doc_type and doc_type.strip():
            dt = doc_type.strip().lower()
            filtered_rows = [r for r in filtered_rows if (r.document_type or "Chưa xác định").lower() == dt]
        if search and search.strip():
            term = search.strip().lower()
            filtered_rows = [
                r
                for r in filtered_rows
                if term in r.title.lower()
                or (r.document_number and term in r.document_number.lower())
                or (r.issuing_authority and term in r.issuing_authority.lower())
            ]

        items: list[LegalDocumentItem] = []
        for r in filtered_rows:
            chunk_rows = db.execute(
                select(LegalChunkORM)
                .where(
                    LegalChunkORM.document_id == r.document_id,
                    LegalChunkORM.is_active_version.is_(True),
                )
                .order_by(LegalChunkORM.chunk_index)
            ).scalars().all()
            chunks = [
                LegalChunk(
                    chunk_id=c.chunk_id,
                    document_id=c.document_id,
                    version_id=c.version_id,
                    version_number=c.version_number or 1,
                    is_active_version=bool(c.is_active_version),
                    document_number=c.document_number,
                    document_title=c.document_title,
                    part=c.part,
                    chapter=c.chapter,
                    section=c.section,
                    article=c.article,
                    clause=c.clause,
                    point=c.point,
                    content=c.content,
                    source=c.source,
                    page_number=c.page_number,
                    effective_date=c.effective_date,
                    chunk_index=c.chunk_index,
                    needs_review=c.needs_review,
                )
                for c in chunk_rows
            ]
            items.append(
                LegalDocumentItem(
                    id=r.document_id,
                    title=r.title,
                    document_number=r.document_number,
                    document_type=r.document_type or "Chưa xác định",
                    issuing_authority=r.issuing_authority,
                    issued_date=r.issue_date,
                    effective_date=r.effective_date,
                    status=r.status,
                    source_file=Path(r.file_path).name,
                    qdrant_sync_status=r.qdrant_sync_status,
                    chunks=chunks,
                )
            )

        return DocumentsResponse(
            loaded=True,
            total_documents=len(items),
            total_chunks=sum(len(d.chunks) for d in items),
            document_types=types_set,
            items=items,
            note=f"Đã nạp {len(rows)} văn bản pháp luật thực tế từ data/legal_documents/.",
        )

    def get_citations(
        self,
        db: Session,
        status: str | None = None,
        limit: int = 100,
    ) -> list[CitationLogItem]:
        stmt = select(CitationRecordORM).order_by(desc(CitationRecordORM.created_at)).limit(limit)
        if status and status.upper() in {"PASS", "FAIL", "NEEDS_REVIEW", "UNVERIFIED"}:
            stmt = stmt.where(CitationRecordORM.validation_status == status.upper())
        rows = db.execute(stmt).scalars().all()
        return [
            CitationLogItem(
                id=r.id,
                request_id=r.request_id,
                question=r.question,
                claim=r.claim,
                document_name=r.document_name,
                document_number=r.document_number,
                article=r.article,
                clause=r.clause,
                point=r.point,
                evidence=r.evidence,
                validation_status=r.validation_status,  # type: ignore[arg-type]
                validation_reason=r.validation_reason,
                relevance_score=r.relevance_score,
                is_mock=r.is_mock,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def get_statistics(self, db: Session, current_mode: str) -> StatisticsResponse:
        settings = get_settings()
        loaded_q, categories, _ = self.get_categories()
        total_documents = db.query(LegalDocumentORM).count()
        total_versions = max(db.query(DocumentVersionORM).count(), total_documents)

        history_rows = db.execute(select(QueryHistoryORM).order_by(QueryHistoryORM.created_at)).scalars().all()
        total_queries = len(history_rows)
        pass_count = sum(1 for h in history_rows if h.citation_status == "PASS")
        fail_count = sum(1 for h in history_rows if h.citation_status == "FAIL")
        unverified_count = sum(1 for h in history_rows if h.citation_status == "UNVERIFIED")

        verified_total = pass_count + fail_count
        pass_rate = round((pass_count / verified_total) * 100, 1) if verified_total > 0 else None
        avg_ms = (
            round(sum(h.processing_time_ms for h in history_rows) / total_queries, 1)
            if total_queries > 0
            else None
        )

        by_day: dict[str, int] = defaultdict(int)
        for h in history_rows:
            day_key = h.created_at.strftime("%Y-%m-%d") if h.created_at else "N/A"
            by_day[day_key] += 1

        queries_over_time = [{"date": d, "count": c} for d, c in sorted(by_day.items())]
        questions_by_category = (
            [{"category": c.name, "domain": c.domain, "count": c.question_count} for c in categories]
            if loaded_q
            else []
        )

        is_demo_data = current_mode == "demo" or any(h.is_mock for h in history_rows)
        return StatisticsResponse(
            app_mode=current_mode,
            software_version=settings.software_version,
            is_demo_data=is_demo_data,
            total_question_categories=len(categories),
            expected_question_categories=len(categories) if loaded_q else 17,
            total_questions=len(self._questions),
            total_documents=total_documents,
            total_versions=total_versions,
            total_queries=total_queries,
            pass_count=pass_count,
            fail_count=fail_count,
            unverified_count=unverified_count,
            pass_rate=pass_rate,
            avg_response_time_ms=avg_ms,
            queries_over_time=queries_over_time,
            questions_by_category=questions_by_category,
        )

    def get_latest_evaluation(self, db: Session, current_mode: str) -> EvaluationResultsResponse:
        from backend.app.schemas.legal import EvaluationSampleResult

        row = db.execute(select(EvaluationRunORM).order_by(desc(EvaluationRunORM.created_at)).limit(1)).scalar_one_or_none()
        if row is None:
            return EvaluationResultsResponse(
                has_results=False,
                run_id=None,
                run_mode=current_mode,
                execution_status="not_run",
                is_mock=False,
                dataset_size=0,
                evaluated_answerable_count=0,
                refusal_case_count=0,
                difficulty_splits=DIFFICULTY_SPLITS,
                variants=[EvaluationVariantMetric(variant=v) for v in EVALUATION_VARIANTS],
                samples=[],
                note=(
                    "Chưa chạy phiên đánh giá nào. Nhấn 'Chạy Evaluation' để đánh giá thực tế Recall@5 "
                    "trên bộ câu hỏi ground-truth (các chỉ số LLM chưa chạy sẽ giữ N/A, không bịa số liệu)."
                ),
                created_at=None,
            )

        raw_parsed = json.loads(row.results_json or "[]")
        if isinstance(raw_parsed, dict):
            variants_raw = raw_parsed.get("variants") or []
            samples_raw = raw_parsed.get("samples") or []
            exec_status = str(raw_parsed.get("execution_status") or "partial_retrieval")
            ans_cnt = int(raw_parsed.get("evaluated_answerable_count") or 0)
            ref_cnt = int(raw_parsed.get("refusal_case_count") or 0)
        else:
            variants_raw = raw_parsed
            samples_raw = []
            exec_status = "config_only"
            ans_cnt = 0
            ref_cnt = 0

        return EvaluationResultsResponse(
            has_results=bool(samples_raw) or any(v.get("recall_at_k") is not None for v in variants_raw),
            run_id=row.id,
            run_mode=row.run_mode,
            execution_status=exec_status,
            is_mock=row.is_mock,
            dataset_size=row.dataset_size,
            evaluated_answerable_count=ans_cnt,
            refusal_case_count=ref_cnt,
            difficulty_splits=DIFFICULTY_SPLITS,
            variants=[EvaluationVariantMetric(**v) for v in variants_raw],
            samples=[EvaluationSampleResult(**s) for s in samples_raw],
            note=row.summary_note,
            created_at=row.created_at,
        )

    def run_evaluation(
        self,
        db: Session,
        payload: EvaluationRunRequest,
        current_mode: str,
    ) -> EvaluationResultsResponse:
        """
        Chạy đánh giá thực tế (Retrieval Recall@5 & Latency) trên bộ câu hỏi Ground-Truth thật
        (`agent/data/eval_questions.json`) mà KHÔNG gọi hàng loạt LLM API trả phí.
        - Chỉ tính Recall@5 trên các câu có đáp án (`is_answerable=True`).
        - Tách riêng câu cần từ chối (`is_answerable=False` -> `REFUSAL_CASE`).
        - Các chỉ số cần LLM (Answer Accuracy, Citation Accuracy, Hallucination Rate) giữ nguyên None (N/A).
        """
        import time as _time
        from backend.app.schemas.legal import EvaluationSampleResult
        from backend.services.team_bridge import (
            get_team_catalog,
            get_team_eval_questions,
            retrieve_unified_real_evidence,
        )

        run_id = f"EVAL-{uuid.uuid4().hex[:8].upper()}"
        eval_questions = get_team_eval_questions()
        if payload.difficulty_splits:
            allowed = {s.lower() for s in payload.difficulty_splits}
            filtered_qs = [q for q in eval_questions if str(q.get("category", "")).lower() in allowed]
            if filtered_qs:
                eval_questions = filtered_qs
        selected = eval_questions[: max(1, min(int(payload.sample_size), len(eval_questions)))]

        if not selected:
            note = "Không tìm thấy bộ câu hỏi kiểm thử ground-truth khả dụng; không thể tính chỉ số."
            variants = [EvaluationVariantMetric(variant=v) for v in EVALUATION_VARIANTS]
            blob = {
                "execution_status": "not_run",
                "evaluated_answerable_count": 0,
                "refusal_case_count": 0,
                "variants": [v.model_dump() for v in variants],
                "samples": [],
            }
            db.add(
                EvaluationRunORM(
                    id=run_id,
                    run_mode=current_mode,
                    is_mock=False,
                    dataset_size=0,
                    summary_note=note,
                    results_json=json.dumps(blob, ensure_ascii=False),
                    created_at=datetime.now(timezone.utc),
                )
            )
            db.commit()
            return self.get_latest_evaluation(db, current_mode)

        # Ánh xạ doc_code (DS01, GT01...) <-> so_hieu (91/2015/QH13...) từ legal_catalog.json (read-only)
        code_to_so_hieu: dict[str, set[str]] = {}
        for c in get_team_catalog():
            dc = str(c.get("doc_code") or "").strip().lower()
            sh = str(c.get("so_hieu") or c.get("document_number") or "").strip().lower()
            if dc:
                code_to_so_hieu.setdefault(dc, set()).add(dc)
                if sh:
                    code_to_so_hieu[dc].add(sh)

        samples: list[EvaluationSampleResult] = []
        answerable_hits = 0
        answerable_total = 0
        refusal_total = 0
        latencies_ms: list[float] = []

        for q in selected:
            qid = str(q.get("id") or "")
            q_text = str(q.get("question") or "")
            is_ans = bool(q.get("is_answerable", True))
            exp_codes = [str(x) for x in (q.get("expected_doc_codes") or [])]
            exp_articles = [str(x) for x in (q.get("expected_articles") or [])]
            expected_sources = exp_codes + [a for a in exp_articles if a not in exp_codes]

            t0 = _time.perf_counter()
            try:
                hits = retrieve_unified_real_evidence(q_text, top_k=5)
                elapsed_ms = round((_time.perf_counter() - t0) * 1000.0, 2)
                latencies_ms.append(elapsed_ms)
                retrieved_labels = [
                    f"{h.get('doc_code') or h.get('document_number') or h.get('document_name', '')}"
                    + (f" ({h['article']})" if h.get("article") else "")
                    for h in hits
                ]

                if not is_ans:
                    refusal_total += 1
                    samples.append(
                        EvaluationSampleResult(
                            question_id=qid,
                            question=q_text,
                            category=str(q.get("category") or ""),
                            domain=str(q.get("domain") or ""),
                            is_answerable=False,
                            expected_sources=["REFUSE_OUT_OF_SCOPE"],
                            retrieved_sources=retrieved_labels,
                            hit_at_5=None,
                            status="REFUSAL_CASE",
                            latency_ms=elapsed_ms,
                        )
                    )
                    continue

                answerable_total += 1
                expected_tokens: set[str] = set()
                for ec in exp_codes:
                    ec_low = ec.strip().lower()
                    expected_tokens.add(ec_low)
                    expected_tokens |= code_to_so_hieu.get(ec_low, set())

                matched = False
                for h in hits:
                    h_code = str(h.get("doc_code") or "").strip().lower()
                    h_num = str(h.get("document_number") or "").strip().lower()
                    h_name = str(h.get("document_name") or "").strip().lower()
                    if any(tok and (tok == h_code or tok == h_num or tok in h_name) for tok in expected_tokens):
                        matched = True
                        break
                if matched:
                    answerable_hits += 1

                samples.append(
                    EvaluationSampleResult(
                        question_id=qid,
                        question=q_text,
                        category=str(q.get("category") or ""),
                        domain=str(q.get("domain") or ""),
                        is_answerable=True,
                        expected_sources=expected_sources,
                        retrieved_sources=retrieved_labels,
                        hit_at_5=matched,
                        status="RETRIEVAL_HIT" if matched else "RETRIEVAL_MISS",
                        latency_ms=elapsed_ms,
                    )
                )
            except Exception as exc:
                elapsed_ms = round((_time.perf_counter() - t0) * 1000.0, 2)
                samples.append(
                    EvaluationSampleResult(
                        question_id=qid,
                        question=q_text,
                        category=str(q.get("category") or ""),
                        domain=str(q.get("domain") or ""),
                        is_answerable=is_ans,
                        expected_sources=expected_sources,
                        retrieved_sources=[],
                        hit_at_5=False if is_ans else None,
                        status=f"ERROR: {type(exc).__name__}",
                        latency_ms=elapsed_ms,
                    )
                )

        recall_at_5 = round(answerable_hits / answerable_total, 4) if answerable_total > 0 else None
        avg_latency = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else None

        variants = []
        rag_assigned = False
        for v_name in EVALUATION_VARIANTS:
            if not rag_assigned and ("rag" in v_name.lower()) and ("agent" not in v_name.lower()):
                rag_assigned = True
                variants.append(
                    EvaluationVariantMetric(
                        variant=v_name,
                        recall_at_k=recall_at_5,
                        answer_accuracy=None,
                        citation_accuracy=None,
                        citation_completeness=None,
                        citation_support_rate=None,
                        hallucination_rate=None,
                        latency_ms=avg_latency,
                        self_correction_rate=None,
                    )
                )
            else:
                variants.append(EvaluationVariantMetric(variant=v_name))

        note = (
            f"Đã chạy đánh giá truy xuất thực tế (Retrieval Recall@5) trên {len(samples)} câu ground-truth "
            f"({answerable_total} câu có đáp án: {answerable_hits}/{answerable_total} đạt Recall@5, "
            f"{refusal_total} câu ngoài phạm vi tách riêng). Các chỉ số cần LLM (Answer Accuracy, Citation Accuracy, "
            "Hallucination Rate) giữ nguyên N/A để tránh gọi hàng loạt API trả phí và tuyệt đối không bịa số liệu."
        )
        blob = {
            "execution_status": "partial_retrieval",
            "evaluated_answerable_count": answerable_total,
            "refusal_case_count": refusal_total,
            "variants": [v.model_dump() for v in variants],
            "samples": [s.model_dump() for s in samples],
        }
        record = EvaluationRunORM(
            id=run_id,
            run_mode=current_mode,
            is_mock=False,
            dataset_size=len(samples),
            summary_note=note,
            results_json=json.dumps(blob, ensure_ascii=False),
            created_at=datetime.now(timezone.utc),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return self.get_latest_evaluation(db, current_mode)


data_service = LegalDataService()
