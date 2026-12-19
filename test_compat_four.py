"""Exercise a version 3 local database, forced rollback and re-opening without live data."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date,timedelta
from unittest.mock import patch
import json,sqlite3
import core,migration,records,recurrence


def fixture(db):
    with closing(sqlite3.connect(db)) as c:
        c.executescript("""
        CREATE TABLE tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT,kind TEXT,status TEXT,source TEXT DEFAULT '',
            location TEXT DEFAULT '',due_at TEXT,remind_option TEXT DEFAULT '不提醒',remind_at TEXT,importance INTEGER,
            urgency INTEGER,notes TEXT DEFAULT '',created_at TEXT,updated_at TEXT,completed_at TEXT,notified INTEGER DEFAULT 0,
            repeat_rule TEXT DEFAULT '',repeat_template_id INTEGER,repeat_time TEXT DEFAULT '',occurrence_date TEXT DEFAULT '',
            span_start TEXT,span_end TEXT,span_color TEXT,urgency_mode TEXT DEFAULT 'manual',minutes INTEGER DEFAULT 0,sort_rank INTEGER);
        CREATE TABLE transitions(task_id INTEGER,previous TEXT,current TEXT,changed TEXT);
        CREATE TABLE daily_skips(template_id INTEGER,occurrence_date TEXT,PRIMARY KEY(template_id,occurrence_date));
        CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        PRAGMA user_version=3;
        INSERT INTO tasks(id,title,kind,status,importance,urgency,created_at,updated_at)
            VALUES(17,'开放日','学习','待办',47,69,'2025-12-31 12:00','2025-12-31 12:00'),
                  (29,'校对手册','学习','待办',83,56,'2025-12-31 13:00','2025-12-31 13:00'),
                  (33,'校对手册','学习','已完成',83,56,'2025-12-31 13:00','2025-12-31 13:00');
        UPDATE tasks SET span_start='2025-12-31',span_end='2026-01-01',due_at='2026-01-01 21:00' WHERE id=17;
        UPDATE tasks SET repeat_rule='daily',repeat_time='14:00' WHERE id=29;
        UPDATE tasks SET repeat_template_id=29,repeat_time='14:00',occurrence_date='2025-12-31',
            due_at='2025-12-31 14:00',completed_at='2025-12-31 13:53' WHERE id=33;
        INSERT INTO daily_skips VALUES(29,'2026-01-01');
        INSERT INTO settings VALUES('start.17','08:00'),('desk.memo','小棠书友会');
        INSERT INTO transitions VALUES(33,'待办','已完成','2025-12-31 13:53:00');
        """)


def compare(db,version):
    with closing(sqlite3.connect(db)) as c:
        assert c.execute("pragma user_version").fetchone()[0]==version
        assert c.execute("pragma integrity_check").fetchone()[0]=="ok"
        assert c.execute("select id,importance,urgency from tasks order by id").fetchall()==[(17,47,69),(29,83,56),(33,83,56)]
        assert c.execute("select previous from transitions").fetchone()[0]=="待办"
        if version==3:
            assert "uid" not in {r[1] for r in c.execute("pragma table_info(tasks)")}


with TemporaryDirectory() as tmp:
    db=Path(tmp)/"old.db"
    fixture(db)
    upgrade=migration.upgrade
    def fail(c):
        c.set_authorizer(lambda op,arg,*_:sqlite3.SQLITE_DENY if op==sqlite3.SQLITE_CREATE_TABLE and arg=="trash" else sqlite3.SQLITE_OK)
        upgrade(c)
    with patch.object(migration,"upgrade",fail):
        try:
            core.connect(db)
            raise AssertionError("expected rollback")
        except sqlite3.DatabaseError as ex:
            assert "authorized" in str(ex)
    compare(db,3)
    with closing(core.connect(db)) as c:
        assert core.get_task(c,17)["start_time"]=="08:00"
        assert records.memos(c)[0]["body"]=="小棠书友会"
        keys=[core.get_task(c,i)["uid"] for i in (17,29,33)]
    compare(db,4)
    with closing(core.connect(db)) as c:
        assert [core.get_task(c,i)["uid"] for i in (17,29,33)]==keys
        assert recurrence.ensure(c,date(2026,1,2))==1
        assert recurrence.ensure(c,date(2026,1,2))==0
        assert not core.list_daily_instances(c,date(2026,1,1))
        assert core.get_task(c,33)["completed_at"]=="2025-12-31 13:53"
        backup=Path(tmp)/"after.db"
        core.backup_db(c,backup)
    with closing(core.connect(backup)) as c:
        assert core.get_task(c,17)["uid"]==keys[0]
    saved=list(Path(tmp).glob("old.before-*.db"))
    assert len(saved)==2
    for f in saved:compare(f,3)
    print("v3 forced rollback, original and 2 verified backups, v4 repeated open, identities, skipped and completed rows, memo, start time OK")
