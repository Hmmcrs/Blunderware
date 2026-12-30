"""Validate packaged assets, write SHA256SUMS and record package sizes."""
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "release"
VERSION = re.search(r"'ProductVersion',\s*'([^']+)'", (ROOT / "windows/version.txt").read_text())[1]
FILES = ("Blunderware-Setup.exe", "Blunderware.exe", "Blunderware-Windows-x64.zip")


def validate():
    if len(sys.argv) > 1 and sys.argv[1] != "v" + VERSION:
        raise ValueError("Wrong release tag")
    for path, text in [("windows/Setup.nsi", f'!define VERSION "{VERSION}"'),
                       ("CHANGELOG.md", f"## {VERSION}")]:
        if text not in (ROOT / path).read_text(encoding="utf-8"):
            raise ValueError(path)
    shutil.copyfile(ROOT / FILES[-1], OUT / FILES[-1])
    with zipfile.ZipFile(OUT / FILES[-1]) as archive:
        if archive.testzip():
            raise ValueError("ZIP integrity failure")
        for entry in ("licenses/NSIS.txt", "licenses/LGPL-3.0.txt", "licenses/qtbase-notices.txt",
                      "Blunderware.exe", "licenses/LICENSE", "licenses/THIRD_PARTY_NOTICES.md",
                      "engines/stockfish/src/Makefile", "engines/stockfish/Copying.txt",
                      "_internal/assets/ui/panel.qss", "source/chess_analyzer.py"):
            archive.getinfo("Blunderware/" + entry)
        for entry in archive.namelist():
            if Path(entry).name.lower() in {"config.json", "analyzer.log", "last_failure.png", "last_failure.json"}:
                raise ValueError(entry)
    sums = []
    data = {}
    for name in FILES:
        path = OUT / name
        with path.open("rb") as stream:
            sha = file_digest(stream, "sha256").hexdigest()
        sums.append(f"{sha}  {name}\n")
        data[name] = dict(sha=sha, size=path.stat().st_size)
    (OUT / "SHA256SUMS.txt").write_text("".join(sums), encoding="ascii", newline="\n")
    (OUT / "packages.json").write_text(
        json.dumps(dict(version=VERSION, files=data), indent=2) + "\n", encoding="ascii")
    print("".join(sums))


if __name__ == "__main__":
    validate()
