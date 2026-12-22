from app.models import Segment, format_time
from app.summarize import chunk_segments, normalize_extract, parse_json_loose, summarize
from tests.conftest import FakeLLM


def segs(n, text="あ" * 100):
    return [Segment(i * 5, i * 5 + 5, text) for i in range(n)]


def test_chunking_splits_long_meeting_and_keeps_order():
    chunks = chunk_segments(segs(50), max_chars=1000)
    assert len(chunks) > 3
    flat = [s for c in chunks for s in c]
    assert flat == segs(50)
    assert all(sum(len(s.text) for s in c) <= 1100 for c in chunks)


def test_chunking_short_meeting_is_one_chunk():
    assert len(chunk_segments(segs(3), 3000)) == 1
    assert chunk_segments([], 3000) == []


def test_oversized_single_segment_still_forms_chunk():
    assert len(chunk_segments([Segment(0, 1, "あ" * 5000)], 1000)) == 1


def test_parse_json_loose_handles_fences_and_garbage():
    assert parse_json_loose('{"a": 1}') == {"a": 1}
    assert parse_json_loose('結果です\n```json\n{"a": 2}\n```') == {"a": 2}
    assert parse_json_loose("JSON ではない") == {}


def test_normalize_fills_defaults_and_drops_empty():
    s, d, t = normalize_extract({
        "summary": " 要約 ", "decisions": ["A", "", "B"],
        "todos": [{"task": "x", "owner": None}, {"task": ""}, "文字列だけのToDo", 5],
    })
    assert s == "要約" and d == ["A", "B"]
    assert [(x.task, x.owner, x.due) for x in t] == [("x", "未定", "未定"), ("文字列だけのToDo", "未定", "未定")]


def test_normalize_survives_wrong_types():
    assert normalize_extract({"summary": 3, "decisions": "x", "todos": None}) == ("", [], [])


def test_summarize_single_chunk_structure():
    llm = FakeLLM()
    m = summarize(segs(3), llm)
    assert m.summary == "新サイトの公開日を決めた。"
    assert m.decisions == ["公開日は来月10日"]
    assert m.todos[0].owner == "田中" and m.todos[0].due == "来週金曜"
    assert len(llm.calls) == 1
    assert "[00:00]" in llm.calls[0][1]


def test_summarize_map_reduce_merges_and_dedupes():
    llm = FakeLLM()
    progress = []
    m = summarize(segs(50), llm, max_chars=1000, progress=lambda *a: progress.append(a))
    n = m.meta["chunks"]
    assert n > 1
    assert len(llm.calls) == n + 1          # 各塊 + 全体まとめ
    assert m.title == "新サイト公開会議"
    assert m.summary == "全体の要約です。"
    assert m.decisions == ["公開日は来月10日"]   # 同じ内容は1つに
    assert len(m.todos) == 1
    assert len(progress) == n


def test_summarize_empty_transcript():
    m = summarize([], FakeLLM())
    assert m.summary == "" and m.todos == []


def test_format_time():
    assert format_time(5) == "00:05"
    assert format_time(125) == "02:05"
    assert format_time(3725) == "01:02:05"


def test_unknown_owner_phrases_become_mitei():
    _, _, t = normalize_extract({"todos": [{"task": "x", "owner": "担当者(不明)", "due": "なし"}]})
    assert (t[0].owner, t[0].due) == ("未定", "未定")
