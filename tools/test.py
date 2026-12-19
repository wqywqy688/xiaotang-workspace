"""Run standalone regression scripts on Windows with one temporary profile each."""
from pathlib import Path
import os
import sys
import subprocess
import tempfile

base=Path(__file__).resolve().parents[1]
if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
    raise SystemExit("Assertions must be enabled.")
tests=sorted(base.glob("test_*.py"))
failures=[]
for test in tests:
    print(test.name,flush=True)
    with tempfile.TemporaryDirectory() as td:
        env=dict(os.environ,XIAOTANG_DATA_DIR=td,PYTHONUTF8="1")
        if subprocess.run([sys.executable,"-B",str(test)],cwd=base,env=env).returncode:
            failures.append(test.name)
print("Passed",len(tests)-len(failures),"of",len(tests))
if failures:raise SystemExit(", ".join(failures))
