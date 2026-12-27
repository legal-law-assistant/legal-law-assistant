
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


# 0. Tin nhắn lịch sử hội thoại (chỉ chấp nhận user và assistant)
class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"] = Field(
        ...,
        description="Vai trò tin nhắn trong hội thoại (chỉ user hoặc assistant)",
    )
    content: str = Field(
        ...,
        min_length=1,
        max_length=1200,
        description="Nội dung tin nhắn (tối đa 1.200 ký tự)",
    )

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Nội dung lịch sử không được để trống.")
        return clean[:1200]


# 1. Schema cho câu hỏi gửi lên Backend
class AskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Câu hỏi pháp luật của người dùng",
        examples=[
            "Người lao động muốn đơn phương nghỉ việc thì phải báo trước bao nhiêu ngày?"
        ],
    )

    conversation_id: str | None = Field(
        default=None,
        description="Mã cuộc hội thoại, nếu có",
    )

    as_of_date: str | None = Field(
        default=None,
        description="Ngày hiệu lực áp dụng (định dạng YYYY-MM-DD), nếu có",
    )

    history: list[HistoryMessage] | None = Field(
        default=None,
        max_length=12,
        description="Lịch sử hội thoại tùy chọn (Backend luôn ưu tiên lịch sử lưu trên server theo tài khoản)",
    )

    request_id: str | None = Field(
        default=None,
        max_length=80,
        description="Mã định danh chống gửi trùng yêu cầu (idempotency key), nếu có",
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Câu hỏi không được để trống.")

        return value

    @field_validator("as_of_date")
    @classmethod
    def validate_as_of_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        clean = value.strip()
        if not clean:
            return None
        try:
            datetime.strptime(clean, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("Ngày hiệu lực không hợp lệ. Vui lòng dùng định dạng YYYY-MM-DD.") from exc
        return clean


# 2. Các trạng thái kiểm tra trích dẫn
CitationStatus = Literal[
    "NOT_VALIDATED",
    "VALID",
    "INVALID",
    "PARTIALLY_VALID",
]


# 3. Schema cho từng trích dẫn pháp luật
class Citation(BaseModel):
    document_name: str = Field(
        ...,
        description="Tên văn bản pháp luật",
    )

    document_number: str | None = Field(
        default=None,
        description="Số hiệu văn bản pháp luật",
    )

    article: str | None = Field(
        default=None,
        description="Điều được trích dẫn",
    )

    clause: str | None = Field(
        default=None,
        description="Khoản được trích dẫn",
    )

    point: str | None = Field(
        default=None,
        description="Điểm được trích dẫn",
    )

    url: str | None = Field(
        default=None,
        description="Đường dẫn đến văn bản nguồn",
    )

    excerpt: str = Field(
        ...,
        description="Đoạn nội dung được trích dẫn",
    )

    validation_status: CitationStatus = Field(
        default="NOT_VALIDATED",
        description="Trạng thái xác minh của trích dẫn",
    )

    document_id: str | None = Field(
        default=None,
        description="Mã định danh văn bản trong hệ thống",
    )

    version_id: str | None = Field(
        default=None,
        description="Mã phiên bản văn bản",
    )

    chunk_id: str | None = Field(
        default=None,
        description="Mã đoạn văn bản nguồn",
    )

    issue_date: str | None = Field(
        default=None,
        description="Ngày ban hành văn bản (YYYY-MM-DD)",
    )

    effective_date: str | None = Field(
        default=None,
        description="Ngày hiệu lực văn bản (YYYY-MM-DD)",
    )


# 4. Schema cho kết quả trả về Frontend
class AskResponse(BaseModel):
    answer: str = Field(
        ...,
        description="Câu trả lời cho câu hỏi pháp luật",
    )

    citations: list[Citation] = Field(
        default_factory=list,
        description="Danh sách trích dẫn được sử dụng",
    )

    citation_status: CitationStatus = Field(
        default="NOT_VALIDATED",
        description="Trạng thái xác minh trích dẫn của câu trả lời",
    )

    request_id: str = Field(
        ...,
        description="Mã định danh của yêu cầu",
    )

    conversation_id: str | None = Field(
        default=None,
        description="Mã cuộc hội thoại thực tế tại Backend",
    )

    as_of_date: str | None = Field(
        default=None,
        description="Ngày hiệu lực đã áp dụng cho truy vấn",
    )

    app_mode: str | None = Field(
        default=None,
        description="Trạng thái runtime thực tế (live | demo | degraded)",
    )

    is_mock: bool | None = Field(
        default=None,
        description="Đánh dấu câu trả lời có phải từ chế độ mô phỏng/demo hay không",
    )

    self_correction_attempts: int = Field(
        default=0,
        description="Số lần tự kiểm chứng/sửa lỗi thực tế của Agent",
    )

    retry_count: int = Field(
        default=0,
        description="Số lượt retry thực tế từ Agent",
    )

    history_used: bool = Field(
        default=False,
        description="Đánh dấu Agent có sử dụng ngữ cảnh lịch sử hội thoại hay không",
    )

    history_saved: bool = Field(
        default=True,
        description="Trạng thái lưu lịch sử hội thoại vào cơ sở dữ liệu",
    )

    history_save_error: str | None = Field(
        default=None,
        description="Thông báo lỗi nếu lưu lịch sử thất bại (vẫn giữ nguyên câu trả lời)",
    )

    limitations: list[str] = Field(
        default_factory=list,
        description="Các giới hạn hoặc cảnh báo hiệu lực/ngữ cảnh nếu có",
    )
