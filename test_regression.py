from pathlib import Path
import subprocess
import sys
import os

import tempfile

import app
import core
from unittest.mock import patch
def check_sticky(cls, count):
    with tempfile.TemporaryDirectory() as tmp:
        a = cls(Path(tmp) / "sticky.db")
        a.withdraw()
        try:
            tid = core.create_daily_template(a.conn, {"title": "daily", "repeat_time": "08:00"})
            a.conn.execute("DELETE FROM tasks WHERE repeat_template_id=?", (tid,))
            a.conn.commit()
            events = []
            def track(fn):
                def call(*args, **kwargs):
                    events.append(fn.__name__)
                    return fn(*args, **kwargs)
                return call
            with patch.object(core, "ensure_daily_instances", track(core.ensure_daily_instances)), \
                 patch.object(core, "list_daily_instances", track(core.list_daily_instances)):
                for _ in range(2):
                    events.clear()
                    a.open_sticky_window()
                    assert events == ["ensure_daily_instances"] * count + ["list_daily_instances"], events
                    rows = core.list_daily_instances(a.conn)
                    assert len(rows) == 1 and rows[0]["title"] == "daily"
                    assert len(a.sticky_window.inner.winfo_children()) == 1
                core.delete_task(a.conn, rows[0]["id"])
                a.open_sticky_window()
                assert not core.list_daily_instances(a.conn)
        finally:
            a._on_close()


def check_smoke():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "workspace.db"
        db.touch()
        env = dict(os.environ, XIAOTANG_DATA_DIR=tmp)
        for fault in ("", "view", "callback"):
            code = """import app
original = app.DirectorDeskApp.show_view
def fail():
    raise RuntimeError('intentional-smoke-failure')
def show(self, name):
    if name == 'calendar':
        if fault == 'view':
            fail()
        if fault == 'callback':
            self.after_idle(fail)
    original(self, name)
app.DirectorDeskApp.show_view = show
app.main()
"""
            result = subprocess.run(
                [sys.executable, "-B", "-c", f"fault={fault!r}\n" + code, "--smoke", "--db", str(db)],
                cwd=Path(__file__).resolve().parent, env=env, capture_output=True, timeout=30,
            )
            assert result.returncode == int(bool(fault)), (fault, result.stderr)
            if fault:
                assert b"intentional-smoke-failure" in result.stderr
            else:
                assert not result.stderr, result.stderr


if __name__ == "__main__":
    check_sticky(app.DirectorDeskApp, 1)
    assert app.text_color_on("#ffffff") == "#1F2A2E"
    assert app.text_color_on("#000000") == app.text_color_on("bad") == app.WHITE
    check_smoke()
    print("Regression tests passed")
