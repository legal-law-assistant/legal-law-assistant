# CHÆ¯Æ NG 4: KIáº¾N TRÃšC, BACKEND, FRONTEND, TÃCH Há»¢P API & Ká»ŠCH Báº¢N DEMO

**Dá»± Ã¡n:** Legal Law Assistant â€” Trá»£ lÃ½ tra cá»©u phÃ¡p luáº­t Viá»‡t Nam thÃ´ng minh báº±ng AI
**Phá»¥ trÃ¡ch:** Äá»— LÃª HÃ¢n (Frontend & Backend Integration)
**Branch:** `feature/han-cloud-deployment` (táº¡o tá»« `feature/han-integration` @ `bf78c88`)

---

## 4.1. Kiáº¿n trÃºc tá»•ng thá»ƒ há»‡ thá»‘ng
```text
Frontend (3D World UI_07 + User/Admin Portal + Swagger Explorer)
   â”‚  HTTPS / REST API (?api=<BACKEND_URL> | same-origin)
   â–¼
Backend FastAPI (backend/main.py â€” 72 OpenAPI paths, 52/52 FE endpoints)
   â”œâ”€â”€ Auth / JWT / RBAC (Guest: 401 | USER: 403 | ADMIN: 200)
   â”œâ”€â”€ Team Bridge (backend/services/team_bridge.py)
   â”‚     â”œâ”€â”€ LangGraph Agent (agent/runner.py â€” nhÃ¡nh Ãnh)
   â”‚     â”œâ”€â”€ Citation Validator (Ä‘á»‘i chiáº¿u Ä‘iá»u luáº­t, sá»‘ hiá»‡u, ngÃ y ban hÃ nh)
   â”‚     â””â”€â”€ RAG Retrieval (rag/truy_xuat.py & rag/pgvector_retriever.py â€” nhÃ¡nh Hiá»n)
   â”œâ”€â”€ Vector Database:
   â”‚     â”œâ”€â”€ Cloud: Supabase PostgreSQL 17.12 + pgvector 0.8.2 (6.632 chunks / 65 VB, 1.024-dim Cosine)
   â”‚     â””â”€â”€ Local backup: Qdrant (phap_luat, 6.632 points / 65 VB, snapshot 93.2 MB)
   â””â”€â”€ LLM: Gemini (gemini-3.1-flash-lite, cÃ³ bounded exponential backoff cho HTTP 429)
```

---

## 4.2. Backend FastAPI & Báº£o máº­t
- **Entrypoint thá»‘ng nháº¥t:** `backend/main.py` (tÆ°Æ¡ng thÃ­ch Docker `${PORT:-8000}`, Hugging Face Spaces `:7860`, vÃ  Vercel Python ASGI `api/index.py`).
- **Sá»‘ lÆ°á»£ng API:** **72 OpenAPI paths** (gá»“m core `/health`, `/api/v1/ask`, `/api/v1/integration-status`, `/api/v1/team-data/*`, `/api/v1/qdrant/documents` vÃ  full router Auth/Chat/History/Saved/Documents/Citations/Agent/RAG/Admin/Evaluation).
- **Báº£o máº­t:**
  - `_guard_write_access`: cháº·n Guest (`401`) vÃ  USER (`403`) trÃªn API ghi/xÃ³a/scan/upload; chá»‰ ADMIN (`200`).
  - `JWT_SECRET_KEY`, `DEFAULT_ADMIN_PASSWORD`, `DEFAULT_USER_PASSWORD` báº¯t buá»™c qua biáº¿n mÃ´i trÆ°á»ng khi `APP_ENV=production`.
  - CORS Ä‘á»c tá»« `CORS_ORIGINS` (khÃ´ng dÃ¹ng `*` khi `allow_credentials=True`).
  - KhÃ´ng commit `.env`, API key, snapshot, hay database local.
- **Kiá»ƒm thá»­:** `37/37 pytest PASS` (`test_main.py` 9/9, `test_auth_and_rbac.py` 3/3, `agent/tests/` 25/25).

---

## 4.3. Frontend & ÄÃ³ng gÃ³i UI
- **PhiÃªn báº£n hiá»‡n hÃ nh:** `UI_07` (báº£o toÃ n Ä‘áº§y Ä‘á»§ `UI_01` â†’ `UI_07`, SHA256 khÃ¡c biá»‡t tá»«ng báº£n).
- **CÃ¡c trang chÃ­nh (`frontend/packaged_ui/`):** `index.html` (3D World), `portal.html` (User/Admin Portal), `swagger.html` (Swagger Explorer), `video.html` (thuyáº¿t minh 12 cáº£nh).
- **PhÃ¢n loáº¡i dá»¯ liá»‡u tháº­t (4 tháº» 2Ã—2 tá»« Qdrant/Supabase):**
  - **GiÃ¡o dá»¥c:** `25` vÄƒn báº£n (`1.372` chunks)
  - **Giao thÃ´ng:** `14` vÄƒn báº£n (`1.199` chunks)
  - **DÃ¢n sá»±:** `13` vÄƒn báº£n (`2.631` chunks)
  - **Lao Ä‘á»™ng:** `13` vÄƒn báº£n (`1.430` chunks)
  - **Tá»•ng:** **`65` vÄƒn báº£n / `6.632` chunks** (hiá»ƒn thá»‹ kÃ¨m `so_hieu`, `loai_van_ban`, `ngay_ban_hanh`, trÃ­ch dáº«n & ná»™i dung máº«u tháº­t).
- **Káº¿t ná»‘i API Ä‘á»™ng:** Æ°u tiÃªn `?api=` â†’ `window.LEGAL_API_BASE` â†’ `LegalApp.getApiBase()` â†’ `localStorage`; khi máº¥t káº¿t ná»‘i hiá»ƒn thá»‹ rÃµ `OFFLINE` (khÃ´ng fallback DEMO giáº£).

---

## 4.4. Slide tá»•ng há»£p báº£o vá»‡ (10 slides)
1. **Trang bÃ¬a:** Legal Law Assistant â€” Tra cá»©u phÃ¡p luáº­t thÃ´ng minh, trÃ­ch dáº«n cÃ³ kiá»ƒm chá»©ng.
2. **BÃ i toÃ¡n & Má»¥c tiÃªu:** Giáº£m áº£o giÃ¡c LLM trong tra cá»©u phÃ¡p luáº­t Viá»‡t Nam.
3. **Kiáº¿n trÃºc há»‡ thá»‘ng:** FE 3D + FastAPI + LangGraph Agent + RAG + Citation Validator + Supabase pgvector / Qdrant.
4. **Kho dá»¯ liá»‡u phÃ¡p luáº­t tháº­t:** 65 vÄƒn báº£n / 6.632 chunks (4 lÄ©nh vá»±c: GiÃ¡o dá»¥c 25, Giao thÃ´ng 14, DÃ¢n sá»± 13, Lao Ä‘á»™ng 13), vector 1.024 chiá»u `BAAI/bge-m3`, cÃ³ `ngay_ban_hanh`.
5. **Backend & Báº£o máº­t:** 72 OpenAPI paths, JWT/RBAC (`401`/`403`/`200`), env production, CORS.
6. **Frontend 3D World & Portal (`UI_07`):** 4 tháº» Qdrant tháº­t, tÃ¬m kiáº¿m, xem ná»™i dung, AI Chat, Admin Portal, 7 phiÃªn báº£n UI báº£o toÃ n.
7. **Quy trÃ¬nh há»i Ä‘Ã¡p 7 bÆ°á»›c & Citation Validator:** Truy xuáº¥t vector â†’ PhÃ¢n tÃ­ch váº¥n Ä‘á» â†’ Sinh cÃ¢u tráº£ lá»i (`gemini-3.1-flash-lite`) â†’ Kiá»ƒm chá»©ng trÃ­ch dáº«n (`VALID` / `PARTIALLY_VALID` / `INVALID`).
8. **Kiá»ƒm thá»­ & CI/CD:** 37/37 pytest PASS, GitHub Actions (`Repository structure check` + `Backend Pytest & Docker Build`).
9. **ÄÃ³ng gÃ³i & Triá»ƒn khai Cloud Free:** HF Static Space (FE) + Vercel ASGI (BE) + Supabase pgvector (DB).
10. **Háº¡n cháº¿ & HÆ°á»›ng phÃ¡t triá»ƒn:** GÃ³i Free cÃ³ cold start/sleep; má»Ÿ rá»™ng thÃªm vÄƒn báº£n & ngÃ y hiá»‡u lá»±c Ä‘áº§y Ä‘á»§.

---

## 4.5. Ká»‹ch báº£n Demo báº£o vá»‡ (5â€“7 phÃºt)
1. **Má»Ÿ 3D World (`/world`)** â€” giá»›i thiá»‡u tá»•ng quan 4 nhÃ³m phÃ¡p luáº­t tháº­t (`65 VB Â· 6.632 chunks`).
2. **Báº¥m tháº» `Lao Ä‘á»™ng (13 VB)`** â€” tÃ¬m kiáº¿m `45/2019/QH14`, má»Ÿ xem `ngay_ban_hanh`, trÃ­ch dáº«n vÃ  ná»™i dung tháº­t.
3. **Há»i Ä‘Ã¡p LIVE (`/api/v1/ask`):** *"NgÆ°á»i lao Ä‘á»™ng Ä‘Æ¡n phÆ°Æ¡ng cháº¥m dá»©t há»£p Ä‘á»“ng lao Ä‘á»™ng cáº§n bÃ¡o trÆ°á»›c bao lÃ¢u?"* â†’ chá»‰ ra Ä‘iá»u luáº­t (*Äiá»u 35/36 BLLÄ 2019*) vÃ  tráº¡ng thÃ¡i Citation Validator.
4. **Má»Ÿ User/Admin Portal (`/user`)** â€” minh há»a JWT/RBAC (Guest `401`, USER `403`, ADMIN `200`).
5. **Má»Ÿ Swagger (`/docs`)** â€” show 72 endpoints vÃ  `/health`, `/api/v1/integration-status`.
