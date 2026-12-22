import json

from app.models import Segment


class FakeTranscriber:
    def __init__(self, segments=None):
        self.segments = segments or [
            Segment(0, 5, "本日の議題は新サイトの公開日です。"),
            Segment(5, 12, "公開日は来月十日に決定しました。"),
            Segment(12, 20, "田中さんが来週金曜までに原稿を確認してください。"),
        ]

    def transcribe(self, audio_path, language="ja", prompt=""):
        return self.segments


class FakeLLM:
    """呼ばれた内容を記録し、固定の JSON を返すモック(API キー不要)。"""
    name = "fake"

    def __init__(self):
        self.calls = []

    def complete_json(self, system, user):
        self.calls.append((system, user))
        if "全体のタイトル" in system or "部分要約" in system:
            return json.dumps({"title": "新サイト公開会議", "summary": "全体の要約です。"}, ensure_ascii=False)
        return json.dumps({
            "summary": "新サイトの公開日を決めた。",
            "decisions": ["公開日は来月10日"],
            "todos": [{"task": "原稿を確認する", "owner": "田中", "due": "来週金曜"}],
        }, ensure_ascii=False)
