"""Build the addon zip: python tools/package.py [TAG]

With a tag such as v1.2.0, it first checks that the tag matches the .toc version.
"""
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON = ROOT / "Dockside"


def version():
    toc = (ADDON / "Dockside.toc").read_text(encoding="utf-8")
    return re.search(r"^## Version: *(\S+)", toc, re.M).group(1)


def check_tag(tag):
    if tag != "v" + version():
        sys.exit(f"Tag {tag} doesn't match version {version()} in Dockside.toc")


def build(folder):
    folder.mkdir(exist_ok=True)
    path = folder / f"Dockside-{version()}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted(ADDON.rglob("*")):
            if file.is_file():
                z.write(file, file.relative_to(ROOT).as_posix())
        for name in ("LICENSE", "CREDITS.md"):
            z.write(ROOT / name, f"Dockside/{name}")
    return path


if __name__ == "__main__":
    if len(sys.argv) > 1:
        check_tag(sys.argv[1])
    print(build(ROOT / "dist"))
