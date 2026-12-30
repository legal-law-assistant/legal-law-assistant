#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Đánh giá Top-5 Recall trên 50 câu hỏi đa cách diễn đạt (5 lĩnh vực x 10 câu).
Hỗ trợ so sánh trực tiếp trước (baseline) và sau khi nâng cấp Hybrid Retrieval + Query Rewriting.
Chỉ đọc (read-only), không sửa hay xóa dữ liệu trên database.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dotenv import load_dotenv

load_dotenv(REPO_ROOT / ".env", override=False)
load_dotenv(REPO_ROOT / "backend" / ".env", override=False)

# Mỗi mục: (id, domain_group, style, question, expected_targets)
# expected_targets: danh sách tuple (so_hieu_substr, dieu_or_none).
# Khớp khi ít nhất 1 đoạn trong top-5 khớp đúng so_hieu (và đúng số Điều nếu dieu_or_none != None).
EVAL_50_QUESTIONS: list[tuple[int, str, str, str, list[tuple[str, str | None]]]] = [
    # --- A. Lao động & BHXH (10 câu) ---
    (1, "lao_dong", "đời thường", "Công ty đuổi việc ngang nhân viên hợp đồng vô thời hạn thì phải báo trước mấy ngày và đền bù gì?", [("45/2019/QH14", "36"), ("45/2019/QH14", "41"), ("45/2019/QH14", "46")]),
    (2, "lao_dong", "tình huống", "Tôi ký hợp đồng 1 năm, muốn nghỉ việc luôn không báo trước vì sếp nợ lương 2 tháng có hợp pháp không?", [("45/2019/QH14", "35")]),
    (3, "lao_dong", "đời thường", "Làm tăng ca ngày lễ Tết được tính mấy trăm phần trăm lương?", [("45/2019/QH14", "98")]),
    (4, "lao_dong", "tình huống", "Thử việc tối đa bao nhiêu ngày với vị trí trưởng phòng và lương thử việc ít nhất bao nhiêu?", [("45/2019/QH14", "25"), ("45/2019/QH14", "26")]),
    (5, "lao_dong", "hỏi ngắn", "Năm 2026 nam và nữ bao nhiêu tuổi thì được nghỉ hưu trong điều kiện bình thường?", [("135/2020/NĐ-CP", "4"), ("45/2019/QH14", "169")]),
    (6, "lao_dong", "đa ý", "Khi chấm dứt hợp đồng lao động đúng luật, công ty phải chốt sổ và trả hết tiền lương cho nhân viên trong hạn mấy ngày?", [("45/2019/QH14", "48")]),
    (7, "lao_dong", "tình huống", "Nhân viên tự ý bỏ việc 5 ngày liên tục không lý do thì công ty có quyền sa thải hoặc đơn phương chấm dứt không?", [("45/2019/QH14", "36"), ("45/2019/QH14", "125")]),
    (8, "lao_dong", "BHXH", "Đóng BHXH bắt buộc bao nhiêu năm thì đủ điều kiện hưởng lương hưu theo Luật BHXH mới?", [("41/2024/QH15", "64")]),
    (9, "lao_dong", "HĐLĐ điện tử", "Hợp đồng lao động ký qua phần mềm điện tử có giá trị pháp lý như hợp đồng giấy không?", [("45/2019/QH14", "14"), ("337/2025/NĐ-CP", None)]),
    (10, "lao_dong", "xử phạt", "Doanh nghiệp không ký hợp đồng lao động hoặc chậm đóng BHXH bị xử phạt hành chính thế nào?", [("283/2026/NĐ-CP", None)]),

    # --- B. Đất đai & Nhà ở (10 câu) ---
    (11, "dat_dai", "đời thường", "Muốn bán mảnh đất có sổ đỏ thì cần đáp ứng những điều kiện gì theo luật mới?", [("31/2024/QH15", "45")]),
    (12, "dat_dai", "tình huống", "Đất đang có tranh chấp ranh giới với hàng xóm thì có làm thủ tục sang tên tặng cho con được không?", [("31/2024/QH15", "45")]),
    (13, "dat_dai", "học thuật", "Các trường hợp Nhà nước thu hồi đất để phát triển kinh tế - xã hội vì lợi ích quốc gia, công cộng?", [("31/2024/QH15", "79")]),
    (14, "dat_dai", "đời thường", "Nhà nước thu hồi đất ở thì người dân được bồi thường và bố trí tái định cư theo nguyên tắc nào?", [("31/2024/QH15", "91"), ("31/2024/QH15", "98")]),
    (15, "dat_dai", "tình huống", "Điều kiện tách thửa đất ở theo Luật Đất đai 2024 là gì?", [("31/2024/QH15", "220")]),
    (16, "dat_dai", "nhà ở", "Nhà ở muốn bán hoặc cho thuê phải đáp ứng điều kiện gì theo Luật Nhà ở 2023?", [("27/2023/QH15", "160")]),
    (17, "dat_dai", "đời thường", "Ai được quyền mua hoặc thuê mua nhà ở xã hội theo quy định mới?", [("27/2023/QH15", "76"), ("27/2023/QH15", "78")]),
    (18, "dat_dai", "tình huống", "Thời hạn sử dụng nhà chung cư được xác định như thế nào, có giới hạn 50 năm không?", [("27/2023/QH15", "58")]),
    (19, "dat_dai", "đời thường", "Hợp đồng mua bán nhà ở giữa cá nhân với nhau có bắt buộc phải đi công chứng không?", [("27/2023/QH15", "164")]),
    (20, "dat_dai", "hướng dẫn", "Trình tự, thủ tục cho thuê đất, giao đất không đấu giá được hướng dẫn chi tiết ở đâu?", [("102/2024/NĐ-CP", None)]),

    # --- C. Dân sự (10 câu) ---
    (21, "dan_su", "đời thường", "Cho bạn vay tiền lấy lãi 30%/năm có phạm luật không, mức trần lãi suất là bao nhiêu?", [("91/2015/QH13", "468"), ("01/2019/NQ-HĐTP", None)]),
    (22, "dan_su", "tình huống", "Hợp đồng mua bán viết tay bị lừa dối hoặc ép buộc ký thì có bị vô hiệu không?", [("91/2015/QH13", "127")]),
    (23, "dan_su", "đời thường", "Đặt cọc mua đất rồi bên bán đổi ý không bán nữa thì phải đền cọc bao nhiêu?", [("91/2015/QH13", "328")]),
    (24, "dan_su", "thừa kế", "Bố mất không để lại di chúc thì tài sản chia cho những ai ở hàng thừa kế thứ nhất?", [("91/2015/QH13", "651")]),
    (25, "dan_su", "thừa kế", "Di chúc viết tay không có người làm chứng và không công chứng có hợp pháp không?", [("91/2015/QH13", "630"), ("91/2015/QH13", "633")]),
    (26, "dan_su", "hôn nhân", "Bao nhiêu tuổi được đăng ký kết hôn và khi vợ đang mang thai chồng có được đơn phương ly hôn không?", [("52/2014/QH13", "8"), ("52/2014/QH13", "51")]),
    (27, "dan_su", "ly hôn", "Sau khi ly hôn, con dưới 36 tháng tuổi sẽ giao cho ai trực tiếp nuôi?", [("52/2014/QH13", "81")]),
    (28, "dan_su", "BTTH", "Gây tai nạn làm hư hỏng tài sản, tổn hại sức khỏe người khác thì nguyên tắc bồi thường thiệt hại ngoài hợp đồng ra sao?", [("91/2015/QH13", "584"), ("91/2015/QH13", "585"), ("02/2022/NQ-HĐTP", None)]),
    (29, "dan_su", "tố tụng", "Thời hạn kháng cáo bản án sơ thẩm vụ án dân sự là bao nhiêu ngày?", [("12/VBHN-VPQH", "273")]),
    (30, "dan_su", "NTD", "Mua hàng online bị giao sai chất lượng, người tiêu dùng có quyền yêu cầu đổi trả, bồi thường thế nào?", [("19/2023/QH15", "4"), ("19/2023/QH15", "37"), ("19/2023/QH15", None)]),

    # --- D. Giao thông (10 câu) ---
    (31, "giao_thong", "đời thường", "Chạy xe máy vượt đèn đỏ bị phạt bao nhiêu tiền và trừ mấy điểm bằng lái?", [("168/2024/NĐ-CP", "7")]),
    (32, "giao_thong", "đời thường", "Uống rượu bia rồi lái xe máy bị phạt tối thiểu và tối đa bao nhiêu tiền?", [("168/2024/NĐ-CP", "7")]),
    (33, "giao_thong", "ô tô", "Lái xe ô tô vượt đèn đỏ bị phạt bao nhiêu tiền và trừ mấy điểm GPLX?", [("168/2024/NĐ-CP", "6")]),
    (34, "giao_thong", "điểm GPLX", "Giấy phép lái xe có bao nhiêu điểm mỗi năm, bị trừ hết điểm thì làm sao phục hồi?", [("36/2024/QH15", "58"), ("168/2024/NĐ-CP", None)]),
    (35, "giao_thong", "độ tuổi", "Bao nhiêu tuổi được lái xe gắn máy dưới 50cc và xe mô tô trên 50cc?", [("36/2024/QH15", "59")]),
    (36, "giao_thong", "an toàn", "Trẻ em dưới mấy tuổi và cao dưới bao nhiêu không được ngồi ghế trước xe ô tô?", [("36/2024/QH15", "10")]),
    (37, "giao_thong", "tốc độ", "Xe ô tô con chạy trong khu vực đông dân cư đường đôi có dải phân cách giữa được chạy tối đa bao nhiêu km/h?", [("74/2026/VBHN-TT-BXD", "6")]),
    (38, "giao_thong", "cao tốc", "Những phương tiện nào không được phép đi vào đường cao tốc và khi xe hỏng trên cao tốc phải làm gì?", [("36/2024/QH15", "25")]),
    (39, "giao_thong", "GPLX QT", "Thủ tục cấp và sử dụng giấy phép lái xe quốc tế được quy định như thế nào?", [("108/2026/TT-BCA", None)]),
    (40, "giao_thong", "thu phí", "Xe cứu thương, xe chữa cháy có được miễn phí sử dụng đường bộ cao tốc không?", [("130/2024/NĐ-CP", None)]),

    # --- E. Giáo dục (10 câu) ---
    (41, "giao_duc", "đời thường", "Giáo viên trường công lập có được dạy thêm có thu tiền cho học sinh chính khóa của mình không?", [("29/2024/TT-BGDĐT", "4"), ("29/2024/TT-BGDĐT", "5"), ("19/2026/TT-BGDĐT", None)]),
    (42, "giao_duc", "học phí", "Trẻ em mầm non và học sinh phổ thông công lập có được miễn học phí không?", [("217/2025/QH15", None), ("238/2025/NĐ-CP", None)]),
    (43, "giao_duc", "thi THPT", "Thí sinh thi tốt nghiệp THPT bị đình chỉ thi trong những trường hợp nào và xử lý điểm ra sao?", [("24/2024/TT-BGDĐT", None), ("13/2026/TT-BGDĐT", None)]),
    (44, "giao_duc", "tuyển sinh", "Quy định xét tuyển đại học, đăng ký nguyện vọng và điểm ưu tiên khu vực được tính như thế nào?", [("06/2026/TT-BGDĐT", None)]),
    (45, "giao_duc", "đại học", "Sinh viên đại học bị cảnh báo học tập hoặc buộc thôi học trong trường hợp nào?", [("56/2026/TT-BGDĐT", None)]),
    (46, "giao_duc", "nhà giáo", "Chế độ tiền lương, phụ cấp ưu đãi nghề và chính sách đãi ngộ nhà giáo theo Luật Nhà giáo mới?", [("73/2025/QH15", None), ("248/2025/QH15", None)]),
    (47, "giao_duc", "bạo lực", "Nhà trường có trách nhiệm gì trong việc phòng, chống bạo lực học đường?", [("80/2017/NĐ-CP", None)]),
    (48, "giao_duc", "trẻ em", "Hành vi xâm hại, bạo lực trẻ em bị nghiêm cấm như thế nào theo Luật Trẻ em?", [("102/2016/QH13", "6")]),
    (49, "giao_duc", "xử phạt", "Hành vi xúc phạm danh dự, nhân phẩm nhà giáo hoặc người học bị xử phạt hành chính bao nhiêu tiền?", [("04/2021/NĐ-CP", None)]),
    (50, "giao_duc", "tuyển sinh", "Phương thức tuyển sinh vào lớp 6 và lớp 10 THPT được quy định ra sao?", [("30/2024/TT-BGDĐT", None)]),
]


def _extract_art_num(art: Any) -> str:
    m = re.search(r"(\d+[a-z]?)", str(art or "").lower())
    return m.group(1) if m else ""


def _hit_matches_target(hit: dict[str, Any], target_so_hieu: str, target_dieu: str | None) -> bool:
    hit_so = str(hit.get("document_number") or hit.get("so_hieu") or hit.get("doc_code") or "").lower()
    if target_so_hieu.lower() not in hit_so:
        return False
    if target_dieu is None:
        return True
    hit_art = _extract_art_num(hit.get("article") or hit.get("dieu"))
    return hit_art == target_dieu.lower()


def run_benchmark(mode: str = "unified", top_k: int = 5, use_rewrite: bool = False) -> dict[str, Any]:
    from backend.services.team_bridge import retrieve_unified_real_evidence

    if mode == "hybrid":
        from backend.services.hybrid_retriever import retrieve_hybrid_supabase

        def _fetch(q: str) -> list[dict[str, Any]]:
            return retrieve_hybrid_supabase(q, top_k=top_k, enable_query_rewrite=use_rewrite)
    else:
        def _fetch(q: str) -> list[dict[str, Any]]:
            return retrieve_unified_real_evidence(q, top_k=top_k)

    by_domain: dict[str, dict[str, int]] = defaultdict(lambda: {"hit": 0, "total": 0})
    misses: list[dict[str, Any]] = []
    total_hits = 0
    t0 = time.monotonic()

    for idx_q, (qid, dom, style, q, targets) in enumerate(EVAL_50_QUESTIONS, start=1):
        hits = _fetch(q)[:top_k]
        matched = any(
            _hit_matches_target(h, t_so, t_dieu)
            for h in hits
            for t_so, t_dieu in targets
        )
        by_domain[dom]["total"] += 1
        if matched:
            total_hits += 1
            by_domain[dom]["hit"] += 1
        else:
            misses.append(
                {
                    "id": qid,
                    "domain": dom,
                    "question": q,
                    "expected": targets,
                    "got": [
                        (h.get("document_number") or h.get("so_hieu"), h.get("article") or h.get("dieu"))
                        for h in hits
                    ],
                }
            )
        if idx_q % 10 == 0:
            print(f"  progress: {idx_q}/50 | hits={total_hits}/{idx_q} ({round(total_hits/idx_q*100,1)}%) | {round(time.monotonic()-t0,1)}s", flush=True)

    elapsed = round(time.monotonic() - t0, 2)
    recall = round(total_hits / len(EVAL_50_QUESTIONS) * 100, 2)
    return {
        "mode": mode,
        "use_rewrite": use_rewrite,
        "top_k": top_k,
        "total": len(EVAL_50_QUESTIONS),
        "hits": total_hits,
        "top5_recall_pct": recall,
        "elapsed_sec": elapsed,
        "by_domain": {k: dict(v) for k, v in by_domain.items()},
        "misses": misses,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="50-question Top-5 Recall benchmark")
    parser.add_argument("--mode", choices=["unified", "hybrid"], default="unified")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--rewrite", action="store_true")
    parser.add_argument("--out", type=str, default="")
    args = parser.parse_args()

    res = run_benchmark(mode=args.mode, top_k=args.top_k, use_rewrite=args.rewrite)
    print(f"=== BENCHMARK ({args.mode}, rewrite={args.rewrite}) ===")
    print(f"Top-{args.top_k} Recall: {res['hits']}/{res['total']} ({res['top5_recall_pct']}%) in {res['elapsed_sec']}s")
    for dom, stats in sorted(res["by_domain"].items()):
        pct = round(stats["hit"] / max(stats["total"], 1) * 100, 1)
        print(f"  {dom:12s}: {stats['hit']:2d}/{stats['total']:2d} ({pct}%)")
    if res["misses"]:
        print(f"\nMisses ({len(res['misses'])}):")
        for m in res["misses"]:
            print(f"  Q{m['id']:02d} [{m['domain']}] expected={m['expected']} | got={m['got'][:3]} | {m['question'][:70]}")
    if args.out:
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
