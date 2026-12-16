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
frontend/
├── src/                           # Mã nguồn Next.js (App Router, Components 3D, Services API, TypeScript Types)
├── world-3d/                      # Phiên bản LEGAL AI WORLD 3D hiện hành (UI_06 Mystical Dark Fantasy) + 12 MP3
├── packaged_ui/                   # Bản đóng gói giao diện chạy độc lập (index.html, portal.html, swagger.html, 12 MP3, 20 VB thật, MO_GIAO_DIEN_3D.bat)
├── versions/                      # Kho lưu trữ bất biến UI_01 -> UI_06 (tối đa UI_23, tuyệt đối không ghi đè bản cũ)
├── scripts/
│   └── ui_version_manager.py      # Script tự động tăng số phiên bản UI_XX, bảo vệ bản cũ, đóng gói lại packaged_ui/ & push feature/frontend
├── CAP_NHAT_PHIEN_BAN_MOI.bat     # Click đúp trên Windows để tự động lưu phiên bản mới + đóng gói + push GitHub
├── public/
├── package.json & package-lock.json
├── next.config.mjs · tailwind.config.ts · postcss.config.mjs · tsconfig.json
├── Dockerfile                     # Dùng với docker-compose.yml của Nguyễn Thị Nhi (feature/devops)
└── .env.example                   # NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Tự động lưu phiên bản mới & giữ nguyên phiên bản cũ (Quy định 23 phiên bản)

Mỗi khi chỉnh sửa giao diện trong `frontend/src/` hoặc `frontend/world-3d/`, chỉ cần chạy **1 lệnh duy nhất** (hoặc click đúp `CAP_NHAT_PHIEN_BAN_MOI.bat`):

```powershell
python frontend/scripts/ui_version_manager.py --bump --note "Mô tả nội dung vừa sửa" --push
```

Script sẽ tự động:
1. Kiểm tra bảo vệ tuyệt đối **`UI_01` và mọi phiên bản cũ** (chặn ngay nếu bản cũ bị sửa/xóa).
2. Tạo thư mục phiên bản mới kế tiếp (**`UI_07`**, **`UI_08`**, ..., tối đa **`UI_23`**) chứa **100% mã nguồn đầy đủ**.
3. Đóng gói lại toàn bộ bản chạy độc lập vào **`frontend/packaged_ui/`** và cập nhật **`MANIFEST.json`** + bảng lịch sử trong `README.md`.
4. Kiểm tra đúng nhánh **`feature/frontend`** (chặn nếu đang ở `main`/`develop`), tạo commit `feat(ui): create UI_XX` và push lên `https://github.com/legal-law-assistant/legal-law-assistant.git`.

## Lịch sử phiên bản giao diện (`UI_01` – `UI_23`)

| Phiên bản | Trạng thái | Mô tả | Commit |
|---|---|---|---|
| **UI_01** | Bất biến (Baseline) | Phiên bản giao diện gốc đầu tiên (Next.js `src/` + LEGAL AI WORLD 3D `world-3d/`) | `feat(ui): create UI_01` |
| **UI_02** | Đã lưu trữ | Galaxy Splash (Cân tách nền) + Intro, 11 mô hình 3D thật, Chatbot kiểu ChatGPT, Admin Analytics, Swagger | `feat(ui): create UI_02` |
| **UI_03** | Đã lưu trữ | Kịch bản 3D xuyên suốt "Một Hành Trình – 11 Câu Chuyện Pháp Luật" liên kết 11 bục 3D | `feat(ui): create UI_03` |
| **UI_04** | Đã lưu trữ | Đọc trọn vẹn 100% nguyên văn 11 câu chuyện + Lời kết, chuẩn hóa "Người dẫn chuyện" | `feat(ui): create UI_04` |
| **UI_05** | Đã lưu trữ | 12 tệp MP3 thuyết minh giọng nữ MC liền mạch không ngắt quãng + đồng bộ thanh tua | `feat(ui): create UI_05` |
| **UI_06** | Đã lưu trữ | Redesign Mystical Dark Fantasy (Volumetric Lighting, Bloom, `focusDomain`, Dark Glassmorphism) + Đóng gói `packaged_ui/` & Tự động quản lý phiên bản | `feat(ui): create UI_06` |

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
| **UI_07** | Đang sử dụng | Kết nối dữ liệu thật từ feature/rag (20 VB thật) & feature/agent (27 danh mục luật, 63 điều luật chuẩn hóa, 60 câu hỏi Ground-Truth) | `feat(ui): create UI_07` |
