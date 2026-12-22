"""
Module Agent điều phối luồng hỏi đáp pháp luật theo kiến trúc LangGraph (Đặng Thị Ngọc Ánh phụ trách).

Luồng xử lý:
User Question
 -> Question Analysis & Multi-Issue Decomposition
 -> Retrieval Planning (đa truy vấn trên nhiều văn bản)
 -> RAG (Qdrant Vector Search trên các phiên bản ACTIVE + lọc theo as_of_date nếu có)
 -> Validity Check (kiểm tra hiệu lực từ metadata đáng tin cậy tại thời điểm truy vấn)
 -> Answer Generation (cấu trúc 6 phần chuẩn dựa 100% trên bằng chứng thực tế)
 -> Citation Validator
 -> Self-correction (nếu FAIL và attempts < max_attempts)
 -> Final Answer
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import TypedDict

import httpx

from backend.app._compat.agent_validator import CitationValidator
from backend.app.schemas.legal import (
    ChatResponse,
    CitationItem,
    LegalIssueItem,
    PipelineTraceStep,
    SelfCorrectionInfo,
    SelfCorrectionStep,
    StructuredAnswerSections,
)
from backend.app._compat.rag_pipeline import evaluate_document_validity, normalize_date_str
from backend.app._compat.rag_retriever import LegalRetrieverProtocol, RetrievedEvidence

logger = logging.getLogger(__name__)


DOMAIN_RULES_LOCAL: list[tuple[list[str], str]] = [
    (["hợp đồng lao động", "lao động", "nghỉ việc", "lương", "thử việc", "sa thải", "bảo hiểm xã hội", "nghỉ phép", "tăng ca", "thai sản", "thất nghiệp"], "Lao động"),
    (["sinh viên", "học sinh", "nghỉ học", "học phí", "tuyển sinh", "tín chỉ", "trường đại học", "học bổng", "giáo dục"], "Giáo dục"),
    (["giao thông", "nồng độ cồn", "giấy phép lái xe", "bằng lái", "vượt đèn đỏ", "phạt nguội", "tai nạn giao thông", "đường bộ"], "Giao thông"),
    (["đất đai", "sổ đỏ", "tách thửa", "nhà ở", "thuê nhà", "chung cư", "chuyển nhượng đất"], "Đất đai & Nhà ở"),
    (["hôn nhân", "ly hôn", "kết hôn", "con chung", "tài sản chung", "cấp dưỡng", "nuôi con"], "Hôn nhân & Gia đình"),
    (["thừa kế", "di chúc", "di sản"], "Thừa kế"),
    (["hợp đồng", "đặt cọc", "vay tiền", "vay nợ", "lãi suất", "bồi thường", "dân sự"], "Dân sự & Hợp đồng"),
    (["hình sự", "tội phạm", "trộm cắp", "lừa đảo", "phạt tù", "tố cáo"], "Hình sự"),
    (["thuế", "doanh nghiệp", "công ty", "kinh doanh", "hóa đơn"], "Doanh nghiệp & Thuế"),
]


def _detect_domain_and_issues(question: str) -> list[LegalIssueItem]:
    q_low = question.lower()
    domain = "Pháp luật Việt Nam"
    for kws, dom in DOMAIN_RULES_LOCAL:
        if any(k in q_low for k in kws):
            domain = dom
            break

    issues = [
        LegalIssueItem(
            issue=f"Xác định quy định pháp luật trực tiếp điều chỉnh tình huống thuộc lĩnh vực {domain}.",
            legal_domain=domain,
            sub_query=question,
        )
    ]
    if any(k in q_low for k in ["thủ tục", "hồ sơ", "khiếu nại", "khởi kiện", "thời hạn", "báo trước"]):
        issues.append(
            LegalIssueItem(
                issue=f"Đối chiếu điều kiện, thời hạn báo trước và trình tự thực hiện theo quy định {domain}.",
                legal_domain=domain,
                sub_query=f"điều kiện thời hạn báo trước thủ tục {question}",
            )
        )
    if any(k in q_low for k in ["phạt", "bồi thường", "vi phạm", "trái pháp luật", "trách nhiệm", "vô hiệu"]):
        issues.append(
            LegalIssueItem(
                issue=f"Xác định hậu quả pháp lý, nghĩa vụ bồi thường hoặc chế tài xử lý vi phạm trong lĩnh vực {domain}.",
                legal_domain=domain,
                sub_query=f"nghĩa vụ bồi thường chế tài vi phạm trái pháp luật {question}",
            )
        )
    return issues


class LegalAgentState(TypedDict, total=False):
    question: str
    conversation_id: str | None
    as_of_date: str | None
    issues: list[LegalIssueItem]
    retrieval_queries: list[str]
    evidences: list[RetrievedEvidence]
    draft_answer: str
    citations: list[CitationItem]
    citation_status: str
    attempts: int
    max_attempts: int
    correction_steps: list[SelfCorrectionStep]
    pipeline_trace: list[PipelineTraceStep]


@dataclass
class LegalAgentOrchestrator:
    retriever: LegalRetrieverProtocol
    validator: CitationValidator = field(default_factory=CitationValidator)
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    max_attempts: int = 2

    def _analyze_and_decompose(self, state: LegalAgentState) -> LegalAgentState:
        question = state["question"]
        issues = _detect_domain_and_issues(question)
        state["issues"] = issues
        state["retrieval_queries"] = [i.sub_query or question for i in issues]
        state["pipeline_trace"].append(
            PipelineTraceStep(
                stage="question_analysis",
                label="Phân tích & phân rã vấn đề pháp lý",
                status="done",
                detail=f"Xác định {len(issues)} vấn đề pháp lý cần đối chiếu trên kho văn bản.",
                duration_ms=8,
            )
        )
        return state

    def _retrieve_evidence(self, state: LegalAgentState, top_k: int = 5) -> LegalAgentState:
        t0 = time.perf_counter()
        available, reason = self.retriever.is_available()
        if not available:
            state["evidences"] = []
            state["pipeline_trace"].append(
                PipelineTraceStep(
                    stage="retrieval_planning",
                    label="Truy xuất kho văn bản Qdrant (RAG)",
                    status="warning",
                    detail=reason,
                    duration_ms=max(int((time.perf_counter() - t0) * 1000), 1),
                )
            )
            return state

        as_of_date = state.get("as_of_date")
        collected: list[RetrievedEvidence] = []
        seen_chunk_ids: set[str] = set()
        for q in state.get("retrieval_queries", []):
            hits = self.retriever.search(q, top_k=top_k, as_of_date=as_of_date)
            for ev in hits:
                key = ev.chunk_id or f"{ev.document_id}:{ev.article}:{ev.content[:40]}"
                if key not in seen_chunk_ids:
                    seen_chunk_ids.add(key)
                    collected.append(ev)

        collected.sort(key=lambda e: e.relevance_score, reverse=True)
        collected = collected[: max(top_k, 6)]
        state["evidences"] = collected
        doc_count = len({e.document_id or e.document_name for e in collected})
        date_note = f" (lọc theo thời điểm hiệu lực {as_of_date})" if as_of_date else ""
        state["pipeline_trace"].append(
            PipelineTraceStep(
                stage="retrieval_planning",
                label="Truy xuất kho văn bản Qdrant (RAG)",
                status="done" if collected else "warning",
                detail=(
                    f"Truy xuất được {len(collected)} đoạn chunk pháp lý thực tế từ {doc_count} văn bản đang kích hoạt (ACTIVE){date_note}."
                    if collected
                    else f"Không tìm thấy đoạn chunk pháp lý nào đủ mức liên quan trong Qdrant{date_note}."
                ),
                duration_ms=max(int((time.perf_counter() - t0) * 1000), 1),
            )
        )
        return state

    def _call_llm_grounded(
        self,
        question: str,
        evidences: list[RetrievedEvidence],
        as_of_date: str | None = None,
    ) -> str | None:
        if not self.llm_api_key or not self.llm_api_key.strip():
            return None

        parsed_as_of = date.fromisoformat(as_of_date) if as_of_date else None
        base_url = (self.llm_base_url or "https://api.openai.com/v1").rstrip("/")
        context_blocks: list[str] = []
        for idx, ev in enumerate(evidences, start=1):
            loc = ", ".join(p for p in [ev.chapter, ev.article, ev.clause, ev.point] if p) or "Nội dung văn bản"
            validity_label, _ = evaluate_document_validity(
                ev.effective_date, ev.expiry_date, ev.document_status, as_of=parsed_as_of
            )
            context_blocks.append(
                f"[{idx}] Văn bản: {ev.document_name} | Số hiệu: {ev.document_number or 'Chưa xác định'} | "
                f"Cơ quan ban hành: {ev.issuing_authority or 'Chưa xác định'} | Ngày ban hành: {ev.issue_date or 'Chưa xác định'} | "
                f"Vị trí: {loc} | Hiệu lực: {validity_label} (ngày hiệu lực: {ev.effective_date or 'Chưa xác định'}) | "
                f"Phiên bản dữ liệu: Version {ev.version_number or 1} | Chunk ID: {ev.chunk_id}\nNội dung nguyên văn:\n{ev.content}"
            )

        system_prompt = (
            "Bạn là trợ lý tra cứu pháp luật Việt Nam. "
            "CHỈ được trả lời dựa trên các đoạn trích văn bản pháp luật được cung cấp dưới đây. "
            "TUYỆT ĐỐI KHÔNG tự bịa số hiệu văn bản, Điều, Khoản, Điểm hoặc nội dung không có trong nguồn. "
            "Trình bày rõ ràng theo 6 mục: 1. Tóm tắt vấn đề; 2. Căn cứ pháp lý; 3. Phân tích và giải thích; "
            "4. Kết luận; 5. Nguồn tham khảo; 6. Trạng thái kiểm tra trích dẫn."
        )
        user_prompt = f"Câu hỏi: {question}\n\nNguồn căn cứ pháp lý thực tế:\n\n" + "\n\n".join(context_blocks)

        try:
            resp = httpx.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.llm_api_key.strip()}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.llm_model or "gpt-4o-mini",
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=20.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                if content and content.strip():
                    return content.strip()
        except Exception as exc:
            logger.warning("Không thể gọi LLM API (%s); fallback tổng hợp nguyên văn cấu trúc 6 phần từ Qdrant.", exc)
        return None

    @staticmethod
    def _build_extractive_grounded_answer(
        question: str,
        issues: list[LegalIssueItem],
        citations: list[CitationItem],
        overall_status: str,
        llm_configured: bool,
        as_of_date: str | None = None,
    ) -> tuple[str, StructuredAnswerSections]:
        """
        Tổng hợp câu trả lời cấu trúc 6 phần chuẩn (Mục 5.2) bám sát 100% các chunk thực tế truy xuất từ Qdrant.
        """
        domain = issues[0].legal_domain if issues and issues[0].legal_domain else "Pháp luật Việt Nam"
        time_clause = f" (đối chiếu hiệu lực tại thời điểm {as_of_date})" if as_of_date else ""
        sec1 = (
            f"Câu hỏi đề cập đến tình huống pháp lý thuộc lĩnh vực **{domain}**{time_clause}: "
            + "; ".join(i.issue for i in issues)
        )

        basis_lines: list[str] = []
        analysis_lines: list[str] = []
        ref_lines: list[str] = []

        for idx, cit in enumerate(citations, start=1):
            loc_parts = [p for p in [cit.chapter, cit.article, cit.clause, cit.point] if p]
            loc_str = " · ".join(loc_parts) if loc_parts else "Nội dung văn bản"
            ver_str = f"Version {cit.version_number}" if cit.version_number else "Version 1"
            basis_lines.append(
                f"- **{cit.document_name}** | Số hiệu: `{cit.document_number or 'Chưa xác định'}` | "
                f"Cơ quan ban hành: {cit.issuing_authority or 'Chưa xác định'} | "
                f"Ngày ban hành: {cit.issue_date or 'Chưa xác định'} | "
                f"Ngày hiệu lực: {cit.effective_date or 'Chưa xác định'} ({cit.validity_status or 'Chưa xác định'}) | "
                f"Vị trí: **{loc_str}** ({ver_str})"
            )
            analysis_lines.append(f"- Theo **{loc_str}** ({cit.document_name}):\n  \"{cit.evidence}\"")
            ref_lines.append(
                f"[{idx}] {cit.document_name} ({cit.document_number or 'Chưa rõ số hiệu'}) — {loc_str} "
                f"[Mã chunk: {cit.chunk_id or 'N/A'} | Dữ liệu: {ver_str}]"
            )

        sec2 = "\n".join(basis_lines) if basis_lines else "Chưa tìm thấy điều khoản cụ thể."
        sec3 = "\n".join(analysis_lines) if analysis_lines else "Chưa đủ căn cứ nguyên văn để phân tích chi tiết."

        unique_docs = list(dict.fromkeys(c.document_name for c in citations))
        top_locs = ", ".join(
            dict.fromkeys(
                " ".join(p for p in [c.article, c.clause, c.point] if p) or c.document_name
                for c in citations[:3]
            )
        )
        sec4 = (
            f"Trong phạm vi dữ liệu pháp luật đã được kiểm chứng từ {', '.join(unique_docs)} ({top_locs}), "
            f"tình huống của bạn được điều chỉnh trực tiếp bởi các quy định nêu trên. "
            f"Người dùng cần đối chiếu điều kiện cụ thể (loại hợp đồng, thời hạn báo trước, căn cứ thực tế) với nguyên văn điều khoản đã trích dẫn."
        )
        sec5 = "\n".join(ref_lines)
        sec6 = (
            f"**{overall_status}** — Đã kiểm tra mối liên hệ ngữ nghĩa và cấu trúc giữa câu hỏi và {len(citations)} đoạn bằng chứng gốc bằng Citation Validator."
        )
        if not llm_configured:
            sec6 += " (Tổng hợp nguyên văn trực tiếp từ Qdrant do chưa cấu hình LLM_API_KEY)."

        sections = StructuredAnswerSections(
            issue_summary=sec1,
            legal_basis_summary=sec2,
            analysis_explanation=sec3,
            conclusion=sec4,
            reference_sources_note=sec5,
            citation_status_summary=sec6,
        )

        full_text = (
            f"1. Tóm tắt vấn đề\n{sec1}\n\n"
            f"2. Căn cứ pháp lý\n{sec2}\n\n"
            f"3. Phân tích và giải thích\n{sec3}\n\n"
            f"4. Kết luận\n{sec4}\n\n"
            f"5. Nguồn tham khảo\n{sec5}\n\n"
            f"6. Trạng thái kiểm tra trích dẫn\n{sec6}"
        )
        return full_text, sections

    def run_live(
        self,
        question: str,
        conversation_id: str | None = None,
        as_of_date: str | None = None,
    ) -> ChatResponse:
        """
        Thực thi luồng LIVE MODE thật với RAG + Qdrant + Citation Validator + Data Versioning.
        Nếu không tìm thấy căn cứ pháp lý đủ tin cậy trong Qdrant, TUYỆT ĐỐI KHÔNG tự tạo nguồn giả
        mà thông báo rõ chưa có đủ dữ liệu để kết luận (trạng thái UNVERIFIED).
        """
        started = time.perf_counter()
        norm_as_of = normalize_date_str(as_of_date) if as_of_date else None
        parsed_as_of = date.fromisoformat(norm_as_of) if norm_as_of else None

        state: LegalAgentState = {
            "question": question,
            "conversation_id": conversation_id or str(uuid.uuid4()),
            "as_of_date": norm_as_of,
            "attempts": 0,
            "max_attempts": self.max_attempts,
            "correction_steps": [],
            "pipeline_trace": [],
        }

        state = self._analyze_and_decompose(state)
        state = self._retrieve_evidence(state, top_k=5)

        evidences = state.get("evidences", [])
        verified_evidences = [ev for ev in evidences if ev.content and ev.document_name]

        def _insufficient_response(reason_text: str) -> ChatResponse:
            state["pipeline_trace"].append(
                PipelineTraceStep(
                    stage="citation_validator",
                    label="Kiểm tra trích dẫn (LIVE)",
                    status="warning",
                    detail=f"Trả trạng thái UNVERIFIED vì {reason_text}.",
                    duration_ms=5,
                )
            )
            elapsed_ms = max(int((time.perf_counter() - started) * 1000), 10)
            msg = (
                "Hệ thống chưa có đủ dữ liệu pháp luật đáng tin cậy để kết luận cho câu hỏi này.\n\n"
                f"- Nguyên nhân: {reason_text}.\n"
                "- Nguyên tắc an toàn pháp lý: LEGAL ASSISTANT không tự bịa số hiệu văn bản, Điều, Khoản, Điểm hoặc suy diễn ngoài kho dữ liệu.\n"
                "- Khuyến nghị: Vui lòng bổ sung văn bản pháp luật liên quan vào kho tài liệu quản trị và đồng bộ lên Qdrant."
            )
            return ChatResponse(
                request_id=str(uuid.uuid4()),
                conversation_id=state["conversation_id"],
                question=question,
                as_of_date=norm_as_of,
                answer=msg,
                structured_sections=StructuredAnswerSections(
                    issue_summary=f"Câu hỏi cần tra cứu: {question}",
                    legal_basis_summary="Chưa tìm thấy căn cứ pháp lý phù hợp trong kho dữ liệu đang kích hoạt (ACTIVE).",
                    analysis_explanation=f"Nguyên nhân: {reason_text}.",
                    conclusion="Hệ thống chưa có đủ dữ liệu để đưa ra kết luận pháp lý xác thực.",
                    reference_sources_note="Không có nguồn trích dẫn đạt ngưỡng kiểm chứng.",
                    citation_status_summary="UNVERIFIED — Chưa đủ bằng chứng pháp lý trong kho dữ liệu.",
                ),
                analysis=state.get("issues", []),
                citations=[],
                citation_status="UNVERIFIED",
                self_correction=SelfCorrectionInfo(
                    attempts=state["attempts"],
                    performed=state["attempts"] > 0,
                    max_attempts=self.max_attempts,
                    steps=state["correction_steps"],
                ),
                pipeline_trace=state["pipeline_trace"],
                is_mock=False,
                app_mode="live",
                processing_time_ms=elapsed_ms,
                created_at=datetime.now(timezone.utc),
            )

        if not verified_evidences:
            available, q_reason = self.retriever.is_available()
            reason = (
                f"kho vector Qdrant chưa sẵn sàng ({q_reason})"
                if not available
                else "không tìm thấy căn cứ pháp lý phù hợp trong cơ sở dữ liệu hiện có"
            )
            return _insufficient_response(reason)

        def build_validated_citations(evs: list[RetrievedEvidence]) -> tuple[list[CitationItem], str]:
            built: list[CitationItem] = []
            pass_cnt = 0
            fail_cnt = 0
            for ev in evs:
                validity_label, validity_note = evaluate_document_validity(
                    ev.effective_date,
                    ev.expiry_date,
                    ev.document_status,
                    as_of=parsed_as_of,
                )
                validation = self.validator.validate(claim=question, evidence=ev.content, is_mock_source=False)
                if validation.status == "PASS":
                    pass_cnt += 1
                elif validation.status == "FAIL":
                    fail_cnt += 1

                reason_full = f"{validation.reason} | Kiểm tra hiệu lực: {validity_note}"
                built.append(
                    CitationItem(
                        claim=question,
                        chunk_id=ev.chunk_id,
                        document_id=ev.document_id,
                        version_id=ev.version_id,
                        version_number=ev.version_number or 1,
                        document_name=ev.document_name,
                        document_number=ev.document_number,
                        issuing_authority=ev.issuing_authority,
                        issue_date=ev.issue_date,
                        chapter=ev.chapter,
                        article=ev.article,
                        clause=ev.clause,
                        point=ev.point,
                        evidence=ev.content,
                        source=ev.source,
                        effective_date=ev.effective_date,
                        expiry_date=ev.expiry_date,
                        validity_status=validity_label,
                        relevance_score=ev.relevance_score,
                        validation_status=validation.status,
                        validation_reason=reason_full,
                    )
                )

            if pass_cnt > 0:
                overall = "PASS"
            elif fail_cnt > 0:
                overall = "FAIL"
            else:
                overall = "UNVERIFIED"
            return built, overall

        citations, overall_status = build_validated_citations(verified_evidences)

        # Self-correction nếu tất cả chunk ban đầu trả FAIL và còn lượt thử
        if overall_status == "FAIL" and state["attempts"] < self.max_attempts:
            state["attempts"] += 1
            expanded = self.retriever.search(question, top_k=8, as_of_date=norm_as_of)
            retry_citations, _ = build_validated_citations(expanded)
            passing_only = [c for c in retry_citations if c.validation_status == "PASS"]
            if passing_only:
                citations = passing_only
                overall_status = "PASS"
                detail_msg = f"Đã mở rộng truy xuất Top-8 và giữ lại {len(passing_only)} trích dẫn đạt kiểm chứng PASS."
                state["correction_steps"].append(
                    SelfCorrectionStep(
                        attempt=state["attempts"],
                        initial_status="FAIL",
                        action="Mở rộng truy xuất Qdrant Top-8 và lọc bỏ trích dẫn không hỗ trợ trực tiếp.",
                        resulting_status="PASS",
                        detail=detail_msg,
                    )
                )
            else:
                state["correction_steps"].append(
                    SelfCorrectionStep(
                        attempt=state["attempts"],
                        initial_status="FAIL",
                        action="Mở rộng truy xuất Qdrant Top-8 và đối chiếu lại bằng Citation Validator.",
                        resulting_status="UNVERIFIED",
                        detail="Sau khi truy xuất lại vẫn không có điều khoản chứng minh trực tiếp cho câu hỏi; từ chối kết luận thiếu căn cứ.",
                    )
                )
                return _insufficient_response(
                    "các văn bản hiện có trong kho dữ liệu không chứa quy định chứng minh trực tiếp cho vấn đề được hỏi"
                )
        else:
            passing_only = [c for c in citations if c.validation_status == "PASS"]
            if passing_only:
                citations = passing_only
            elif overall_status != "PASS":
                return _insufficient_response(
                    "chưa tìm thấy điều khoản có độ khớp trực tiếp đủ tin cậy cho câu hỏi"
                )

        structured_text, sections = self._build_extractive_grounded_answer(
            question=question,
            issues=state.get("issues", []),
            citations=citations,
            overall_status=overall_status,
            llm_configured=bool(self.llm_api_key and self.llm_api_key.strip()),
            as_of_date=norm_as_of,
        )
        llm_answer = self._call_llm_grounded(question, verified_evidences, as_of_date=norm_as_of)
        final_answer = llm_answer or structured_text

        state["pipeline_trace"].append(
            PipelineTraceStep(
                stage="citation_validator",
                label="Kiểm tra trích dẫn & hiệu lực văn bản",
                status="done" if overall_status == "PASS" else "warning",
                detail=f"Trạng thái tổng hợp: {overall_status} ({len(citations)} nguồn trích dẫn gắn chunk & phiên bản thực tế).",
                duration_ms=10,
            )
        )

        elapsed_ms = max(int((time.perf_counter() - started) * 1000), 10)
        return ChatResponse(
            request_id=str(uuid.uuid4()),
            conversation_id=state["conversation_id"],
            question=question,
            as_of_date=norm_as_of,
            answer=final_answer,
            conclusion=sections.conclusion,
            explanation=sections.analysis_explanation,
            structured_sections=sections,
            analysis=state.get("issues", []),
            citations=citations,
            citation_status=overall_status,  # type: ignore[arg-type]
            self_correction=SelfCorrectionInfo(
                attempts=state["attempts"],
                performed=state["attempts"] > 0,
                max_attempts=self.max_attempts,
                steps=state["correction_steps"],
            ),
            pipeline_trace=state["pipeline_trace"],
            is_mock=False,
            app_mode="live",
            processing_time_ms=elapsed_ms,
            created_at=datetime.now(timezone.utc),
        )
