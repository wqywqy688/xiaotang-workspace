"""Install the hashed build backend before building the lunar source package."""
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
lock = root / "requirements-win.lock"


def install(path):
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                    "--index-url", "https://pypi.org/simple", "--require-hashes",
                    "--no-build-isolation", "-r", str(path)], check=True, cwd=root)


if __name__ == "__main__":
    if sys.prefix == sys.base_prefix:
        sys.exit("Please create and use a virtual environment first.")
    backend = {"packaging", "setuptools", "wheel"}
    rows = [s for s in lock.read_text("ascii").splitlines() if s.split("==")[0] in backend]
    if len(rows) != len(backend):
        sys.exit("Missing build backend pins.")
    with tempfile.TemporaryDirectory() as folder:
        subset = Path(folder) / "backend.txt"
        subset.write_text("\n".join(rows) + "\n", encoding="ascii")
        install(subset)
    install(lock)
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
