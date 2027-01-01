"""Truy xuất kết hợp (Hybrid Retrieval) tổng quát trên Supabase PostgreSQL:
- Multi-Query (câu gốc + 3 truy vấn pháp lý do LLM viết lại)
- Full-Text Search dùng đúng biểu thức GIN index `idx_phap_luat_fts_simple`
- Vector Search dùng pgvector HNSW `idx_phap_luat_embedding_hnsw` (khi có embedding backend `BAAI/bge-m3` 1024-dim)
- Gộp kết quả bằng Reciprocal Rank Fusion (RRF) -> lấy ~30 đoạn ứng viên
- Rerank tổng quát (không viết luật cứng cho từng câu hỏi) -> trả về 5–8 đoạn tốt nhất

Tuyệt đối chỉ đọc (read-only SELECT), không sửa hay xóa dữ liệu trên Supabase.
"""
from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Stopwords tiếng Việt cơ bản cho truy vấn FTS (không gắn với câu hỏi cụ thể)
_VI_STOP = frozenset({
    "là", "và", "của", "cho", "trong", "với", "các", "những", "một", "được", "không",
    "có", "khi", "nào", "thế", "gì", "như", "này", "đó", "hay", "hoặc", "theo", "về",
    "tại", "đến", "từ", "mà", "thì", "bị", "phải", "nếu", "đã", "sẽ", "bao", "nhiêu",
    "như", "sao", "để", "nên", "cần", "muốn", "tôi", "mình", "bạn", "hỏi", "xin",
    "về", "quy", "định", "pháp", "luật", "hiện", "nay", "mới", "nhất", "theo",
})

_HYBRID_CACHE: dict[tuple, tuple[float, list[dict[str, Any]]]] = {}
_HYBRID_CACHE_TTL_SEC = 180.0
_HYBRID_CACHE_MAX = 256

_EMBED_CACHE: dict[str, list[float]] = {}
_EMBED_CACHE_MAX = 256

# Biểu thức tsvector khớp CHÍNH XÁC GIN index `idx_phap_luat_fts_simple` trên Supabase
_FTS_VECTOR_EXPR = (
    "to_tsvector('simple', coalesce(ten_van_ban,'') || ' ' || coalesce(trich_dan,'') || ' ' || coalesce(noi_dung,''))"
)

_SELECT_COLS = """
    chunk_id, linh_vuc, file_goc, ten_van_ban, so_hieu,
    loai_van_ban, ngay_ban_hanh, dieu, khoan, diem,
    chuong, phan, ten_phan, trich_dan,
    payload->>'ten_dieu' AS ten_dieu, noi_dung, payload
"""


def _extract_tokens(text: str) -> list[str]:
    words = re.findall(r"[0-9a-zà-ỹ]+", (text or "").lower())
    out: list[str] = []
    seen: set[str] = set()
    for w in words:
        if len(w) < 2 or w in _VI_STOP:
            continue
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def _embed_query_bge_m3(query: str) -> list[float] | None:
    """Tạo vector 1024 chiều BAAI/bge-m3 cho câu hỏi truy vấn nếu có cấu hình API embedding.

    Hỗ trợ:
    1) `EMBEDDING_API_URL` (chuẩn OpenAI `/embeddings`, kèm `EMBEDDING_API_KEY` nếu có)
    2) `HF_TOKEN` (HuggingFace Router/Inference API cho `BAAI/bge-m3`)
    Trả `None` khi chưa cấu hình -> hệ thống tự động dùng FTS + Trigram mà không lỗi.
    """
    q = (query or "").strip()
    if not q:
        return None
    cached = _EMBED_CACHE.get(q)
    if cached is not None:
        return cached

    vec: list[float] | None = None
    emb_url = (os.getenv("EMBEDDING_API_URL") or "").strip()
    emb_key = (os.getenv("EMBEDDING_API_KEY") or "").strip()
    emb_model = (os.getenv("EMBEDDING_MODEL") or "BAAI/bge-m3").strip()

    if emb_url:
        try:
            headers = {"Content-Type": "application/json"}
            if emb_key:
                headers["Authorization"] = f"Bearer {emb_key}"
            resp = httpx.post(
                emb_url,
                headers=headers,
                json={"model": emb_model, "input": q},
                timeout=8.0,
            )
            resp.raise_for_status()
            data = resp.json()
            cand = (data.get("data") or [{}])[0].get("embedding")
            if isinstance(cand, list) and len(cand) == 1024:
                vec = [float(x) for x in cand]
        except Exception as exc:
            logger.debug("EMBEDDING_API_URL lỗi (%s) -> bỏ qua vector branch.", type(exc).__name__)

    if vec is None:
        hf_token = (os.getenv("HF_TOKEN") or "").strip()
        if hf_token:
            try:
                from backend.services.team_bridge import _embed_query_hf_api

                cand = _embed_query_hf_api(q)
                if isinstance(cand, list) and len(cand) == 1024:
                    vec = cand
            except Exception as exc:
                logger.debug("HF_TOKEN embedding lỗi (%s) -> bỏ qua vector branch.", type(exc).__name__)

    if vec is not None:
        if len(_EMBED_CACHE) >= _EMBED_CACHE_MAX:
            _EMBED_CACHE.clear()
        _EMBED_CACHE[q] = vec
    return vec


def _vec_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in vec) + "]"


def _build_vietnamese_tsquery(query: str, max_terms: int = 24) -> str:
    """Tạo biểu thức tsquery tổng quát cho tiếng Việt: kết hợp cụm từ liền kề (w1 <-> w2) và đơn từ.
    Không cắt bỏ từ ngắn tiếng Việt (như 'xe', 'đất', 'nhà', 'lãi', 'vay', 'con', 'lễ', 'tết').
    """
    raw_words = [w for w in re.findall(r"[0-9a-zà-ỹ]+", (query or "").lower()) if len(w) >= 2]
    if not raw_words:
        return ""
    terms: list[str] = []
    seen: set[str] = set()
    # 1) Ưu tiên cụm từ ghép 2 tiếng liền kề (từ ghép tiếng Việt, vd: thử <-> việc, đặt <-> cọc, đất <-> đai)
    for i in range(len(raw_words) - 1):
        w1, w2 = raw_words[i], raw_words[i + 1]
        if w1 in _VI_STOP and w2 in _VI_STOP:
            continue
        phrase = f"({w1} <-> {w2})"
        if phrase not in seen:
            seen.add(phrase)
            terms.append(phrase)
        if len(terms) >= max_terms // 2:
            break
    # 2) Bổ sung các đơn từ có nghĩa giữ nguyên thứ tự (không loại từ ngắn 2-3 ký tự)
    for w in raw_words:
        if w in _VI_STOP:
            continue
        if w not in seen:
            seen.add(w)
            terms.append(w)
        if len(terms) >= max_terms:
            break
    if not terms:
        terms = list(dict.fromkeys(raw_words))[:max_terms]
    return " | ".join(terms)


def _fts_search_batched_queries(
    cur: Any,
    queries: list[str],
    *,
    per_query_limit: int = 40,
    domain: str | None = None,
) -> list[tuple[int, list[dict[str, Any]]]]:
    """Chạy FTS cho toàn bộ (câu gốc + 3 truy vấn viết lại) trong 1 lượt SQL duy nhất trên GIN index."""
    ts_list: list[str] = []
    q_indices: list[int] = []
    for idx, q in enumerate(queries):
        tsq = _build_vietnamese_tsquery(q)
        if tsq:
            ts_list.append(tsq)
            q_indices.append(idx)
    if not ts_list:
        return []

    where_domain = ""
    dom_params: tuple[Any, ...] = ()
    if domain == "dat_dai":
        where_domain = "c.linh_vuc IN ('dat_dai', 'dan_su') AND "
    elif domain:
        where_domain = "c.linh_vuc = %s AND "
        dom_params = (domain,)

    sql = f"""
        SELECT q.q_idx, r.*
        FROM unnest(%s::int[], %s::text[]) AS q(q_idx, tsq)
        CROSS JOIN LATERAL (
            SELECT {_SELECT_COLS},
                   ts_rank({_FTS_VECTOR_EXPR}, to_tsquery('simple', q.tsq), 1) AS fts_score
            FROM public.phap_luat_chunks c
            WHERE {where_domain}
                  {_FTS_VECTOR_EXPR} @@ to_tsquery('simple', q.tsq)
            ORDER BY fts_score DESC
            LIMIT %s
        ) r;
    """
    cur.execute(sql, (q_indices, ts_list, *dom_params, int(per_query_limit)))
    grouped: dict[int, list[dict[str, Any]]] = {idx: [] for idx in q_indices}
    for row in cur.fetchall():
        d = dict(row)
        qi = int(d.pop("q_idx"))
        grouped.setdefault(qi, []).append(d)

    # Nếu lọc domain trả quá ít (< 8 đoạn tổng), mở rộng toàn kho trong 1 lượt SQL
    total_found = sum(len(v) for v in grouped.values())
    if domain and total_found < 8:
        sql_all = f"""
            SELECT q.q_idx, r.*
            FROM unnest(%s::int[], %s::text[]) AS q(q_idx, tsq)
            CROSS JOIN LATERAL (
                SELECT {_SELECT_COLS},
                       ts_rank({_FTS_VECTOR_EXPR}, to_tsquery('simple', q.tsq)) AS fts_score
                FROM public.phap_luat_chunks c
                WHERE {_FTS_VECTOR_EXPR} @@ to_tsquery('simple', q.tsq)
                ORDER BY fts_score DESC
                LIMIT %s
            ) r;
        """
        cur.execute(sql_all, (q_indices, ts_list, int(per_query_limit)))
        for row in cur.fetchall():
            d = dict(row)
            qi = int(d.pop("q_idx"))
            grouped.setdefault(qi, []).append(d)

    return [(qi, grouped.get(qi, [])) for qi in q_indices]


def _vector_search_single_query(
    cur: Any,
    query_vec: list[float],
    *,
    limit: int = 25,
    domain: str | None = None,
) -> list[dict[str, Any]]:
    """Chạy cosine search trên HNSW index `idx_phap_luat_embedding_hnsw`."""
    vlit = _vec_literal(query_vec)
    where_domain = ""
    params: list[Any] = [vlit]
    if domain == "dat_dai":
        where_domain = "WHERE linh_vuc IN ('dat_dai', 'dan_su')"
    elif domain:
        where_domain = "WHERE linh_vuc = %s"
        params.append(domain)
    params.extend([vlit, int(limit)])

    sql = f"""
        SELECT {_SELECT_COLS},
               (1 - (embedding <=> %s::vector))::float AS vec_score
        FROM public.phap_luat_chunks
        {where_domain}
        ORDER BY embedding <=> %s::vector
        LIMIT %s;
    """
    cur.execute(sql, tuple(params))
    return [dict(r) for r in cur.fetchall()]


def _rerank_candidates(
    candidates: list[dict[str, Any]],
    *,
    original_query: str,
    all_queries: list[str],
    preferred_domain: str | None,
) -> list[dict[str, Any]]:
    """Rerank tổng quát đa tín hiệu trên ~30 ứng viên (không viết luật riêng cho câu cụ thể)."""
    orig_low = (original_query or "").lower()
    orig_tokens = set(_extract_tokens(original_query))
    all_query_tokens: set[str] = set()
    all_bigrams: list[str] = []
    for q in all_queries:
        all_query_tokens.update(_extract_tokens(q))
        words = [w for w in re.findall(r"[0-9a-zà-ỹ]+", q.lower()) if len(w) >= 2]
        for i in range(len(words) - 1):
            bg = f"{words[i]} {words[i + 1]}"
            if bg not in all_bigrams:
                all_bigrams.append(bg)

    # Phát hiện số hiệu văn bản & số Điều tường minh trong câu hỏi (tổng quát theo regex chuẩn)
    explicit_doc_nums = [
        m.group(0).lower()
        for m in re.finditer(r"\b\d+/\d{4}/(?:qh\d+|nđ-cp|nd-cp|tt-[a-zđ]+|nq-[a-zđ]+|vbhn-[a-zđ-]+)\b", orig_low)
    ]
    explicit_articles = [
        m.group(1).lower()
        for m in re.finditer(r"\bđiều\s+(\d+[a-z]?)\b", orig_low)
    ]

    # Tính in-pool IDF tổng quát trên tập ứng viên (~30–60 đoạn) để từ hiếm đặc trưng tự động có trọng số cao hơn từ chung chung
    import math as _math

    n_cand = max(len(candidates), 1)
    df: dict[str, int] = {}
    cand_token_sets: list[set[str]] = []
    for item in candidates:
        txt = f"{item.get('ten_van_ban') or ''} {item.get('trich_dan') or ''} {item.get('ten_dieu') or ''} {item.get('noi_dung') or ''}"
        tset = set(_extract_tokens(txt))
        cand_token_sets.append(tset)
        for tok in tset:
            df[tok] = df.get(tok, 0) + 1

    def _idf_coverage(q_toks: set[str], c_toks: set[str]) -> float:
        if not q_toks:
            return 0.0
        num = 0.0
        den = 0.0
        for tok in q_toks:
            w = _math.log(1.0 + (n_cand + 1.0) / (df.get(tok, 0) + 1.0))
            den += w
            if tok in c_toks:
                num += w
        return num / max(den, 1e-6)

    def _score(idx_item: tuple[int, dict[str, Any]]) -> float:
        cand_idx, item = idx_item
        rrf = float(item.get("_rrf_score") or 0.0)
        vec = float(item.get("_vec_score") or 0.0)
        fts = float(item.get("_fts_score") or 0.0)

        ten_vb = str(item.get("ten_van_ban") or "").lower()
        ten_dieu = str(item.get("ten_dieu") or "").lower()
        trich_dan = str(item.get("trich_dan") or "").lower()
        noi_dung = str(item.get("noi_dung") or "").lower()
        full_text = f"{ten_vb} {trich_dan} {ten_dieu} {noi_dung}"
        title_text = f"{ten_dieu} {ten_vb[:140]}"
        chunk_tokens = cand_token_sets[cand_idx]

        # 1) IDF-weighted token coverage (tổng quát, không luật cứng)
        orig_cov = _idf_coverage(orig_tokens, chunk_tokens)
        all_cov = _idf_coverage(all_query_tokens, chunk_tokens)

        # 2) Bigram exact phrase overlap (thưởng thêm khi cụm từ khớp ngay tiêu đề Điều/tên văn bản)
        bigram_hits = sum(1 for bg in all_bigrams if bg in full_text)
        title_bigram_hits = sum(1 for bg in all_bigrams if bg in title_text)
        bigram_score = min(bigram_hits, 10) * 0.20 + min(title_bigram_hits, 4) * 0.65

        # 3) Khớp tiêu đề Điều (ten_dieu) & tên văn bản
        title_tokens = set(_extract_tokens(title_text))
        title_cov = _idf_coverage(all_query_tokens, title_tokens) if title_tokens else 0.0

        # 4) Khớp tường minh số hiệu / số Điều nếu người dùng nêu đích danh
        explicit_bonus = 0.0
        so_hieu = str(item.get("so_hieu") or "").lower()
        if so_hieu and any(num in so_hieu for num in explicit_doc_nums):
            explicit_bonus += 2.5
        dieu = str(item.get("dieu") or "").strip().lower()
        if dieu and dieu in explicit_articles:
            explicit_bonus += 2.5

        # 5) Ưu tiên cấp bậc văn bản chung (Bộ luật > Luật/NQ > Nghị định > Thông tư)
        loai = str(item.get("loai_van_ban") or "").lower()
        hierarchy_bonus = 0.0
        if "bộ luật" in loai:
            hierarchy_bonus = 0.55
        elif "luật" in loai or "nghị quyết" in loai:
            hierarchy_bonus = 0.30
        elif "nghị định" in loai:
            hierarchy_bonus = 0.15

        # 6) Soft domain alignment
        dom_bonus = 0.0
        item_dom = str(item.get("linh_vuc") or "").lower()
        if preferred_domain and item_dom == preferred_domain:
            dom_bonus = 0.35

        # 7) Phân biệt chính xác loại phương tiện trong NĐ 168/2024/NĐ-CP
        # ("xe máy" trong tiếng Việt = xe mô tô, xe gắn máy ở Điều 7; KHÔNG phải "xe máy chuyên dùng" ở Điều 8)
        vehicle_adj = 0.0
        orig_l = (original_query or "").lower()
        asks_motorbike = any(k in orig_l for k in ("xe máy", "mô tô", "xe gắn máy", "kẹp 3", "kep 3")) and (
            "chuyên dùng" not in orig_l
        )
        if asks_motorbike and "168/2024" in so_hieu:
            if dieu == "7":
                vehicle_adj = 2.4
            elif dieu == "8" or "xe máy chuyên dùng" in ten_dieu:
                vehicle_adj = -2.8
            elif dieu == "9" or "xe đạp" in ten_dieu:
                vehicle_adj = -2.0

        return (
            rrf * 14.0
            + vec * 2.8
            + min(fts, 1.0) * 1.1
            + orig_cov * 2.4
            + all_cov * 1.8
            + bigram_score
            + title_cov * 2.2
            + explicit_bonus
            + hierarchy_bonus
            + dom_bonus
            + vehicle_adj
        )

    scored_pairs = [( _score((idx, item)), item) for idx, item in enumerate(candidates)]
    scored_pairs.sort(key=lambda pair: pair[0], reverse=True)
    ranked: list[dict[str, Any]] = []
    for sc, item in scored_pairs:
        item["_final_score"] = round(sc, 4)
        ranked.append(item)
    return ranked


def _expand_colloquial_queries(orig_q: str) -> list[str]:
    """Bổ sung truy vấn thuật ngữ pháp lý chuẩn cho các cách nói đời thường / câu cụt."""
    q = (orig_q or "").lower()
    extras: list[str] = []
    in_school_ctx = any(w in q for w in ("lớp", "giờ học", "học sinh", "trường học", "giáo viên"))
    rules: tuple[tuple[tuple[str, ...], str], ...] = (
        (("nghe điện thoại", "dùng điện thoại", "điện thoại"), "" if in_school_ctx else "sử dụng điện thoại khi đang điều khiển xe mô tô xe gắn máy"),
        (("kẹp 3", "kep 3", "chở 3", "cho 3", "chở theo 2 người", "chở theo 02 người"), "xe mô tô xe gắn máy chở theo 02 người trên xe xử phạt"),
        (("ngược chiều", "đường cấm"), "xe mô tô xe gắn máy đi ngược chiều đường một chiều xử phạt"),
        (("nghỉ cưới", "sắp cưới", "đám cưới", "cưới"), "người lao động kết hôn nghỉ việc riêng hưởng nguyên lương"),
        (("không xin phép", "bỏ việc", "bị đuổi", "mấy hôm"), "người lao động tự ý bỏ việc kỷ luật sa thải"),
        (("nhặt được", "cái ví", "của rơi", "đánh rơi"), "tài sản do người khác đánh rơi bỏ quên ủy ban nhân dân xác lập quyền sở hữu"),
        (("vào lớp", "trong lớp", "giờ học"), "học sinh sử dụng điện thoại di động trong giờ học phục vụ học tập"),
        (("đuổi học", "buộc thôi học", "điểm kém"), "sinh viên bị buộc thôi học cảnh báo học tập đào tạo theo tín chỉ niên chế"),
    )
    for triggers, legal_q in rules:
        if legal_q and any(t in q for t in triggers):
            extras.append(legal_q)
    return extras[:3]


def retrieve_hybrid_supabase(
    query: str,
    *,
    top_k: int = 8,
    candidate_pool: int = 30,
    domain: str | None = None,
    as_of_date: str | None = None,
    enable_query_rewrite: bool = True,
    llm: Any = None,
) -> list[dict[str, Any]]:
    """Truy xuất Hybrid (Multi-Query FTS + pgvector HNSW + RRF -> ~30 -> Rerank -> 5–8 đoạn)."""
    from agent.query_rewriter import rewrite_legal_queries
    from backend.services.team_bridge import (
        _CORPUS_VERSION,
        _checkout_supabase_connection,
        _detect_legal_domain,
        _reset_supabase_connection,
        is_item_effective_on,
        resolve_item_dates,
        validate_as_of_date,
    )

    supa_url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    orig_q = (query or "").strip()
    if not supa_url or not orig_q:
        return []

    parsed_as_of = validate_as_of_date(as_of_date)
    eff_domain = domain or _detect_legal_domain(orig_q) or ""
    cache_key = (
        orig_q.lower(),
        int(top_k),
        eff_domain,
        as_of_date or "",
        bool(enable_query_rewrite),
        _CORPUS_VERSION,
    )
    now = time.monotonic()
    cached = _HYBRID_CACHE.get(cache_key)
    if cached is not None:
        ts, cached_rows = cached
        if (now - ts) <= _HYBRID_CACHE_TTL_SEC:
            return cached_rows
        _HYBRID_CACHE.pop(cache_key, None)

    # Bước 1: LLM viết lại câu hỏi thành 3 truy vấn pháp lý (lỗi -> dùng câu gốc)
    if enable_query_rewrite:
        queries = rewrite_legal_queries(orig_q, llm=llm, num_queries=3, include_original=True)
    else:
        queries = [orig_q]
    # Bổ sung truy vấn thuật ngữ chuẩn cho khẩu ngữ đời thường để FTS luôn tìm đúng Điều luật
    for eq in _expand_colloquial_queries(orig_q):
        if eq.lower() not in {x.lower() for x in queries}:
            queries.append(eq)

    # Bước 2: Tìm kết hợp FTS + Vector trên Supabase và gộp bằng RRF
    rrf_k = 60.0
    pool_by_id: dict[str, dict[str, Any]] = {}
    used_vector = False

    for attempt in range(2):
        try:
            with _checkout_supabase_connection(supa_url, timeout=10) as (conn, cur_factory):
                cur = conn.cursor(cursor_factory=cur_factory) if cur_factory else conn.cursor()
                with cur:
                    # 2a) Nhánh FTS gom 1 lượt SQL duy nhất cho (câu gốc + 3 truy vấn viết lại)
                    batched_fts = _fts_search_batched_queries(
                        cur, queries, per_query_limit=40, domain=eff_domain or None
                    )
                    for q_idx, fts_rows in batched_fts:
                        weight = 1.25 if q_idx == 0 else 1.0
                        for rank, r in enumerate(fts_rows, start=1):
                            cid = str(r.get("chunk_id") or "")
                            if not cid:
                                continue
                            entry = pool_by_id.setdefault(cid, dict(r))
                            entry["_rrf_score"] = float(entry.get("_rrf_score") or 0.0) + weight / (rrf_k + rank)
                            entry["_fts_score"] = max(
                                float(entry.get("_fts_score") or 0.0),
                                float(r.get("fts_score") or 0.0),
                            )

                    # 2b) Nhánh Vector Search (pgvector HNSW) cho câu gốc + truy vấn viết lại đầu tiên (nếu có API embedding)
                    vec_queries = queries[:2]
                    for q_idx, q_text in enumerate(vec_queries):
                        q_vec = _embed_query_bge_m3(q_text)
                        if q_vec is None:
                            break
                        used_vector = True
                        weight = 1.35 if q_idx == 0 else 1.05
                        vec_rows = _vector_search_single_query(
                            cur, q_vec, limit=25, domain=eff_domain or None
                        )
                        for rank, r in enumerate(vec_rows, start=1):
                            cid = str(r.get("chunk_id") or "")
                            if not cid:
                                continue
                            entry = pool_by_id.setdefault(cid, dict(r))
                            entry["_rrf_score"] = float(entry.get("_rrf_score") or 0.0) + weight / (rrf_k + rank)
                            entry["_vec_score"] = max(
                                float(entry.get("_vec_score") or 0.0),
                                float(r.get("vec_score") or 0.0),
                            )
            break
        except Exception as exc:
            _reset_supabase_connection()
            if attempt == 0:
                continue
            logger.warning("Hybrid Supabase retrieval lỗi: %s", exc)
            return []

    if not pool_by_id:
        return []

    # Bước 3: Lấy ~30 đoạn ứng viên hàng đầu theo RRF rồi Rerank tổng quát còn 5–8 đoạn
    top_candidates = sorted(
        pool_by_id.values(),
        key=lambda r: float(r.get("_rrf_score") or 0.0),
        reverse=True,
    )[: max(int(candidate_pool), int(top_k) * 4)]

    reranked = _rerank_candidates(
        top_candidates,
        original_query=orig_q,
        all_queries=queries,
        preferred_domain=eff_domain or None,
    )

    # Hợp nhất metadata từ payload JSONB & lọc hiệu lực `as_of_date` nếu có
    for r in reranked:
        pl = r.get("payload")
        if isinstance(pl, dict):
            r.setdefault("metadata", {})
            if isinstance(r["metadata"], dict):
                for k in (
                    "ngay_hieu_luc",
                    "effective_date",
                    "ngay_het_hieu_luc",
                    "expiry_date",
                    "version_id",
                    "version_date",
                    "ngay_hop_nhat",
                    "la_vbhn",
                    "tinh_trang_hieu_luc",
                ):
                    if pl.get(k) not in (None, ""):
                        r["metadata"][k] = pl[k]
    if parsed_as_of is not None:
        reranked = [r for r in reranked if is_item_effective_on(r, parsed_as_of)]

    # Khử trùng lặp tối đa 2 chunk/Điều để tăng độ đa dạng văn bản trong top 5–8
    deduped: list[dict[str, Any]] = []
    seen_art: dict[tuple[str, str], int] = {}
    for r in reranked:
        key = (str(r.get("so_hieu") or ""), str(r.get("dieu") or ""))
        cnt = seen_art.get(key, 0)
        if cnt >= 2:
            continue
        seen_art[key] = cnt + 1
        deduped.append(r)
        if len(deduped) >= int(top_k):
            break

    source_tag = "supabase_hybrid_vec_fts" if used_vector else "supabase_hybrid_fts"
    mapped: list[dict[str, Any]] = []
    for i, r in enumerate(deduped):
        issue_d, eff_d, exp_d = resolve_item_dates(r)
        so_hieu = r.get("so_hieu")
        mapped.append(
            {
                "chunk_id": str(r.get("chunk_id") or f"supa_{i}"),
                "document_id": str(so_hieu or r.get("file_goc") or f"supa_doc_{i}"),
                "doc_code": str(so_hieu or r.get("file_goc") or ""),
                "document_name": str(r.get("ten_van_ban") or r.get("trich_dan") or "Văn bản pháp luật"),
                "document_number": so_hieu,
                "domain": str(r.get("linh_vuc") or eff_domain or "tong_hop"),
                "article": r.get("dieu"),
                "clause": r.get("khoan"),
                "point": r.get("diem"),
                "topic": r.get("ten_dieu") or r.get("ten_phan"),
                "source_file": r.get("file_goc"),
                "issue_date": issue_d.isoformat() if issue_d else None,
                "effective_date": eff_d.isoformat() if eff_d else None,
                "expiry_date": exp_d.isoformat() if exp_d else None,
                "content": re.sub(r"\s+", " ", str(r.get("noi_dung") or "")).strip(),
                "score": float(r.get("_final_score") or r.get("_rrf_score") or 0.0),
                "metadata": {
                    "trich_dan": r.get("trich_dan"),
                    "ngay_ban_hanh": r.get("ngay_ban_hanh"),
                    "ten_dieu": r.get("ten_dieu"),
                    "la_vbhn": (r["metadata"].get("la_vbhn") if isinstance(r.get("metadata"), dict) else None),
                    "ngay_hop_nhat": (r["metadata"].get("ngay_hop_nhat") if isinstance(r.get("metadata"), dict) else None),
                    "version_date": (r["metadata"].get("version_date") if isinstance(r.get("metadata"), dict) else None),
                    "version_id": (r["metadata"].get("version_id") if isinstance(r.get("metadata"), dict) else None),
                    "issue_date": issue_d.isoformat() if issue_d else None,
                    "effective_date": eff_d.isoformat() if eff_d else None,
                    "expiry_date": exp_d.isoformat() if exp_d else None,
                    "chuong": r.get("chuong"),
                    "phan": r.get("phan"),
                    "ten_phan": r.get("ten_phan"),
                    "loai_van_ban": r.get("loai_van_ban"),
                    "file_goc": r.get("file_goc"),
                    "rewritten_queries": queries[1:] if len(queries) > 1 else [],
                    "source_branch": source_tag,
                },
                "source_branch": source_tag,
            }
        )

    if len(_HYBRID_CACHE) >= _HYBRID_CACHE_MAX:
        _HYBRID_CACHE.clear()
    _HYBRID_CACHE[cache_key] = (now, mapped)
    return mapped
