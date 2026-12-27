"""Dịch vụ hỏi đáp pháp luật cho endpoint chuẩn nhóm `POST /api/v1/ask` (Đỗ Lê Hân — feature/backend)."""

from __future__ import annotations

try:
    from backend.schemas import AskRequest, AskResponse
    from backend.services.team_bridge import run_team_ask
except ImportError:
    from schemas import AskRequest, AskResponse  # type: ignore
    from services.team_bridge import run_team_ask  # type: ignore


def answer_question(
    request: AskRequest,
    *,
    server_history: list[dict[str, str]] | None = None,
) -> AskResponse:
    """
    Xử lý câu hỏi pháp luật thông qua Team Integration Bridge:
    - Tự động gọi LangGraph Agent (Đặng Thị Ngọc Ánh) + RAG (Nguyễn Thanh Hiền) khi được hợp nhất trong repo.
    - Chỉ sử dụng `server_history` do Backend nạp từ Database theo đúng tài khoản & conversation_id
      (không tin tưởng trường history do client tự khai báo).
    """
    payload = run_team_ask(
        question=request.question,
        conversation_id=request.conversation_id,
        as_of_date=request.as_of_date,
        history=server_history,
        request_id=request.request_id,
    )
    return AskResponse(**payload)
