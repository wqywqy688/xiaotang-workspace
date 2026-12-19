"""All destructive cases use freshly created, disposable local files."""
from contextlib import closing
import csv
import json
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import app
import core
import safe_files as sf


def denied(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except (ValueError, OSError):
        return
    raise AssertionError(args)


def check(d):
    db = d / "日程 库.db"
    with closing(core.connect(db)) as c:
        key = core.create_task(c, dict(title="演练 80%"))
        backup = d / "归档.db"
        core.backup_db(c, backup)
        snapshot = {p:p.read_bytes() for p in (db,backup)}
        denied(core.backup_db, c, db)
        denied(core.backup_db, c, backup)
        for ext, fn in [(".json",core.export_json), (".csv",core.export_csv)]:
            result = d / ("导出 数据" + ext)
            assert fn(c, result.with_suffix("")) == 1
            if ext == ".json":
                assert json.loads(result.read_text("utf-8"))["tasks"][0]["title"] == "演练 80%"
            else:
                assert list(csv.reader(result.read_text("utf-8-sig").splitlines()))[1][1]=="演练 80%"
            disguised = d / ("旧记录"+ext)
            shutil.copyfile(backup,disguised)
            for p in [db, str(db).swapcase(), os.path.relpath(db), d/".."/d.name/db.name,
                      str(db)+"-wal", str(db)+"-journal", str(db)+"-shm", backup, disguised,
                      d, d/"other.txt", d/("missing/path"+ext), str(db)+":data"+ext]:
                denied(fn, c, p)
            assert disguised.read_bytes()==snapshot[backup]
            for link in ("hard","symbolic"):
                alias=d/(link+ext)
                try:
                    if link=="hard":
                        alias.hardlink_to(backup)
                    else:
                        alias.symlink_to(db)
                except OSError as e:
                    print(link, "not available",e.winerror)
                else:
                    denied(fn,c,alias)
                    alias.unlink()
                    print(link,ext,"blocked")
            result.write_bytes(b"old")
            denied(fn,c,result)
            target=sf.destination(c,result,ext)
            with patch.object(sf.os,"replace",side_effect=PermissionError):
                denied(fn,c,result,approved=target)
            original = Path.open
            def readonly(p,mode,*args,**kwargs):
                if mode=="xb":
                    raise PermissionError
                return original(p,mode,*args,**kwargs)
            with patch.object(Path,"open",readonly):
                denied(fn,c,result,approved=target)
            def partial(p):
                p.write_bytes(b"incomplete")
                raise OSError
            denied(sf.publish,c,result,ext,partial,approved=target)
            assert result.read_bytes()==b"old" and not list(d.glob(".xiaotang-*"))
            def concurrent(p):
                result.write_bytes(b"external edit")
            denied(sf.publish,c,result,ext,concurrent,approved=target)
            assert result.read_bytes()==b"external edit"
            ui=object.__new__(app.DirectorDeskApp)
            ui.conn=c
            with patch.object(app.messagebox,"showinfo"), patch.object(app.messagebox,"showerror") as err, \
                    patch.object(app.messagebox,"askyesno",autospec=True,side_effect=[False,True]), \
                    patch.object(app.DirectorDeskApp,"_export_path",side_effect=[None,db,result,result]):
                ui._save_copy(ext)
                ui._save_copy(ext)
                assert err.call_count==1
                ui._save_copy(ext)
                assert result.read_bytes()==b"external edit"
                ui._save_copy(ext)
                assert result.read_bytes()!=b"external edit" and err.call_count==1
        assert all(p.read_bytes()==b for p,b in snapshot.items())
        print("JSON CSV overwrite/cancel, alias, directory, extension, protected files, partial write, changed target, replace failure OK")
    for p in snapshot:
        with closing(core.connect(p)) as c:
            assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
            assert core.get_task(c,key)["title"]=="演练 80%"
    print("static bytes + reopen + business data OK")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder))
