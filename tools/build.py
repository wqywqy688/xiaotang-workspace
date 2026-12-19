"""Build an unsigned, non-elevated Windows folder. No publishing or signing."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import product

ART = {"app.ico","app.png","blossom.png","memo.png","maple.jpg","stand.png","branch.png","agenda_blossom.png"}
DOCS = ("LICENSE","NOTICE","CHANGELOG.md","THIRD_PARTY_NOTICES.md","WINDOWS_SECURITY.md","SECURITY.md","PRIVACY.md","使用说明.txt")
NAME = product.REPOSITORY+"-"+product.VERSION+"-windows-x64"
EXE = "XiaotangWorkspace"


def version_resource():
    version=product.VERSION
    base,beta=version.removeprefix("v").split("-beta.")
    quad=tuple(map(int,base.split('.')+[beta]))
    values={"CompanyName":"QY","FileDescription":"小棠工作台 · "+product.NAME,
            "FileVersion":version,"ProductName":product.NAME,"ProductVersion":version,
            "InternalName":EXE,"OriginalFilename":EXE+".exe","LegalCopyright":"Copyright © 2026 QY"}
    rows=",\n".join(f"StringStruct({k!r},{v!r})" for k,v in values.items())
    return f"""VSVersionInfo(ffi=FixedFileInfo(filevers={quad},prodvers={quad},
      mask=0x3f,flags=2,OS=0x40004,fileType=1,subtype=0,date=(0,0)),
      kids=[StringFileInfo([StringTable('080404B0',[{rows}])]),
            VarFileInfo([VarStruct('Translation',[2052,1200])])])"""


def build():
    if sys.platform!="win32" or sys.version_info[:2]!=(3,13) or sys.maxsize<2**32:
        raise SystemExit("Use 64-bit Python 3.13 on Windows.")
    if {p.name for p in (ROOT/'assets').iterdir()}!=ART:
        raise SystemExit("Unexpected or missing artwork in assets.")
    output=ROOT/"dist"
    output.mkdir(exist_ok=True)
    folder=output/NAME
    archive=output/(NAME+".zip")
    if folder.exists() or archive.exists():
        raise FileExistsError("Use a fresh build directory. Keep existing releases separate.")
    with tempfile.TemporaryDirectory(prefix="xt-build-") as temp:
        staging=Path(temp)
        version=staging/"version.txt"
        version.write_text(version_resource(),encoding="utf-8")
        cmd=[sys.executable,"-m","PyInstaller","--clean","--onedir","--windowed","--noupx",
             "--name",EXE,"--version-file",str(version),"--icon","assets/app.ico",
             "--add-data","assets;assets","--specpath",temp,"--distpath",str(staging/"out"),
             "--workpath",str(staging/"build")]
        cmd[cmd.index("assets;assets")]=str(ROOT/"assets")+";assets"
        cmd[cmd.index("assets/app.ico")]=str(ROOT/"assets"/"app.ico")
        for dep in ("pypdf","pytest","pip","setuptools","wheel","PyInstaller"):
            cmd.extend(["--exclude-module",dep])
        subprocess.run(cmd+[str(ROOT/"app.py")],cwd=ROOT,check=True,
                       env=dict(os.environ,PYINSTALLER_CONFIG_DIR=str(staging/"cache")))
        app=staging/"out"/EXE
        # Windows 10 and 11 supply the Universal CRT. Do not redistribute OS copies.
        def ignore(path,files):
            return [name for name in files if (Path(path).name=="_tk_data" and name=="images") or
                    name.lower().startswith("api-ms-win-") or
                    name.lower()=="ucrtbase.dll" or Path(name).suffix.lower() in
                    {".pfb",".ttf",".otf",".afm"}]
        shutil.copytree(app,folder,ignore=ignore)
    for name in DOCS:
        shutil.copyfile(ROOT/name,folder/name)
    for name in (*product.DOCUMENTS.values(),"NOTICE"):
        shutil.copyfile(ROOT/name,folder/"_internal"/name)
    for path in (ROOT/"licenses").glob("*.txt"):
        (folder/"licenses").mkdir(exist_ok=True)
        shutil.copyfile(path,folder/"licenses"/path.name)
    files=sorted(f for f in folder.rglob("*") if f.is_file())
    for path in files:
        if path.suffix.lower() in {".db",".sqlite",".log",".bak",".key",".grant",".pfx",".xtpet"} or path.name.endswith(".local.json"):
            raise ValueError("Unexpected runtime data")
    with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in files:
            z.write(path,path.relative_to(output))
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError("CRC error")
    checks=output/(NAME+".sha256")
    checks.write_text("".join(hashlib.sha256(path.read_bytes()).hexdigest()+"  "+
                      path.relative_to(output).as_posix()+"\n" for path in (archive,folder/(EXE+".exe"))),encoding="ascii")
    print(archive.name,len(files),"files")


if __name__=="__main__":
    build()
