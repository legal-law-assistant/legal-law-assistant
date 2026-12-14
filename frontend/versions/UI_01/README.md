# UI_01 — Phiên bản Giao diện Gốc (Immutable Baseline)

> **QUY ĐỊNH BẮT BUỘC:** Đây là phiên bản giao diện gốc `UI_01`. **Tuyệt đối không chỉnh sửa, ghi đè, xóa hoặc thay đổi bất kỳ tệp nào bên trong thư mục này.** Mọi yêu cầu chỉnh sửa tiếp theo phải tạo phiên bản mới theo thứ tự `UI_02` → `UI_23`.

## 1. Phạm vi mã nguồn lưu trữ đầy đủ

Thư mục `frontend/versions/UI_01/` lưu toàn bộ mã nguồn hoàn chỉnh (không chỉ phần diff):

- **`src/`** — Toàn bộ ứng dụng Next.js TypeScript (`app/page.tsx`, `app/layout.tsx`, `app/globals.css`, `app/{admin,chat,citations,documents,evaluation,history,questions,settings}/page.tsx`, `components/Sidebar.tsx`, `services/api.ts`, `types/legal.ts`).
- **`world-3d/`** — Toàn bộ giao diện chạy thực tế gắn FastAPI & GitHub Pages:
  - `world.html`: Màn hình chính **LEGAL AI WORLD 3D** với 3 chế độ (`3D World`, `Legal AI App`, `Presentation`), chuyển đổi `Fallback 2D`, rạp 5 Video và modal xem văn bản gốc.
  - `js/world-scene.js`: Không gian 3D Three.js gồm Tòa nhà Trung tâm (Cân Công Lý), 5 khu vực (`Legal Discovery` với 11 mô hình 3D lĩnh vực, `RAG Library`, `AI Agent Center`, `Citation Validator`, `Demo Arena`) và nhân vật AI Assistant 3D với 5 hoạt ảnh (`idle`, `greeting`, `pointing`, `walking`, `explaining`).
  - `js/world-data.js`: Cấu hình 5 phân khu, 11 lĩnh vực pháp luật ánh xạ trung thực với dữ liệu thật, 5 Video (`VIDEO COMING SOON`), kịch bản phân rã 4 nhánh Agent và 7 chương thuyết trình.
  - `js/world-app.js`: Kết nối API thật với Backend FastAPI, ngăn thông tin 5 khu vực, AI Chat Workspace trả lời chuẩn 5 phần + trích dẫn + kiểm chứng, và Presentation Mode.
  - `index.html`, `video.html`, `js/api.js`, `js/user-portal.js`, `js/admin-portal.js`: Cổng User Portal, Admin Portal RBAC và Standalone Engine cho GitHub Pages.

## 2. Thiết kế & Màu sắc

- **Tông màu chủ đạo:** Xanh navy đậm (`#07142B`, `#0F2544`), xanh dương (`#1D4ED8`), trắng/xanh nhạt (`#EEF5FF`), vàng đồng pháp luật (`#F59E0B`), ánh sáng AI cyan (`#22D3EE`).
- **Font chữ:** `Be Vietnam Pro`, `system-ui`, `sans-serif`.
- **Phong cách:** 3D Isometric Futuristic Legal Campus, Soft Glassmorphism, Floating UI Panels.

## 3. Kết nối Backend FastAPI & Trích dẫn Pháp luật

- Kết nối trực tiếp qua `/api/status`, `/api/legal-documents`, `/api/legal-documents/{id}/chunks`, `/api/questions`, `/api/rag/search`, `/api/agent/analyze`, `/api/citations/validate`, `/api/citations/report`, `/api/chat`, `/api/history`.
- Hiển thị câu trả lời chuẩn 5 phần kèm nguồn văn bản gốc và trạng thái kiểm chứng trung thực (`PASS` / `FAIL` / `INSUFFICIENT EVIDENCE` / `NEEDS_REVIEW`), tuyệt đối không giả mạo `PASS`.
