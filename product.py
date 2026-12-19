"""The only public version and repository configuration."""
from pathlib import Path
import re

VERSION = "v1.0.0-beta.1"
NAME = "Xiaotang Workspace"
REPOSITORY = "xiaotang-workspace"
GITHUB_OWNER = ""  # Set only after the maintainer confirms the actual owner.
ROOT = Path(__file__).resolve().parent
DOCUMENTS = {"changes": "CHANGELOG.md", "license": "LICENSE", "third": "THIRD_PARTY_NOTICES.md"}


def url(key):
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", GITHUB_OWNER):
        return None
    paths = {"home": "", "issues": "/issues", "releases": "/releases"}
    paths.update({k:"/blob/main/"+v for k,v in DOCUMENTS.items()})
    return f"https://github.com/{GITHUB_OWNER}/{REPOSITORY}" + paths[key]
