"""Create a synthetic schema locally. Never execute code from a historical archive."""
from pathlib import Path
import sqlite3, tempfile
from datetime import date, timedelta
import core

with tempfile.TemporaryDirectory() as folder:
    base=Path(folder)
    db=base/"simulation.db"
    c=sqlite3.connect(db)
    c.executescript("""
    PRAGMA user_version=2;
    CREATE TABLE tasks (
        id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT DEFAULT '其他',
        status TEXT DEFAULT '待办', source TEXT DEFAULT '', location TEXT DEFAULT '',
        due_at TEXT, remind_option TEXT DEFAULT '不提醒', remind_at TEXT,
        importance INTEGER, urgency INTEGER, notes TEXT DEFAULT '',
        created_at TEXT DEFAULT '2025-01-01 10:00', updated_at TEXT DEFAULT '2025-01-01 10:00',
        completed_at TEXT, notified INTEGER DEFAULT 0
    );
    """)
    for i in (0,24,25,49,50,79,80,100):
        c.execute("INSERT INTO tasks(title,importance,urgency) VALUES(?,?,?)",(f"模拟{i}",100-i,i))
    c.commit()
    c.close()
    c=core.connect(db)
    assert c.execute("pragma user_version").fetchone()[0]==4
    for t in core.list_tasks(c):
        core.update_task(c,t["id"],t)
        u=core.get_task(c,t["id"])
        assert u["importance"]+u["urgency"]==100 and u["urgency"]==int(t["title"][2:])
        assert u["urgency_mode"]=="manual"
    k=core.create_daily_template(c,dict(title="整理样书",repeat_time="17:00"))
    end=date(date.today().year+1,1,2)
    core.ensure_daily_instances(c,end)
    assert core.ensure_daily_instances(c,end)==0
    assert len(core.list_daily_instances(c,end))==1
    assert core.list_daily_instances(c,end)[0]["urgency_mode"]=="auto"
    c.close()
    restored=next(base.glob("*.before-p0-*.db"))
    c=sqlite3.connect(restored)
    assert c.execute("pragma user_version").fetchone()[0]==2
    assert c.execute("SELECT count(*) FROM tasks").fetchone()[0]==8 and c.execute("pragma integrity_check").fetchone()[0]=="ok"
    c.close()
    print("v2 to v4, exact scores, new year generation and v2 rollback passed")
