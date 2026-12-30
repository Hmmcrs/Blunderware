"""Gather pinned corresponding source material beside the tagged source."""
import argparse
from hashlib import file_digest
from pathlib import Path
import tempfile
from urllib.request import urlretrieve
import zipfile

from engine import check, URL, ROOT

PINS = {
    "chess-1.11.2.tar.gz": "a8b43e5678fdb3000695bdaa573117ad683761e5ca38e591c4826eba6d25bb39",
    "nn-1a298aa575a0.nnue": "1a298aa575a085434d29027978dc36867fe9c5bcea9376654b7a8eba1e52dfc2",
    "pyside-setup-everywhere-src-6.11.1.tar.xz": "6ffd9835bb0dd2c56f061d62f1616bb1707cfc0202b80e3165d6be087f3965e2",
    "qtbase-everywhere-src-6.11.1.tar.xz": "d9594a31228aa23ad6b531719a29b45f0f3989fe6c136d45767ea179f233c1ac",
    "qtimageformats-everywhere-src-6.11.1.tar.xz": "b2bf6c6845ac175ed7f819145483ba4676f617aaa6a5012c8efee63c8bbac413",
    "qtsvg-everywhere-src-6.11.1.tar.xz": "7f3cf02f4824bf03c2c5859ea6db173bf1482a1daf24e6cdf7bc78cfa26a8a94",
    "stockfish-windows-x86-64-universal.zip": "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"
}

def upstream(name):
    if name.startswith('stockfish'):
        return URL
    if name.endswith('.nnue'):
        return "https://media.githubusercontent.com/media/official-stockfish/networks/master/" + name
    if name.startswith('chess-'):
        return "https://files.pythonhosted.org/packages/source/c/chess/" + name
    if name.startswith('pyside'):
        return "https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.11.1-src/" + name
    return "https://download.qt.io/official_releases/qt/6.11/6.11.1/submodules/" + name


def build(cache):
    cache.mkdir(parents=True, exist_ok=True)
    output = ROOT / 'release/Corresponding-Source.zip'
    with zipfile.ZipFile(output, 'w') as bundle:
        for name, pin in PINS.items():
            src = cache / name
            if not src.is_file():
                urlretrieve(upstream(name), src)
            check(src, pin)
            bundle.write(src, name)
        for doc in ('LICENSE', 'THIRD_PARTY_NOTICES.md', 'BUILDING.md'):
            bundle.write(ROOT / doc, doc)
    sums = output.with_name('SHA256SUMS.txt')
    lines = [line for line in sums.read_text().splitlines() if not line.endswith(output.name)]
    with output.open('rb') as stream:
        lines.append(file_digest(stream, "sha256").hexdigest() + "  " + output.name)
    sums.write_text("\n".join(lines)+"\n", encoding="ascii", newline="\n")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        build(args.cache or Path(work))
