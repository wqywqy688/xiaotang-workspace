"""Validated, same-directory publication of application exports and snapshots."""
import os
import stat
from uuid import uuid4
from dataclasses import dataclass
from pathlib import Path

PROTECTED = "所选位置是数据文件、备份或链接。为保护你的事项记录，请另选文件名。"
FAILED = "保存失败。请检查目录写入权限、剩余空间，或关闭正在使用该文件的程序。"


@dataclass(frozen=True)
class Target:
    path: Path
    identity: tuple | None


def _inspect(conn, path, extension):
    # Reject device paths, alternate streams and Windows normalization surprises.
    if (not path.name or str(path).startswith(("\\\\?\\", "\\\\.\\"))
            or any(p.endswith((" ", ".")) and p != ".." or ":" in p or
                   (hasattr(os.path, "isreserved") and os.path.isreserved(p))
                   for p in path.parts[bool(path.anchor):])):
        raise ValueError("文件名无效，请选择普通文件。")
    if path.is_symlink() or path.is_junction():
        raise ValueError(PROTECTED)
    if path.is_dir():
        raise ValueError("请选择文件名，不能直接写入文件夹。")
    parent = path.parent.resolve(strict=True)
    path = parent / path.name
    if extension in (".png", ".pdf") and path.is_relative_to(Path(__file__).resolve().parent / "assets"):
        raise ValueError("请勿覆盖程序素材，请另选导出文件夹。")
    for _, _, name in conn.execute("PRAGMA database_list"):
        if name:
            db = str(Path(name).resolve()).casefold()
            if str(path).casefold() in (db, db+"-wal", db+"-shm", db+"-journal"):
                raise ValueError(PROTECTED)
    if any(s.lower().split("-")[0] in {".db", ".sqlite", ".sqlite3", ".db3", ".bak", ".backup"}
           for s in path.suffixes) and extension != ".db":
        raise ValueError(PROTECTED)
    if not path.suffix:
        if path.exists():
            raise ValueError("已有同名文件，请明确填写扩展名。")
        return _inspect(conn, path.with_suffix(extension), extension)
    if path.suffix.casefold() != extension:
        raise ValueError(f"请使用 {extension} 文件名，或省略扩展名。")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return Target(path, None)
    if extension == ".db":
        raise ValueError("为保留已有数据库及备份，请为新备份另取文件名。")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or getattr(info, "st_file_attributes", 0) & 1024:
        raise ValueError(PROTECTED)
    with path.open("rb") as stream:
        head = stream.read(100)
    # Binary exports must match their actual file signatures. Never grant an
    # overwrite merely because a selected path happens to end in .png or .pdf.
    signatures = {".png": b"\x89PNG\r\n\x1a\n", ".pdf": b"%PDF-"}
    binary = extension in signatures
    if binary and (not head.startswith(signatures[extension]) or
                   info.st_mode & stat.S_IWRITE == 0):
        raise ValueError(PROTECTED)
    if (head.startswith((b"SQLite format 3\0", b"\x37\x7f\x06\x82", b"\x37\x7f\x06\x83",
                         b"\xd9\xd5\x05\xf9\x20\xa1\x63\xd7"))
            or (not binary and b"\0" in head)
            or any(Path(str(path)+s).exists() for s in ("-wal","-shm","-journal"))):
        raise ValueError(PROTECTED)
    return Target(path, (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns))


def destination(conn, path, extension):
    try:
        return _inspect(conn, Path(path), extension)
    except (OSError, RuntimeError) as exc:
        raise ValueError("无法安全访问所选位置，请检查路径和文件夹权限。") from exc


def publish(conn, path, extension, write, *, approved=None):
    """An existing file must be the exact version confirmed in the UI."""
    target = destination(conn, path, extension)
    if (approved is not None or target.identity is not None) and target != approved:
        raise ValueError("文件已存在或发生变化，请重新选择并确认覆盖。")
    # On Windows tempfile can retry a permission denial as a name collision.
    # One exclusive create makes ACL errors immediate and never reuses a file.
    temp = target.path.parent / f".xiaotang-{uuid4().hex}.tmp"
    with temp.open("xb"):
        pass
    try:
        result = write(temp)
        with temp.open("rb+") as handle:
            os.fsync(handle.fileno())
        if destination(conn, target.path, extension) != target:
            raise ValueError("目标文件已变化，已取消保存。请重新选择文件。")
        if target.identity is not None:
            os.replace(temp, target.path)
        elif os.name == "nt":
            os.rename(temp, target.path)  # Windows refuses an intervening file.
        else:
            os.link(temp, target.path)
        return result
    finally:
        temp.unlink(missing_ok=True)
