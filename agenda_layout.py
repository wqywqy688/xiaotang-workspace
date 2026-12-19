"""Measure the card once, paginate at semantic boundaries, then paint each page."""
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from itertools import groupby
from PIL import ImageFont
from agenda_snapshot import NAMES

WIDTH, PNG_LIMIT, PDF_HEIGHT = 1284, 9600, 2840
TITLE, GAP = 128, 50
DATE, BRAND, BOTTOM = 352, 194, 151
CJK = ("msyh.ttc", "simsun.ttc", "NotoSansCJK-Regular.ttc", "NotoSansSC-VF.ttf")
FACES = {
    "date": ("NotoSerifSC-VF.ttf", "STZHONGS.TTF", "simsun.ttc"),
    "serif": ("STZHONGS.TTF", "simsun.ttc", "NotoSerifSC-VF.ttf"),
    "bold": ("msyhbd.ttc", "Dengb.ttf"),
    "hand": ("simkai.ttf", "STKAITI.TTF"),
    "emoji": ("seguiemj.ttf", "seguisym.ttf"),
    "extra": ("simsunb.ttf", "SimsunExtG.ttf"),
}


@lru_cache(maxsize=48)
def font(face, size):
    for name in FACES.get(face, ()) + CJK:
        try:
            f = ImageFont.truetype(name, size)
            if name == "NotoSerifSC-VF.ttf":
                f.set_variation_by_name("SemiBold")
            return f
        except OSError:
            continue
    raise ValueError("找不到中文字体，请检查微软雅黑或宋体是否可用")


def face_for(ch, face):
    if 0x1F000 <= ord(ch) < 0x20000 or 0x2600 <= ord(ch) <= 0x27FF:
        return "emoji"
    return "extra" if ord(ch) >= 0x20000 else face


def runs(text, face):
    for key, chars in groupby(text, lambda ch: face_for(ch, face)):
        yield key, "".join(chars)


@lru_cache(maxsize=4096)
def advance(ch, face, size):
    return font(face_for(ch, face), size).getlength(ch)


def wrap(value, width, face, size):
    # Explicit line breaks (including blank lines) survive pagination.
    for paragraph in value.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).split("\n"):
        line, used = "", 0
        for ch in paragraph:
            length = advance(ch, face, size)
            if line and used + length > width - 8:
                yield line
                line, used = "", 0
            line += ch
            used += length
        yield line


@dataclass(frozen=True)
class Line:
    text: str
    style: str
    height: int
    checked: bool | None = None


@dataclass(frozen=True)
class Block:
    kind: str
    top: int
    height: int
    lines: tuple = ()
    title: str = ""
    label: str = ""
    checked: bool = False
    continued: bool = False
    day: date | None = None
    featured: bool = False


@dataclass(frozen=True)
class Page:
    day: date
    blocks: tuple
    height: int
    number: int


def item_lines(item, schedule):
    width = 751 if schedule else 962
    for text in wrap(item.title, width, "body", 56):
        yield Line(text, "title", 80)
    detail = "  ·  ".join(filter(None, (item.category, item.detail)))
    if detail:
        for text in wrap(detail, width, "body", 39):
            yield Line(text, "detail", 58)
    if item.notes:
        for text in wrap(item.notes, width, "body", 43):
            yield Line(text, "notes", 64)


def memo_lines(memo):
    if memo.title:
        for text in wrap(memo.title, 865, "hand", 62):
            yield Line(text, "memo_title", 82)
    if memo.body:
        for part in memo.body.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            checked = None
            if part.startswith(("☐ ", "☑ ")):
                checked, part = part[0] == "☑", part[2:]
            elif memo.checklist and part:
                checked = False
            for i, text in enumerate(wrap(part, 794 if checked is not None else 865, "hand", 62)):
                yield Line(text, "list" if checked is not None else "memo", 83,
                           checked if not i else None)


def summary(s):
    if s.name == NAMES[2]:
        return f"{s.completed} / {s.total} 已完成"
    if s.name == NAMES[1]:
        return f"{s.total - s.completed} 项待办"
    return f"{len(s.items)} 项"


class _Book:
    def __init__(self, pdf, combined, timestamp):
        self.limit = PDF_HEIGHT if pdf else PNG_LIMIT
        self.pdf = pdf
        self.combined = combined and not pdf
        self.footer = BOTTOM if timestamp or pdf else 68
        self.pages, self.blocks = [], []
        self.y = BRAND
        self.first = None
        self.highlight = False

    def push(self, kind, height, **kw):
        self.blocks.append(Block(kind, self.y, height, **kw))
        self.y += height

    def finish(self):
        if not self.blocks:
            return
        if len(self.pages) >= (150 if self.pdf else 300):
            raise ValueError("导出页数过多，请分段导出，或关闭备注")
        height = self.limit if self.pdf else self.y + self.footer
        self.pages.append(Page(self.first, tuple(self.blocks), height, len(self.pages) + 1))
        self.blocks = []
        self.y = BRAND

    def date(self, day, continued=False):
        if not self.blocks:
            self.first = day.day
        self.push("date", DATE, title=f"{day.day.month}月{day.day.day}日",
                  label=f"{day.day.year:04d}年  {day.weekday}", continued=continued, day=day.day)

    def room(self):
        return self.limit - self.footer - self.y

    def next_page(self, day):
        self.finish()
        self.date(day, True)

    def rows(self, day, section, rows):
        """Keep a heading with the first row. Split only a genuinely oversized item."""
        is_memo = section is None
        schedule = not is_memo and section.name == NAMES[0]
        overhead = 420 if is_memo else (49 if schedule else 39)
        head = 0 if is_memo else TITLE
        available = self.limit - BRAND - DATE - self.footer - head - overhead
        initial = True
        for item, lines in rows:
            start = 0
            remaining = sum(line.height for line in lines)
            while start < len(lines):
                gap = GAP if initial and self.blocks[-1].kind != "date" and not is_memo else 0
                need = remaining if remaining <= available else lines[start].height
                if gap + (head if initial else 0) + overhead + need > self.room():
                    if len(self.blocks) > 1 and self.blocks[-1].kind == "date":
                        self.y = self.blocks.pop().top - GAP
                        self.finish()
                        self.date(day)
                    else:
                        self.next_page(day)
                    initial, gap = True, 0
                self.y += gap
                if initial and not is_memo:
                    self.push("heading", TITLE, title=section.name, label=summary(section))
                used, end = 0, start
                while end < len(lines) and used + lines[end].height + overhead <= self.room():
                    used += lines[end].height
                    end += 1
                if end == start:
                    raise ValueError("单行高度超出页面范围")
                if is_memo:
                    self.push("memo", used + overhead, label=day.memo.color,
                              lines=lines[start:end], continued=bool(start))
                else:
                    mark = (self.highlight and schedule and item is not None and not start
                            and not item.done and ":" in item.time and item.time >= self.clock)
                    if mark:
                        self.highlight = False
                    self.push("row", used + overhead, title=section.name, lines=lines[start:end], featured=mark,
                              label=item.time if item else "", checked=bool(item and item.done),
                              continued=bool(start))
                remaining -= used
                initial, start = False, end

    def append(self, day):
        if not self.combined or self.room() < DATE + TITLE + 160 + GAP:
            self.finish()
        if self.blocks:
            self.y += GAP
        self.date(day)
        for s in day.sections:
            rows = ((t, tuple(item_lines(t, s.name == NAMES[0]))) for t in s.items)
            if not s.items:
                rows = [(None, (Line("已全部完成，已隐藏完成项", "empty", 80),))]
            self.rows(day, s, rows)
        if not day.sections and not day.memo:
            self.push("empty", 165, title="所选内容暂无安排")
        if day.memo:
            self.rows(day, None, [(None, tuple(memo_lines(day.memo)))])


def paginate(snapshot, mode="daily"):
    book = _Book(mode == "pdf", mode == "combined", snapshot.options.timestamp)
    book.clock = snapshot.generated.strftime("%H:%M")
    for day in snapshot.days:
        book.highlight = day.day == snapshot.generated.date()
        book.append(day)
    book.finish()
    return tuple(book.pages)
