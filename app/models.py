from __future__ import annotations

from dataclasses import dataclass, field, asdict


@dataclass
class Segment:
    start: float  # 秒
    end: float
    text: str

    @property
    def stamp(self) -> str:
        return format_time(self.start)


@dataclass
class Todo:
    task: str
    owner: str = "未定"
    due: str = "未定"


@dataclass
class Minutes:
    title: str = "会議議事録"
    summary: str = ""
    decisions: list[str] = field(default_factory=list)
    todos: list[Todo] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def format_time(sec: float) -> str:
    sec = max(0, int(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
