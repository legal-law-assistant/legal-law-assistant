# BACKEND — Đỗ Lê Hân (`feature/backend`)

Thư mục này chứa toàn bộ mã nguồn **Backend FastAPI** của **Đỗ Lê Hân**, đã được chuẩn hóa để:
1. Tương thích 100% với cấu trúc nhánh `feature/backend` của repository nhóm (`legal-law-assistant`).
2. Kết nối trực tiếp với **RAG (`feature/rag` — Nguyễn Thanh Hiền)**, **LangGraph Agent & Citation Validator (`feature/agent` — Đặng Thị Ngọc Ánh)** và **DevOps/Docker (`feature/devops` — Nguyễn Thị Nhi)**.
3. Tích hợp trọn vẹn hệ thống Production FastAPI (Auth/JWT/RBAC, Document Versioning, CRUD 20 văn bản pháp luật, Chat 7 bước, History, Saved, Admin Portal, Swagger & LEGAL AI WORLD 3D `UI_06`).

## Cấu trúc thư mục

```text
backen/
├── main.py                      # Entrypoint FastAPI chuẩn nhóm (GET /health, GET /, POST /api/v1/ask, /world, /user, /admin, /swagger)
├── schemas.py                   # Pydantic schemas chuẩn nhóm (AskRequest, AskResponse, Citation, CitationStatus) khớp agent/schemas.py
├── services/
│   ├── chat_service.py          # Hàm answer_question(AskRequest) -> AskResponse
│   └── team_bridge.py           # Cầu nối tự động kết nối agent.runner.LegalAssistantAgent (Ánh) + rag.truy_xuat.tim_kiem / chunks.jsonl (Hiền)
├── app/                         # Toàn bộ Production FastAPI Backend (Auth/RBAC, Versioning, CRUD VB, Chat, History, Saved, Admin, Eval)
│   ├── main.py
│   ├── core/                    # config.py, database.py, security.py
│   ├── schemas/                 # legal.py
│   ├── api/                     # routes.py + routers/ (auth.py, saved.py, admin.py, version.py)
│   └── services/                # chat_service.py, ai_integration.py, legal_ingestion_service.py, document_converter.py, ...
├── static/                      # Giao diện LEGAL AI WORLD 3D (UI_06 Mystical Dark Fantasy) + Portal + Swagger + 12 MP3 thuyết minh
├── tests/
│   ├── test_main.py             # Unit test chuẩn nhóm cho /health, /, /api/v1/ask, /api/v1/integration-status
│   ├── test_api.py              # Kiểm thử API cốt lõi
│   ├── test_auth_and_rbac.py    # Kiểm thử phân quyền USER / ADMIN
│   ├── test_legal_ingestion.py  # Kiểm thử nạp & phiên bản văn bản pháp luật
│   ├── test_portals_and_workflow.py
│   └── test_upgrade_requirements.py
├── requirements.txt             # Hợp nhất thư viện Backend + RAG (Qdrant) + Agent (LangGraph)
├── Dockerfile                   # Docker image dùng với docker-compose.yml của Nhi
└── .env.example                 # Mẫu biến môi trường dùng chung toàn nhóm
```

## Cách chạy & tích hợp vào nhánh `feature/backend`

1. Khi đưa vào repo nhóm `legal-law-assistant`, sao chép toàn bộ nội dung thư mục `backen/` vào thư mục `backend/` trên nhánh `feature/backend`.
2. Cài đặt thư viện:
   ```bash
   pip install -r backend/requirements.txt
   ```
3. Chạy máy chủ Backend (chế độ chuẩn nhóm + tích hợp đủ 3D World & API):
   ```bash
   uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   *(Hoặc chạy chế độ trang chủ 3D World trực tiếp tại `/`: `uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload`)*
4. Chạy bộ kiểm thử tự động:
   ```bash
   pytest backend/tests/test_main.py -v
   ```
5. Kiểm tra kết nối giữa Backend ↔ RAG (Hiền) ↔ Agent (Ánh):
   - Mở `http://127.0.0.1:8000/api/v1/integration-status`
   - Mở Swagger UI: `http://127.0.0.1:8000/docs`
   - Mở Thế giới Pháp luật 3D (`UI_06`): `http://127.0.0.1:8000/world`
