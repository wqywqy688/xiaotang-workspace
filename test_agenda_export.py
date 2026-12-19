"""Offline export checks. All writes go to disposable folders; no system clipboard writes."""
from contextlib import closing
from datetime import date, datetime
from io import BytesIO
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from pypdf import PdfReader
import agenda_export as export
import agenda_layout as layout
import agenda_snapshot as snap
import core
import safe_files


def rejects(call, message=""):
    try:
        call()
    except (OSError, ValueError) as exc:
        assert message in str(exc), str(exc)
    else:
        raise AssertionError("unsafe operation accepted")


def check(c, folder):
    t = date(2028, 2, 29)
    now = datetime(2028, 2, 29, 8, 40)
    title = "复核👋★ 〇 𠮷 " + "A" * 110 + " 中文" * 30
    note = "分行\n\nhttps://example.invalid/" + "a" * 5000
    for n in range(103):
        core.create_task(c, dict(title=title if n == 0 else f"第{n}件事",
                                 notes=note if not n else "", due_at=f"{t} 10:00"))
    c.commit()
    initial = tuple(c.iterdump())
    s = snap.capture(c, t, t, snap.Options(notes=True), now)
    for mode in ("daily", "pdf", "combined"):
        pages = layout.paginate(s, mode)
        assert len(pages) >= 2
        for p in pages:
            assert p.blocks[0].kind == "date" and p.blocks[0].day == t
            assert p.height <= (layout.PDF_HEIGHT if mode == "pdf" else layout.PNG_LIMIT)
            assert p.blocks[-1].kind == "row" and p.blocks[-1].top+p.blocks[-1].height < p.height
            for a,b in zip(p.blocks,p.blocks[1:]):
                assert a.top + a.height <= b.top and (a.kind != "heading" or b.kind == "row")
        rows = [b for p in pages for b in p.blocks if b.kind == "row"]
        assert sum(not b.continued for b in rows) == 103
        assert "".join(l.text for b in rows for l in b.lines if l.style == "notes") == note.replace("\n","")
        assert "".join(l.text for b in rows for l in b.lines if l.style == "title").startswith(title)
    pdf = folder / "多页 日程.pdf"
    count = export.save_pdf(c, export.targets(c, pdf, pages, True)[0], s)
    reader = PdfReader(pdf)
    assert len(reader.pages) == count > 2
    for p in reader.pages:
        assert len(p.images) == 1 and p.images[0].image.size == (layout.WIDTH, layout.PDF_HEIGHT)
    week = snap.capture(c, t + snap.DAY, t + snap.DAY*7, now=now)
    pages = layout.paginate(week)
    assert len(pages) == 7 and len(layout.paginate(week, "combined")) == 1
    batch = export.targets(c, folder / "七 天", pages)
    assert len(batch) == 7 and batch[2].path.name.endswith("_003_2028-03-03.png")
    batch[1].path.write_bytes(b"other process")
    rejects(lambda: export.save_png(c, batch, week, pages), "前 1 张已保存")
    assert not batch[2].path.exists() and batch[1].path.read_bytes() == b"other process"
    first = batch[0].path
    with Image.open(first) as img, export.render(pages[0], week, count=7) as expected:
        assert img.tobytes() == expected.tobytes()
        dib, png = export.clipboard_data(img)
        assert Image.open(BytesIO(png)).tobytes() == Image.open(BytesIO(dib)).tobytes() == img.tobytes()

    def target(path):
        return safe_files.destination(c, path, ".png")
    db = Path(c.execute("PRAGMA database_list").fetchone()[2])
    forged = folder / "备份.png"
    forged.write_bytes(db.read_bytes())
    for path in (db, str(db)+"-wal", db.with_suffix(".db.png"), folder, pdf, forged,
                 folder/"假名.pdf.png.", folder/"x.sqlite3.png", Path("assets/agenda_blossom.png")):
        rejects(lambda: target(path))
    alias = folder / "别名.png"
    os.link(first, alias)
    rejects(lambda: target(alias))
    alias.unlink()
    try:
        alias.symlink_to(first)
    except OSError:
        print("Symbolic link creation unavailable")
    else:
        rejects(lambda: target(alias))
    first.chmod(stat.S_IREAD)
    rejects(lambda: target(first))
    first.chmod(stat.S_IREAD | stat.S_IWRITE)
    approved, before = target(first), first.read_bytes()
    def publish(fn, approval=approved):
        safe_files.publish(c, first, ".png", fn, approved=approval)
    def fail(tmp):
        tmp.write_bytes(b"partial")
        raise OSError("disk full")
    rejects(lambda: publish(fail))
    rejects(lambda: publish(fail, None), "确认覆盖")
    with patch("safe_files.os.replace", side_effect=PermissionError):
        rejects(lambda: publish(lambda path: path.write_bytes(b"blocked")))
    if os.name == "nt":
        with first.open("rb"):
            rejects(lambda: publish(lambda path: path.write_bytes(b"locked")))
    assert first.read_bytes() == before and not list(folder.glob(".xiaotang-*"))
    publish(lambda path: path.write_bytes(before))
    rejects(lambda: publish(fail), "发生变化")
    assert tuple(c.iterdump()) == initial
    print("103 items, long text, round-trip, safety, partial batch OK. PDF pages", count)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, closing(core.connect(Path(tmp)/"模拟.db")) as c:
        check(c, Path(tmp))
