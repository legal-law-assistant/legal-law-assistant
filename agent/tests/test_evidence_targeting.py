from agent.evidence_targeting import target, matches, targeted_evidence
from agent.schemas import LegalDocumentChunk
from agent.answer_guards import money_amounts


def chunk(cid, number, article, clause, content):
    return LegalDocumentChunk(chunk_id=cid, document_name="Test", document_number=number, article=article, clause=clause, content=content)


def test_targeted_labor_does_not_match_other_document_or_clause(tmp_path):
    q = "Khoản 2 Điều 35 Bộ luật Lao động quy định gì?"
    good = chunk("good", "45/2019/QH14", "Điều 35", "Khoản 2", "Nội dung kiểm thử")
    wrong = chunk("wrong", "145/2020/NĐ-CP", "Điều 35", "Khoản 2", "Nội dung kiểm thử")
    c1 = chunk("c1", "45/2019/QH14", "Điều 35", "Khoản 1", "Nội dung kiểm thử")
    assert targeted_evidence(q, [wrong, c1, good], tmp_path) == [good]


def test_targeted_traffic_requires_money_and_correct_article(tmp_path):
    q = "Đi xe máy vi phạm nồng độ cồn bị phạt bao nhiêu tiền theo từng mức?"
    spec = target(q)
    assert spec is not None
    rows = [chunk(str(n), "168/2024/NĐ-CP", "Điều 7", f"Khoản {n}", "Nồng độ cồn: phạt 1 triệu đồng") for n in (6,8,9)]
    noise = chunk("wrong", "168/2024/NĐ-CP", "Điều 6", "Khoản 9", "Nồng độ cồn: phạt 1 triệu đồng")
    assert len(targeted_evidence(q, [noise,*rows], tmp_path)) == 3
    assert not matches(chunk("no-money", "168/2024/NĐ-CP", "Điều 7", "Khoản 6", "Nồng độ cồn bị cấm"), spec)


def test_real_corpus_targeting_when_available():
    from pathlib import Path
    import pytest
    root = Path(__file__).resolve().parents[2]
    if not (root / "data/chunks/chunks.jsonl").is_file():
        pytest.skip("Original corpus not available")
    q = "Đi xe máy vi phạm nồng độ cồn bị phạt bao nhiêu tiền theo từng mức?"
    docs = targeted_evidence(q, [], root)
    assert len(docs) >= 3
    assert all(d.document_number == "168/2024/NĐ-CP" and money_amounts(d.content) for d in docs)
    docs = targeted_evidence("Khoản 2 Điều 35 Bộ luật Lao động quy định gì?", [], root)
    assert docs and all(d.document_number == "45/2019/QH14" for d in docs)
