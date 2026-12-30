# Third-party notices

© 2026 @Hmmcrs. Original Blunderware code is distributed under GPL-3.0-only.
Component and trademark rights remain with their respective owners. See LICENSE and licenses/.
Binary distributions also contain the license files collected from the pinned distributions.

| Component | Terms and source |
| --- | --- |
| [Stockfish 19](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19) | GPLv3, Stockfish developers. Separate unmodified UCI process. The official archive includes AUTHORS, Copying.txt, src and scripts. [NNUE network](https://github.com/official-stockfish/networks) nn-1a298aa575a0.nnue. |
| [chess 1.11.2](https://pypi.org/project/chess/1.11.2/) via python-chess 1.999 | GPL-3.0-or-later, Niklas Fiekas and contributors. Source distribution included in the companion. |
| [Qt, PySide6 and Shiboken 6.11.1](https://doc.qt.io/qtforpython-6/) | The Qt Company and contributors. Community editions under GPLv3 for this distribution. Preserve third-party notices and LGPL alternatives where applicable. QtBase, SVG, image formats and binding sources accompany the release. See qtbase-notices.txt and qtimageformats-notices.txt. |
| CPython 3.13.7 | Python Software Foundation and contributors. See Python.txt for PSF and bundled library terms. |
| NumPy 2.5.5 | BSD-3-Clause and bundled notices for OpenBLAS, LAPACK and other components in the NumPy license tree. |
| OpenCV 5.1.0.95 | OpenCV team, Apache-2.0. The opencv-python wrapper is MIT. See LICENSE-3RD-PARTY.txt. The optional FFmpeg video DLL is excluded. |
| MSS 10.2.0 | MIT, see the MSS distribution license. |
| pywin32 311 | See win32.txt, win32com.txt and pythonwin.txt for the respective terms. |
| PyInstaller 6.16.0 | GPL-2.0 with bootloader exception and Apache-2.0 components, see its COPYING.txt. |
| NSIS 3 | [zlib/libpng and component terms](https://nsis.sourceforge.io/License). Installer only. See NSIS.txt for the compilation tool license. |

The Windows runtime may also contain Microsoft Visual C++ runtime DLLs
and Universal CRT components under Microsoft's redistribution terms.
Python's SSL support uses OpenSSL 3 (Apache-2.0). See Apache-2.0.txt.
Pillow, packaging and setuptools notices accompany their pinned distributions.
Upstream license and attribution texts apply only to the components they describe.

## Source and modifications

Obtain the matching tag and Corresponding-Source.zip together from
[the release](https://github.com/Hmmcrs/Blunderware/releases/tag/v1.0.8).
The companion includes the official engine archive, network weights, chess source,
Qt module and binding source archives. See scripts/sources.py for hashes and upstream paths.
Extract the engine archive, place the network in stockfish/src and follow the included
wiki/Compiling-from-source.md. See BUILDING.md to rebuild the application with changes.
The portable installation exposes the Qt DLLs in _internal/PySide6. Compatible replacement
libraries can be used there. Repackage with build_windows.py for the standalone edition.
