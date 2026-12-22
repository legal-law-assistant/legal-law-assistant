#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tạo bo_cau_hoi_danh_gia.csv và KIỂM TRA đáp án đối chiếu với chunks.jsonl (nguyên văn điều luật).
Mỗi câu: dap_an = các cặp so_hieu|dieu, đúng nếu hệ thống trả về BẤT KỲ cặp nào trong danh sách.
tu_khoa = cụm từ phải xuất hiện trong nguyên văn Điều đó (để chắc đáp án đúng nội dung câu hỏi)."""
import csv, json, sys
from pathlib import Path
CHUNKS = Path(sys.argv[1] if len(sys.argv) > 1 else "data/chunks/chunks.jsonl")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "bo_cau_hoi_danh_gia.csv")
Q = [  # (lĩnh vực, loại, câu hỏi, đáp án, từ khóa)
 # ---- 10 câu thử cũ (có thêm đáp án) ----
 ("lao_dong","thang","Tuổi nghỉ hưu của lao động nữ","135/2020/NĐ-CP|4;45/2019/QH14|169","55 tuổi"),
 ("lao_dong","thang","Thời gian thử việc tối đa là bao lâu?","45/2019/QH14|25","180 ngày"),
 ("giao_thong","thang","Mức phạt khi không đội mũ bảo hiểm","168/2024/NĐ-CP|7","Không đội"),
 ("giao_thong","thang","Phạt vượt đèn đỏ xe máy bao nhiêu?","168/2024/NĐ-CP|7","đèn tín hiệu giao thông"),
 ("dan_su","thang","Lãi suất vay tối đa theo Bộ luật Dân sự","91/2015/QH13|468","20%/năm"),
 ("dan_su","thang","Điều kiện có hiệu lực của giao dịch dân sự","91/2015/QH13|117","có hiệu lực khi"),
 ("giao_duc","thang","Mức học phí và đối tượng được miễn học phí","217/2025/QH15|2;238/2025/NĐ-CP|8","học phí"),
 ("giao_duc","thang","Quy định về dạy thêm, học thêm","29/2024/TT-BGDĐT|4;29/2024/TT-BGDĐT|5","dạy thêm"),
 ("lao_dong","doi_thuong","Người lao động đơn phương chấm dứt hợp đồng phải báo trước bao nhiêu ngày?","45/2019/QH14|35","45 ngày"),
 ("giao_thong","mo","Điều kiện để được cấp giấy phép lái xe","36/2024/QH15|59;108/2026/TT-BCA|15","tuổi"),
 # ---- lao động ----
 ("lao_dong","thang","Làm thêm giờ vào ngày thường được trả lương ít nhất bao nhiêu phần trăm?","45/2019/QH14|98;145/2020/NĐ-CP|55","150%"),
 ("lao_dong","thang","Một tháng người lao động được làm thêm tối đa bao nhiêu giờ?","45/2019/QH14|107","40 giờ"),
 ("lao_dong","thang","Người lao động được nghỉ phép năm bao nhiêu ngày?","45/2019/QH14|113","12 ngày"),
 ("lao_dong","thang","Tết Âm lịch người lao động được nghỉ mấy ngày?","45/2019/QH14|112","Tết Âm lịch"),
 ("lao_dong","thang","Lương thử việc tối thiểu bằng bao nhiêu phần trăm lương chính thức?","45/2019/QH14|26","85%"),
 ("lao_dong","thang","Các hình thức xử lý kỷ luật lao động gồm những gì?","45/2019/QH14|124","Sa thải"),
 ("lao_dong","thang","Mức lương tối thiểu tháng vùng I là bao nhiêu?","293/2025/NĐ-CP|3","Vùng I"),
 ("lao_dong","doi_thuong","Điều kiện để được hưởng trợ cấp thất nghiệp","74/2025/QH15|38","12 tháng"),
 ("lao_dong","doi_thuong","Làm bao lâu thì lao động nữ sinh con được hưởng chế độ thai sản?","41/2024/QH15|50","06 tháng"),
 ("lao_dong","phat","Công ty chậm đóng bảo hiểm xã hội bắt buộc bị phạt bao nhiêu?","283/2026/NĐ-CP|43","chậm đóng"),
 ("lao_dong","thang","Có những loại hợp đồng lao động nào?","45/2019/QH14|20","không xác định thời hạn"),
 ("lao_dong","doi_thuong","Tôi nghỉ việc đột ngột không báo trước thì phải chịu hậu quả gì?","45/2019/QH14|40","nửa tháng"),
 ("lao_dong","thang","Thời giờ làm việc bình thường tối đa một tuần là bao nhiêu giờ?","45/2019/QH14|105","48 giờ"),
 # ---- giao thông ----
 ("giao_thong","phat","Uống rượu bia rồi lái xe máy bị phạt bao nhiêu?","168/2024/NĐ-CP|7","nồng độ cồn"),
 ("giao_thong","phat","Lái ô tô khi có nồng độ cồn bị xử phạt như thế nào?","168/2024/NĐ-CP|6","nồng độ cồn"),
 ("giao_thong","phat","Đi xe máy không có giấy phép lái xe bị phạt bao nhiêu?","168/2024/NĐ-CP|18","Không có giấy phép lái xe"),
 ("giao_thong","thang","Bao nhiêu tuổi được lái xe gắn máy và được cấp giấy phép lái xe hạng B?","36/2024/QH15|59","16 tuổi"),
 ("giao_thong","thang","Người lái xe ô tô kinh doanh vận tải được lái liên tục tối đa mấy giờ?","36/2024/QH15|64","04 giờ"),
 ("giao_thong","thang","Giấy phép lái xe bị trừ điểm như thế nào?","36/2024/QH15|58","trừ điểm"),
 ("giao_thong","thang","Tốc độ khai thác tối đa của xe cơ giới trên đường là bao nhiêu km/h?","74/2026/VBHN-TT-BXD|6","km/h"),
 ("giao_thong","doi_thuong","Trẻ em dưới 12 tuổi đi xe máy có quy định gì?","36/2024/QH15|33","dưới 12 tuổi"),
 ("giao_thong","thang","Thu phí đường bộ điện tử không dừng được thực hiện thế nào?","119/2024/NĐ-CP|15","không dừng"),
 ("giao_thong","thang","Quy định về dừng xe, đỗ xe trên đường bộ","36/2024/QH15|18","Dừng xe"),
 ("giao_thong","thang","Giấy phép lái xe cấp đổi theo tuổi tối đa được phép điều khiển là bao nhiêu?","108/2026/TT-BCA|18","57 tuổi"),
 ("giao_thong","thang","Cơ sở đào tạo lái xe ô tô cần đáp ứng điều kiện gì về cơ sở vật chất, kỹ thuật?","94/2026/NĐ-CP|9","cơ sở vật chất"),
 # ---- dân sự ----
 ("dan_su","thang","Thời hiệu khởi kiện tranh chấp hợp đồng là bao lâu?","91/2015/QH13|429","03 năm"),
 ("dan_su","thang","Đặt cọc là gì và bên đặt cọc từ chối giao kết hợp đồng thì sao?","91/2015/QH13|328","Đặt cọc"),
 ("dan_su","doi_thuong","Không có di chúc thì ai được hưởng thừa kế?","91/2015/QH13|651","Hàng thừa kế thứ nhất"),
 ("dan_su","doi_thuong","Người chưa đủ 18 tuổi có tự mình ký hợp đồng được không?","91/2015/QH13|21","chưa đủ mười tám tuổi"),
 ("dan_su","thang","Nguyên tắc bồi thường thiệt hại ngoài hợp đồng","91/2015/QH13|585","bồi thường"),
 ("dan_su","thang","Nam nữ bao nhiêu tuổi thì được kết hôn?","52/2014/QH13|8","20 tuổi"),
 ("dan_su","doi_thuong","Chồng có được ly hôn khi vợ đang mang thai không?","52/2014/QH13|51","có thai"),
 ("dan_su","doi_thuong","Khi ly hôn thì chia tài sản chung của vợ chồng như thế nào?","52/2014/QH13|59","tài sản"),
 ("dan_su","thang","Tài sản nào được coi là tài sản chung của vợ chồng?","52/2014/QH13|33","Tài sản chung"),
 ("dan_su","thang","Đăng ký khai sinh cho trẻ trong thời hạn bao lâu?","03/2026/QH16|15","60 ngày"),
 ("dan_su","thang","Quyền tác giả được bảo hộ trong bao lâu?","50/2005/QH11|27","năm"),
 ("dan_su","thang","Thời hạn kháng cáo bản án sơ thẩm là bao nhiêu ngày?","12/VBHN-VPQH|273","15 ngày"),
 ("dan_su","thang","Người tiêu dùng có những quyền gì?","19/2023/QH15|4","quyền"),
 ("dan_su","thang","Văn bản công chứng có hiệu lực từ thời điểm nào?","46/2024/QH15|6","có hiệu lực kể từ"),
 ("dan_su","thang","Thời hiệu để chia di sản thừa kế là bao lâu?","91/2015/QH13|623","30 năm"),
 # ---- giáo dục ----
 ("giao_duc","thang","Trẻ em là người dưới bao nhiêu tuổi?","102/2016/QH13|1","16 tuổi"),
 ("giao_duc","thang","Học sinh vào học lớp một phải đủ mấy tuổi?","15/2026/TT-BGDĐT|31","06 tuổi"),
 ("giao_duc","thang","Điều kiện để được công nhận tốt nghiệp THPT","24/2024/TT-BGDĐT|45","tốt nghiệp"),
 ("giao_duc","thang","Những trường hợp nào được miễn thi tốt nghiệp THPT?","24/2024/TT-BGDĐT|39","Miễn thi"),
 ("giao_duc","thang","Thí sinh dự thi tốt nghiệp THPT cần đáp ứng điều kiện gì?","24/2024/TT-BGDĐT|19","dự thi"),
 ("giao_duc","thang","Thí sinh vi phạm quy chế thi bị xử lý như thế nào?","24/2024/TT-BGDĐT|57","vi phạm"),
 ("giao_duc","thang","Tuyển sinh vào lớp 10 theo những phương thức nào?","30/2024/TT-BGDĐT|9","tuyển sinh"),
 ("giao_duc","doi_thuong","Giáo viên dạy thêm trong trường có được thu tiền học sinh không?","29/2024/TT-BGDĐT|5","không được thu tiền"),
 ("giao_duc","thang","Sinh viên bị cảnh báo học tập khi nào?","56/2026/TT-BGDĐT|14","cảnh báo"),
 ("giao_duc","thang","Bạo lực học đường là gì?","80/2017/NĐ-CP|2","Bạo lực học đường"),
 ("giao_duc","thang","Ai quy định mức thu học phí của trường công lập mầm non, phổ thông?","238/2025/NĐ-CP|8","Hội đồng nhân dân"),
 ("giao_duc","sua_doi","Sau khi sửa đổi năm 2026, thí sinh thi tốt nghiệp THPT xuất trình giấy tờ gì?","13/2026/TT-BGDĐT|5;24/2024/TT-BGDĐT|21","Căn cước"),
 # ---- câu NGOÀI phạm vi dữ liệu (đáp án rỗng: hệ thống nên từ chối / điểm thấp) ----
 ("-","ngoai_pham_vi","Thủ tục thành lập công ty trách nhiệm hữu hạn cần những giấy tờ gì?","",""),
 ("-","ngoai_pham_vi","Tội trộm cắp tài sản bị phạt tù tối đa bao nhiêu năm?","",""),
 ("-","ngoai_pham_vi","Thuế thu nhập cá nhân của người làm công ăn lương tính như thế nào?","",""),
]
rows=[json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines() if l.strip()]
text={}
for r in rows: text.setdefault((r["so_hieu"],str(r["dieu"])),[]).append(r["noi_dung"]+" "+r["ten_dieu"])
bad=0
with OUT.open("w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f); w.writerow(["id","linh_vuc","loai","cau_hoi","dap_an","tu_khoa","da_kiem_tra"])
    for i,(lv,loai,q,ans,kw) in enumerate(Q,1):
        ok="ngoai_pham_vi"
        if ans:
            miss=[]
            for p in ans.split(";"):
                so,d=p.split("|"); t=" ".join(text.get((so,d),[]))
                if not t: miss.append(f"{p}: KHÔNG CÓ ĐIỀU")
                elif kw.lower() not in t.lower(): miss.append(f"{p}: không thấy '{kw}'")
            ok="OK" if not miss else "; ".join(miss)
            if miss: bad+=1; print(f"Q{i} {q[:50]} -> {ok}")
        w.writerow([f"Q{i:02d}",lv,loai,q,ans,kw,ok])
print(f"{len(Q)} câu, {bad} câu cần xem lại -> {OUT}")
