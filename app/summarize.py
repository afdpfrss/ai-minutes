"""長い会議の文字起こしを分割して要約し、決定事項・ToDo を抽出する(map-reduce)。"""
from __future__ import annotations

import json
import re

from .llm import LLM
from .models import Minutes, Segment, Todo

EXTRACT_SYSTEM = """あなたは会議の議事録を作る日本語のアシスタントです。
与えられた会議の文字起こし(話した順、[mm:ss] 付き)だけを根拠に、次の JSON を出力してください。
書かれていないことを作らないこと。担当者は、名前(「佐藤さん」「佐藤が」など)が文字起こしに出てくる場合だけ書き、分からなければ「未定」にしてください。期限も同様です。
{"summary": "この部分の要約(2〜4文)",
 "decisions": ["決まったこと", ...],
 "todos": [{"task": "やること", "owner": "担当者(不明なら未定)", "due": "期限(不明なら未定)"}, ...]}
決定事項・ToDo がなければ空の配列にしてください。"""

MERGE_SYSTEM = """あなたは会議の議事録を作る日本語のアシスタントです。
会議を分けて作った部分要約が渡されます。重複をまとめ、全体の要約(3〜5文)と、会議全体のタイトル(20字以内)を作ってください。
JSON: {"title": "...", "summary": "..."}"""


def segments_to_text(segments: list[Segment]) -> str:
    return "\n".join(f"[{s.stamp}] {s.text}" for s in segments)


def chunk_segments(segments: list[Segment], max_chars: int = 3000) -> list[list[Segment]]:
    """発言の区切りを保ったまま、各塊が max_chars 前後になるよう分ける。"""
    chunks: list[list[Segment]] = []
    cur: list[Segment] = []
    size = 0
    for seg in segments:
        n = len(seg.text) + 8
        if cur and size + n > max_chars:
            chunks.append(cur)
            cur, size = [], 0
        cur.append(seg)
        size += n
    if cur:
        chunks.append(cur)
    return chunks


def parse_json_loose(raw: str) -> dict:
    """LLM の出力から JSON を取り出す(コードフェンスや前置きがあっても拾う)。"""
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return {}


UNKNOWN_WORDS = ("不明", "なし", "未定", "特になし", "不詳", "n/a", "null", "none")


def _clean_field(v) -> str:
    v = str(v or "").strip()
    return "未定" if (not v or any(w in v.lower() for w in UNKNOWN_WORDS)) else v


def normalize_extract(d: dict) -> tuple[str, list[str], list[Todo]]:
    summary = d.get("summary") if isinstance(d.get("summary"), str) else ""
    decisions = [str(x).strip() for x in d.get("decisions", []) if str(x).strip()] \
        if isinstance(d.get("decisions"), list) else []
    todos: list[Todo] = []
    raw_todos = d.get("todos") if isinstance(d.get("todos"), list) else []
    for t in raw_todos:
        if isinstance(t, str):
            t = {"task": t}
        if not isinstance(t, dict) or not str(t.get("task", "")).strip():
            continue
        todos.append(Todo(
            task=str(t["task"]).strip(),
            owner=_clean_field(t.get("owner")),
            due=_clean_field(t.get("due")),
        ))
    return summary.strip(), decisions, todos


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for x in items:
        key = re.sub(r"\s+", "", x)
        if key not in seen:
            seen.add(key)
            out.append(x)
    return out


def summarize(segments: list[Segment], llm: LLM, max_chars: int = 3000, progress=None) -> Minutes:
    chunks = chunk_segments(segments, max_chars)
    summaries: list[str] = []
    decisions: list[str] = []
    todos: list[Todo] = []
    for i, ch in enumerate(chunks, 1):
        if progress:
            progress(f"要約中 ({i}/{len(chunks)})", i - 1, len(chunks))
        raw = llm.complete_json(EXTRACT_SYSTEM, segments_to_text(ch))
        s, d, t = normalize_extract(parse_json_loose(raw))
        if s:
            summaries.append(s)
        decisions += d
        todos += t
    title = "会議議事録"
    if len(summaries) <= 1:
        summary = summaries[0] if summaries else ""
    else:
        parts = "\n".join(f"({i}) {s}" for i, s in enumerate(summaries, 1))
        merged = parse_json_loose(llm.complete_json(MERGE_SYSTEM, parts))
        summary = str(merged.get("summary") or " ".join(summaries)).strip()
        title = str(merged.get("title") or title).strip()
    seen_todo, uniq_todos = set(), []
    for t in todos:
        k = re.sub(r"\s+", "", t.task)
        if k not in seen_todo:
            seen_todo.add(k)
            uniq_todos.append(t)
    return Minutes(title=title, summary=summary, decisions=_dedupe(decisions),
                   todos=uniq_todos, segments=segments,
                   meta={"chunks": len(chunks), "llm": getattr(llm, "name", "")})
