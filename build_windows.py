"""Build a clean Windows x64 release with the included Stockfish distribution."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parent
RELEASE = ROOT / 'Blunderware-Windows-x64.zip'
ENGINE = Path('engines/stockfish/stockfish-windows-x86-64-universal.exe')
SOURCE = ('chess_analyzer.py', 'client_ui.py', 'hotkey.py', 'mirror_board.py',
          'move_arrows.py', 'move_ratings.py', 'tracking.py', 'square_tracking.py', 'visual_theme.py',
          'requirements.txt', 'run.bat', 'build_windows.py')


WINDOWS = ROOT / 'windows'
OUTPUT = ROOT / 'release'
NOTICES = ROOT / 'build/notices'


def stage_notices():
    packages = Path(sys.prefix) / 'Lib/site-packages'
    target = NOTICES / 'licenses'
    target.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / 'licenses', target, dirs_exist_ok=True)
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md', 'requirements.lock'):
        shutil.copy2(ROOT / name, target)
    for name in ('win32', 'win32com', 'pythonwin'):
        shutil.copy2(packages / name / 'license.txt', target / (name + '.txt'))
    for name in ('chess', 'python_chess', 'numpy', 'opencv_python', 'mss', 'pyinstaller',
                 'pyside6_essentials', 'shiboken6', 'pillow', 'setuptools', 'packaging'):
        for dist in packages.glob(name + '-*.dist-info'):
            for path in [*dist.glob('LICENSE*'), *dist.glob('COPYING*')]:
                files = path.rglob('*') if path.is_dir() else [path]
                for file in files:
                    if file.is_file() and 'Commercial' not in file.name:
                        destination = target / file.relative_to(packages)
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(file, destination)
    license_file = Path(sys.base_prefix) / 'LICENSE.txt'
    if license_file.is_file():
        shutil.copy2(license_file, target / 'Python.txt')


def check_engine(exe):
    with tempfile.TemporaryDirectory() as test:
        subprocess.run([exe, '--check-engine'], cwd=test, check=True, timeout=120,
                       env={**os.environ, 'LOCALAPPDATA': test, 'QT_QPA_PLATFORM': 'offscreen'})


def make_setup(app, files):
    compiler = shutil.which('makensis.exe')
    if not compiler:
        cache = Path(os.environ['LOCALAPPDATA']) / 'electron-builder/Cache/nsis'
        compiler = next(iter(sorted(cache.glob('nsis-*/makensis.exe'), reverse=True)), None)
    if not compiler:
        raise FileNotFoundError('Add NSIS 3 makensis.exe to PATH to build Setup.')
    # Enumerate owned files. Leave settings and any user-created files alone.
    manifest = app.parent / 'uninstall.nsh'
    entries = [f'Delete "$INSTDIR\\{file.relative_to(app)}"' for file in files]
    folders = [p for p in app.rglob('*') if p.is_dir()]
    for path in sorted(folders, key=lambda p: len(p.parts), reverse=True):
        entries.append(f'RMDir "$INSTDIR\\{path.relative_to(app)}"')
    manifest.write_text('\n'.join(entries), encoding='utf-8-sig')
    kb = sum(p.stat().st_size for p in files) // 1024
    setup = OUTPUT / 'Blunderware-Setup.exe'
    subprocess.run([compiler, '/V3', f'/DPAYLOAD={app}', f'/DOUTPUT={setup}',
                    f'/DMANIFEST={manifest}', f'/DSIZE_KB={kb}', 'Setup.nsi'],
                   cwd=WINDOWS, check=True)


def package(dist):
    OUTPUT.mkdir(exist_ok=True)
    app = dist / 'Blunderware'
    shutil.copytree(ROOT / ENGINE.parent, app / ENGINE.parent, dirs_exist_ok=True)
    shutil.copytree(NOTICES / 'licenses', app / 'licenses', dirs_exist_ok=True)
    shutil.copy2(ROOT / 'README.md', app)
    shutil.copy2(ROOT / 'docs/desktop.md', app)
    source = app / 'source'
    source.mkdir(exist_ok=True)
    for file in SOURCE:
        shutil.copy2(ROOT / file, source)
    shutil.copytree(WINDOWS, source / 'windows', dirs_exist_ok=True)
    for name in ('assets', 'licenses', 'scripts'):
        shutil.copytree(ROOT / name, source / name, ignore=shutil.ignore_patterns('__pycache__'))
    for name in ('requirements.lock', 'THIRD_PARTY_NOTICES.md', 'LICENSE', 'README.md', 'BUILDING.md'):
        shutil.copy2(ROOT / name, source)
    (source / 'docs').mkdir()
    shutil.copy2(ROOT / 'docs/desktop.md', source / 'docs')
    # Take the manifest before the folder self-test writes its log.
    files = sorted(p for p in app.rglob('*') if p.is_file() and p.name != 'analyzer.log')
    make_setup(app, files)
    standalone = dist / 'BlunderwarePortable.exe'
    check_engine(standalone)
    shutil.copy2(standalone, OUTPUT / 'Blunderware.exe')
    check_engine(app / 'Blunderware.exe')
    with zipfile.ZipFile(RELEASE, 'w', zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for path in files:
            archive.write(path, path.relative_to(dist))
    print(OUTPUT, RELEASE)


def main():
    if not (ROOT / ENGINE).is_file():
        raise FileNotFoundError(ROOT / ENGINE)
    from scripts.engine import check
    check(ROOT / ENGINE, '45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0')
    stage_notices()
    with tempfile.TemporaryDirectory() as work:
        stage = Path(work)
        dist = stage / 'dist'
        subprocess.run([sys.executable, '-m', 'PyInstaller', '--workpath', stage / 'work',
                        '--distpath', dist, WINDOWS / 'Blunderware.spec'], cwd=ROOT, check=True)
        package(dist)


if __name__ == '__main__':
    main()
