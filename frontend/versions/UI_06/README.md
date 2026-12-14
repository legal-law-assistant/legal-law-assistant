# LEGAL AI WORLD — Phiên bản `UI_06` (Mystical Dark Fantasy)

## 1. Tổng quan phiên bản
`UI_06` nâng cấp toàn diện không gian 3D Quảng trường Pháp luật và hệ thống giao diện người dùng (UI/UX) sang phong cách **Mystical Dark Fantasy – Thế giới pháp luật huyền bí**, kết hợp tinh tế giữa sự trang nghiêm của tri thức pháp lý và chiều sâu huyền ảo hiện đại.

## 2. Bảng màu & Tỷ lệ áp dụng
- **Midnight Navy (`#080B1E` · ~65%)**: Nền bầu trời đêm sâu, sương mù chiều sâu không gian, nền chính các bảng kính tối.
- **Deep Purple (`#21123F` · ~20%)**: Bề mặt bục trưng bày, sân khấu Story Theatre, lớp kính tối Dark Glassmorphism.
- **Mystic Violet (`#8B5CF6`) & Magic Cyan (`#35D9F2` · ~10%)**: Ánh sáng thể tích (Volumetric Lighting), Selective Bloom, viền phát sáng bục & panel, tiêu đề sáng rõ.
- **Mystic Pink (`#D946EF`) & Royal Gold (`#D6B36A` · ~5%)**: Quả cầu năng lượng trung tâm, Cán cân Công lý mạ vàng ánh kim, điểm nhấn pháp lý cao cấp.

## 3. Các nâng cấp chính trong `UI_06`
1. **Không gian 3D huyền bí (`world-3d/js/world-scene.js`)**:
   - Tích hợp `EffectComposer` + `UnrealBloomPass` có kiểm soát nhẹ (`threshold: 0.72`, `strength: 0.36`), giữ rõ nét toàn bộ vật thể.
   - Bầu trời đêm với 2 lớp hạt sáng / bụi sao trôi nhẹ và sương mù chiều sâu.
   - Hiệu ứng ánh sáng thể tích (Volumetric Lighting) phủ trên Citadel trung tâm và Quảng trường Khám phá 11 lĩnh vực.
   - Quả cầu năng lượng tím-hồng phát sáng trung tâm quảng trường cùng vòng năng lượng tím & cyan.
   - Mỗi bục trong 11 lĩnh vực có viền hào quang riêng hài hòa và tia sáng tập trung; khi chọn lĩnh vực (trên 3D hoặc bảng điều khiển), hàm `focusDomain()` kích sáng mạnh bục tương ứng và di chuyển camera mượt tới bục đó.
   - Giữ nguyên 100% cấu trúc quảng trường, vị trí 11 bục và 11 mô hình 3D chân thực (riêng đèn giao thông giữ đúng 3 màu **Đỏ – Vàng – Xanh**).
2. **Giao diện Dark Glassmorphism (`world-3d/world.html`, `world-3d/js/world-app.js`, `world-3d/js/world-data.js`)**:
   - Bảng thông tin nền kính tối có viền tím/cyan phát sáng dịu, chữ trắng bạc (`#F1F5FF`) độ tương phản cao, tiêu đề tím sáng (`#C4B5FD`) hoặc cyan (`#35D9F2`).
   - Nút tương tác `.mystic-btn` và `.mystic-btn-primary` có hiệu ứng phát sáng khi hover và click.
3. **Đồng bộ giao diện phụ (`world-3d/js/world-story-player.js`, `world-3d/index.html`, `world-3d/swagger.html`)**:
   - Sân khấu Story Theatre 3D, User/Admin Portal và Swagger Explorer đồng bộ hoàn toàn bảng màu Mystical Dark Fantasy.
4. **Kế thừa trọn vẹn `UI_01` – `UI_05`**:
   - Giữ nguyên toàn bộ 20 văn bản pháp luật thật, 12.679 chunks, 12 file MP3 giọng MC nữ liền mạch (`audio/scene_01.mp3`..`scene_12.mp3`), Chatbot kiểu ChatGPT, Citation Validator 6 tiêu chí, Admin Portal và mọi API Backend FastAPI.
