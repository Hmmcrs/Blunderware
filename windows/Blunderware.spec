# Both Windows EXEs share one dependency analysis. The installed build loads
# from disk, while the self-contained build also embeds the Stockfish package.
from pathlib import Path

root = Path(SPECPATH).parent
art = root / 'windows'
analysis = Analysis(
    [str(root / 'chess_analyzer.py')],
    datas=[(str(root / 'assets'), 'assets')],
    hiddenimports=['PySide6.QtSvg'],
    excludes=['torch', 'scipy', 'matplotlib', 'IPython', 'pandas', 'tkinter',
              'pytest', 'torchvision', 'sympy'],
)
# No PDF import, video capture, or virtual keyboard is used by this widget app.
# Keep the release free of their optional plugin runtimes.
def required(entry):
    name = Path(entry[0]).name.lower()
    return not name.startswith(('qt6qml', 'qt6quick', 'qt6virtualkeyboard', 'qtvirtualkeyboard',
                                'qt6pdf', 'qpdf.', 'opencv_videoio_ffmpeg'))

analysis.binaries = [entry for entry in analysis.binaries if required(entry)]
analysis.datas = [entry for entry in analysis.datas if required(entry)]
pyz = PYZ(analysis.pure)
options = dict(console=False, upx=False, icon=str(art / 'Blunderware.ico'),
               version=str(art / 'version.txt'))
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name='Blunderware', **options)
folder = COLLECT(exe, analysis.binaries, analysis.datas, name='Blunderware', upx=False)

extra = []
for base in (root / 'engines' / 'stockfish', root / 'build' / 'notices'):
    for path in sorted(base.rglob('*')):
        if path.is_file():
            prefix = root if base.name == 'stockfish' else base
            extra.append((str(path.relative_to(prefix)), str(path), 'DATA'))
portable = EXE(pyz, analysis.scripts, analysis.binaries, analysis.datas, extra,
               name='BlunderwarePortable', **options)
