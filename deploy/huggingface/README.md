---
title: Legal Law Assistant API
emoji: ⚖️
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Legal Law Assistant (FastAPI + Supabase pgvector + BGE-M3 + Gemini)

Backend FastAPI + 3D World UI (`UI_07`) chạy **miễn phí 100% (16GB RAM, không cần thẻ ngân hàng)** trên **Hugging Face Spaces (Docker)**.

## Secrets cần điền trong Space → Settings → Variables and secrets
- `APP_ENV=production`
- `APP_MODE=live`
- `LLM_PROVIDER=auto`
- `LLM_MODEL=gemini-3.1-flash-lite`
- `GOOGLE_API_KEY` *(key Gemini mới)*
- `SUPABASE_DB_URL` *(URI PostgreSQL + pgvector đã chứa đủ 6.632 vectors / 65 VB)*
- `JWT_SECRET_KEY` *(chuỗi ngẫu nhiên 32+ ký tự)*
- `DEFAULT_ADMIN_PASSWORD`
- `DEFAULT_USER_PASSWORD`
- `CORS_ORIGINS=*` *(hoặc domain cụ thể của Frontend)*

## Endpoint sau khi Space chạy
- `/world` — Giao diện 3D World (`UI_07`)
- `/user` — User / Admin Portal
- `/docs` — Swagger API Docs
- `/health` — Health Check
