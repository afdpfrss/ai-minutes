"""議事録を Markdown / Word(docx)/ PDF に書き出す。"""
from __future__ import annotations

from pathlib import Path

from .models import Minutes


def to_markdown(m: Minutes, with_transcript: bool = True) -> str:
    lines = [f"# {m.title}", ""]
    if m.meta.get("source"):
        lines += [f"- 音声: {m.meta['source']}", ""]
    lines += ["## 要約", "", m.summary or "(要約なし)", "", "## 決定事項", ""]
    lines += [f"- {d}" for d in m.decisions] or ["- (なし)"]
    lines += ["", "## ToDo", "", "| やること | 担当 | 期限 |", "|---|---|---|"]
    lines += [f"| {t.task} | {t.owner} | {t.due} |" for t in m.todos] or ["| (なし) | | |"]
    if with_transcript:
        lines += ["", "## 文字起こし", ""]
        lines += [f"- [{s.stamp}] {s.text}" for s in m.segments]
    return "\n".join(lines) + "\n"


def to_docx(m: Minutes, path: str, with_transcript: bool = True) -> None:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Yu Gothic"
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Yu Gothic")
    style.font.size = Pt(10.5)
    doc.add_heading(m.title, 0)
    doc.add_heading("要約", 1)
    doc.add_paragraph(m.summary or "(要約なし)")
    doc.add_heading("決定事項", 1)
    for d in m.decisions or ["(なし)"]:
        doc.add_paragraph(d, style="List Bullet")
    doc.add_heading("ToDo", 1)
    table = doc.add_table(rows=1, cols=3)
    table.style = "Light Grid Accent 1"
    for c, h in zip(table.rows[0].cells, ["やること", "担当", "期限"]):
        c.text = h
    for t in m.todos:
        row = table.add_row().cells
        row[0].text, row[1].text, row[2].text = t.task, t.owner, t.due
    if with_transcript:
        doc.add_heading("文字起こし", 1)
        for s in m.segments:
            doc.add_paragraph(f"[{s.stamp}] {s.text}")
    doc.save(path)


def to_pdf(m: Minutes, path: str, with_transcript: bool = True) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    pdfmetrics.registerFont(UnicodeCIDFont("HeiseiKakuGo-W5"))
    base = ParagraphStyle("b", fontName="HeiseiKakuGo-W5", fontSize=10, leading=16, wordWrap="CJK")
    h1 = ParagraphStyle("h1", parent=base, fontSize=17, leading=24, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=base, fontSize=12.5, leading=18, spaceBefore=12, spaceAfter=4,
                        textColor=colors.HexColor("#1d4ed8"))
    p = lambda t, s=base: Paragraph(escape(t), s)
    story = [p(m.title, h1), p("要約", h2), p(m.summary or "(要約なし)"), p("決定事項", h2)]
    story += [p("・" + d) for d in m.decisions] or [p("(なし)")]
    story.append(p("ToDo", h2))
    data = [[p("やること"), p("担当"), p("期限")]] + [[p(t.task), p(t.owner), p(t.due)] for t in m.todos]
    tbl = Table(data, colWidths=[95 * mm, 35 * mm, 35 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(tbl)
    if with_transcript:
        story.append(p("文字起こし", h2))
        story += [p(f"[{s.stamp}] {s.text}") for s in m.segments]
    SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm, title=m.title).build(story)


FORMATS = ("md", "docx", "pdf", "json")


def export(m: Minutes, fmt: str, path: str) -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if fmt == "md":
        Path(path).write_text(to_markdown(m), encoding="utf-8")
    elif fmt == "docx":
        to_docx(m, path)
    elif fmt == "pdf":
        to_pdf(m, path)
    elif fmt == "json":
        import json
        Path(path).write_text(json.dumps(m.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        raise ValueError(f"未対応の形式: {fmt}")
    return path
