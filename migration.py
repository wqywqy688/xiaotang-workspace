from datetime import datetime

SCHEMA_VERSION = 4

def snapshot_before_upgrade(conn,path):
    import sqlite3
    if conn.execute("PRAGMA user_version").fetchone()[0] >= SCHEMA_VERSION:
        return
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='tasks'").fetchone():
        target = path.with_suffix(".before-p0-"+datetime.now().strftime("%Y%m%d%H%M%S%f")+".db")
        backup = sqlite3.connect(target)
        try:
            conn.backup(backup)
            if backup.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("备份校验失败，已停止升级")
        finally:
            backup.close()

def upgrade(conn):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    with conn:
        if not conn.in_transaction:conn.execute("BEGIN")
        columns = {r[1] for r in conn.execute("PRAGMA table_info(tasks)")}
        for name, spec in (("urgency_mode","TEXT NOT NULL DEFAULT 'manual'"),
                           ("minutes","INTEGER NOT NULL DEFAULT 0"),("sort_rank","INTEGER")):
            if name not in columns:
                conn.execute(f"ALTER TABLE tasks ADD COLUMN {name} {spec}")
        conn.execute("CREATE TABLE IF NOT EXISTS transitions(task_id INTEGER, previous TEXT, current TEXT, changed TEXT)")
        conn.execute("""CREATE TRIGGER IF NOT EXISTS status_log AFTER UPDATE OF status ON tasks
            WHEN OLD.status <> NEW.status BEGIN
            INSERT INTO transitions VALUES(NEW.id,OLD.status,NEW.status,datetime('now','localtime')); END""")
        if version < 4:
            before=conn.execute("SELECT count(*) FROM tasks").fetchone()[0]
            for name in ("rule_start","rule_until","weekdays","end_time","start_time","generated_to",
                         "original_plan","deleted_id","uid","completion_info"):
                if name not in columns:
                    conn.execute(f"ALTER TABLE tasks ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")
            for name in ("month_no","month_day","exception","retired","day_only"):
                if name not in columns:
                    conn.execute(f"ALTER TABLE tasks ADD COLUMN {name} INTEGER NOT NULL DEFAULT 0")
            conn.execute("UPDATE tasks SET uid=lower(hex(randomblob(16))) WHERE uid=''")
            conn.execute("UPDATE tasks SET day_only=1 WHERE repeat_template_id IS NOT NULL AND repeat_time=''")
            conn.execute("""UPDATE tasks SET start_time=coalesce(
                (SELECT value FROM settings WHERE key='start.'||tasks.id), repeat_time)""")
            conn.execute("""UPDATE tasks SET rule_start=substr(created_at,1,10),
                generated_to=coalesce((SELECT date(value,'-1 day') FROM settings WHERE key='resume.'||tasks.id),'')
                WHERE repeat_rule!=''""")
            conn.execute("""CREATE TABLE trash(token TEXT PRIMARY KEY, task_id INTEGER, title TEXT,
                type TEXT, kind TEXT, deleted_at TEXT, payload TEXT)""")
            conn.execute("CREATE INDEX idx_trash_tasks ON tasks(deleted_id)")
            conn.execute("CREATE INDEX idx_done ON tasks(status,completed_at DESC)")
            conn.execute("CREATE UNIQUE INDEX idx_uid ON tasks(uid) WHERE uid!=''")
            conn.execute("""CREATE TRIGGER assign_uid AFTER INSERT ON tasks WHEN NEW.uid=''
                BEGIN UPDATE tasks SET uid=lower(hex(randomblob(16))) WHERE id=NEW.id; END""")
            conn.execute("""CREATE VIEW active_tasks AS SELECT * FROM tasks AS t
                WHERE deleted_id='' AND retired=0 AND
                (repeat_template_id IS NULL OR status IN ('已完成','已归档') OR NOT EXISTS
                 (SELECT 1 FROM tasks r WHERE r.id=t.repeat_template_id AND r.status='已暂停'
                  AND t.occurrence_date>=date('now','localtime')))""")
            if before!=conn.execute("SELECT count(*) FROM tasks").fetchone()[0] or conn.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise ValueError("升级校验失败，已回滚")
        if version < SCHEMA_VERSION:
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
