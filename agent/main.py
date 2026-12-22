"""CLI Entry point để chạy thử Agent tra cứu pháp luật & Citation Validator."""

from __future__ import annotations

import argparse
import json

from agent.runner import LegalAssistantAgent, answer_question, run_agent

__all__ = ["LegalAssistantAgent", "answer_question", "run_agent", "main"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo Agent tra cứu pháp luật & kiểm tra trích dẫn")
    parser.add_argument(
        "--question",
        default=(
            "Một người mua căn hộ đang xây dựng muốn chuyển một khoản tiền trước nhưng không ghi rõ "
            "đặt cọc hay trả trước, đồng thời muốn dùng căn hộ này làm tài sản bảo đảm. "
            "Pháp luật quy định ra sao?"
        ),
        help="Câu hỏi pháp luật cần tra cứu",
    )
    parser.add_argument("--json", action="store_true", help="In kết quả theo định dạng JSON Backend")
    args = parser.parse_args()

    agent = LegalAssistantAgent()
    result = agent.ask(args.question)

    if args.json:
        print(json.dumps(result.to_backend_dict(), ensure_ascii=False, indent=2))
        return

    print("=" * 72)
    print("LEGAL ASSISTANT AGENT - MULTI-DOC RAG & CITATION VALIDATOR")
    print("=" * 72)
    print(f"Provider   : {agent.config.resolve_provider()}")
    print(f"Câu hỏi    : {args.question}")
    print(f"Văn bản    : {result.retrieved_doc_codes}")
    print(
        f"Trạng thái : {result.citation_status} "
        f"(retries={result.retry_count}, self_corrected={result.self_corrected})"
    )
    print(f"Thời gian  : {result.latency_ms} ms")
    print("-" * 72)
    print(result.answer)
    print("-" * 72)
    print(f"Giải thích : {result.explanation}")
    print(f"Số trích dẫn: {len(result.citations)}")


if __name__ == "__main__":
    main()
