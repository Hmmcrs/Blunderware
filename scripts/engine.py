"""Stage only the digest-pinned official Windows distribution."""
import argparse
from hashlib import file_digest
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlretrieve
import zipfile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-windows-x86-64-universal.zip"
PIN = "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"


def check(path, expected):
    with path.open('rb') as stream:
        if file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Unexpected digest for {path.name}")


def install(archive):
    check(archive, PIN)
    folder = ROOT / "engines"
    target = folder / "stockfish"
    if target.exists():
        raise FileExistsError("Keep any custom engine elsewhere. Use a fresh checkout.")
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        with zipfile.ZipFile(archive) as source:
            source.extractall(temp)
        shutil.move(Path(temp) / "stockfish", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        path = args.archive or Path(work) / "stockfish.zip"
        if not args.archive:
            urlretrieve(URL, path)
        install(path)
