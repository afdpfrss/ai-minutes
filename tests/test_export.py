import json

import pytest
from docx import Document

from app.export import export, to_markdown
from app.models import Minutes, Segment, Todo


@pytest.fixture
def minutes():
    return Minutes(title="テスト会議", summary="要約文です。", decisions=["A案で進める"],
                   todos=[Todo("資料作成", "佐藤", "12月25日")],
                   segments=[Segment(0, 3, "はじまり"), Segment(65, 70, "おわり")],
                   meta={"source": "a.wav"})


def test_markdown_has_all_sections(minutes):
    md = to_markdown(minutes)
    for part in ["# テスト会議", "## 要約", "## 決定事項", "- A案で進める", "## ToDo",
                 "| 資料作成 | 佐藤 | 12月25日 |", "[01:05] おわり"]:
        assert part in md


def test_markdown_empty_lists():
    md = to_markdown(Minutes())
    assert "(なし)" in md


def test_docx_roundtrip(minutes, tmp_path):
    p = tmp_path / "m.docx"
    export(minutes, "docx", str(p))
    doc = Document(str(p))
    text = "\n".join(x.text for x in doc.paragraphs)
    assert "要約文です。" in text and "A案で進める" in text and "[01:05] おわり" in text
    cells = [c.text for c in doc.tables[0].rows[1].cells]
    assert cells == ["資料作成", "佐藤", "12月25日"]


def test_pdf_is_valid(minutes, tmp_path):
    p = tmp_path / "m.pdf"
    export(minutes, "pdf", str(p))
    data = p.read_bytes()
    assert data.startswith(b"%PDF") and len(data) > 1000


def test_json_and_unknown_format(minutes, tmp_path):
    p = tmp_path / "m.json"
    export(minutes, "json", str(p))
    assert json.loads(p.read_text(encoding="utf-8"))["todos"][0]["owner"] == "佐藤"
    with pytest.raises(ValueError):
        export(minutes, "xlsx", str(tmp_path / "x"))
