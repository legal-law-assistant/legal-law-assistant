# -*- coding: utf-8 -*-
"""ket_noi_pg.py - Mở kết nối PostgreSQL bằng psycopg v3 nếu có, không thì psycopg2.

SQL trong rag/ chỉ dùng phần chung của hai bản: tham số %s, executemany, ép kiểu rõ ràng (%s::date, %s::vector),
không dùng execute_values, `IN %s` hay `with conn` (v3 đóng kết nối khi thoát khối, v2 thì không).
"""
from __future__ import annotations

import re
from typing import Any


def ket_noi(url: str, timeout: int = 10):
    # Dạng SQLAlchemy (postgresql+psycopg://) không dùng trực tiếp được với driver
    url = re.sub(r"^postgres(?:ql)?(?:\+psycopg2?)?://", "postgresql://", url.strip())
    try:
        import psycopg
    except ImportError:
        import psycopg2

        return psycopg2.connect(url, connect_timeout=timeout)
    # Pooler của Supabase ở transaction mode (cổng 6543) không giữ prepared statement giữa các giao dịch.
    return psycopg.connect(url, connect_timeout=timeout, prepare_threshold=None)


def lay_dict(cur: Any) -> list[dict[str, Any]]:
    """fetchall() dạng dict, không phụ thuộc RealDictCursor (v2) hay dict_row (v3)."""
    cot = [c[0] for c in cur.description]
    return [dict(zip(cot, r)) for r in cur.fetchall()]
