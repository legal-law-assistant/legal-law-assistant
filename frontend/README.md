# FRONTEND — Đỗ Lê Hân (`feature/frontend`)

Thư mục này chứa toàn bộ mã nguồn **Frontend** của **Đỗ Lê Hân**, đã tích hợp đầy đủ:
1. **Ứng dụng Next.js + React + TypeScript + Tailwind + React Three Fiber (`src/`)**:
   - Đầy đủ các trang: Thế giới Pháp luật 3D (`/`), Hỏi đáp pháp luật (`/chat`), Văn bản pháp luật (`/documents`), Kiểm chứng trích dẫn (`/citations`), Đánh giá 4 mô hình (`/evaluation`), Lịch sử (`/history`), Ngân hàng 269 câu hỏi (`/questions`), Admin Portal (`/admin`), Cài đặt (`/settings`).
   - Lớp `src/services/api.ts` hỗ trợ đồng thời **cả API Production (`/api/chat`, `/api/rag/search`, `/api/agent/analyze`, `/api/citations/validate`, `/api/admin/*`) lẫn hợp đồng API chuẩn nhóm (`POST /api/v1/ask`, `GET /api/v1/integration-status`)** kết nối với RAG của Hiền & LangGraph Agent của Ánh.
2. **Thế giới Pháp luật 3D chạy trực tiếp (`world-3d/` — Phiên bản `UI_06` Mystical Dark Fantasy)**:
   - Không gian 3D Three.js với Volumetric Lighting, Selective Bloom, 11 mô hình 3D chân thực, `focusDomain()` bay camera & chiếu sáng từng bục.
   - Rạp chiếu 3D "Một Hành Trình – 11 Câu Chuyện Pháp Luật" với dàn 6 nhân vật xuyên suốt và **12 tệp MP3 thuyết minh giọng nữ MC liền mạch (`audio/scene_01.mp3` → `scene_12.mp3`)**.
   - Giao diện Dark Glassmorphism cho Chatbot kiểu ChatGPT, User/Admin Portal và Interactive Swagger Explorer.
3. **Kho Quản lý Phiên bản Giao diện (`versions/UI_01` → `versions/UI_06`)**:
   - Bảo toàn nguyên vẹn toàn bộ 6 phiên bản giao diện theo quy định quản lý 23 phiên bản (`UI_01` bất biến).

## Cấu trúc thư mục

```text
fontend/
├── src/                         # Mã nguồn Next.js (App Router, Components 3D, Services API, TypeScript Types)
├── world-3d/                    # Phiên bản LEGAL AI WORLD 3D (UI_06 Mystical Dark Fantasy) + 12 MP3 + Portal + Swagger
├── versions/                    # Kho lưu trữ đầy đủ các phiên bản UI_01 -> UI_06 (không ghi đè bản cũ)
├── public/
├── package.json & package-lock.json
├── next.config.mjs · tailwind.config.ts · postcss.config.mjs · tsconfig.json
├── Dockerfile                   # Dùng với docker-compose.yml của Nguyễn Thị Nhi (feature/devops)
└── .env.example                 # NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Cách chạy & tích hợp vào nhánh `feature/frontend`

1. Khi đưa vào repo nhóm `legal-law-assistant`, sao chép toàn bộ nội dung thư mục `fontend/` vào thư mục `frontend/` trên nhánh `feature/frontend`.
2. Cài đặt và chạy Next.js:
   ```bash
   cd frontend
   npm install
   npx tsc --noEmit
   npm run dev
   ```
   *(Cấu hình biến môi trường `NEXT_PUBLIC_API_URL=http://localhost:8000` để kết nối trực tiếp tới Backend của Hân).*
3. Mở bản **3D Interactive World (`UI_06`)**:
   - Chạy cùng Backend FastAPI tại `http://127.0.0.1:8000/world` (hoặc xuất bản tĩnh lên GitHub Pages từ `world-3d/`).
