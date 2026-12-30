"""Blunderware desktop controls."""
import math
import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget,
    QScrollArea)

UI = Path(__file__).resolve().parent / 'assets' / 'ui'


class Masthead(QWidget):
    """Animate only the sky and highlights over a cached pixel-art scene."""
    PERIOD = 160
    FRAME_MS = 50

    def __init__(self):
        super().__init__()
        self.setFixedHeight(112)
        self.knight = QPixmap(str(UI / 'tray.svg'))
        self.sky = None
        self.frame = 0
        self.animation = QTimer(self)
        self.animation.timeout.connect(self.advance)

    def showEvent(self, event):
        super().showEvent(event)
        self.animation.start(self.FRAME_MS)

    def hideEvent(self, event):
        self.animation.stop()
        super().hideEvent(event)

    def advance(self):
        self.frame = (self.frame + 1) % self.PERIOD
        self.update()

    def background(self):
        sky = QPixmap(self.size())
        p = QPainter(sky)
        w = self.width()
        for y, color in [(0,'#10173e'), (36,'#171f52'), (54,'#222e70'),
                         (68,'#30408a'), (78,'#5364b4'), (86,'#9886c8')]:
            p.fillRect(0, y, w, 112-y, QColor(color))
        # Anchor the stars to the right edge so resizing doesn't shuffle them.
        for i in range(w//7):
            x = w - i*7 - 3
            y = (i*37 + i*i*11 + 5) % 73
            if 14 < x < 280 and 15 < y < 82:
                continue
            p.fillRect(x, y, 2, 2, QColor('#7182c9'))

        # Distant hills, then a foreshortened chessboard.
        for x in range(0, w, 4):
            ridge = max(0, 30-abs(w-28-x)//2, 22-abs(w-184-x)//3,
                        14-abs(w-224-x)//2, 10-abs(w-334-x)//4)
            y = 90 - (ridge//3)*3
            p.fillRect(x, y, 4, 94-y, QColor('#21285f'))
        p.fillRect(0, 92, w, 20, QColor('#101639'))
        for y in range(92, 110):
            step = 18 + (y-92)*.55
            row = int(y >= 95) + int(y >= 101)
            center = w-95
            for col in range(-2*int(w/(2*step))-2-(row%2), 8, 2):
                left = center + round(col*step)
                p.fillRect(left, y, round((col+1)*step)-round(col*step), 1, QColor('#414c91'))
        p.fillRect(0, 110, w, 2, QColor('#ffd383'))
        p.drawPixmap(w-128, 5, self.knight)
        font = QFont('Times New Roman', 12, QFont.Weight.Bold)
        font.setPixelSize(47)
        font.setItalic(True)
        p.setFont(font)
        p.setPen(QColor('#0a1032'))
        p.drawText(24, 53, 'Blunderware')
        p.setPen(QColor('#fff2c6'))
        p.drawText(22, 50, 'Blunderware')
        font = QFont('Consolas', 10, QFont.Weight.Bold)
        font.setPixelSize(13)
        p.setFont(font)
        p.setPen(QColor('#e1e6ff'))
        prefix, crossed = 'C H E S S   ', 'C H E A T   E N G I N E'
        metrics = p.fontMetrics()
        left = 26 + metrics.horizontalAdvance(prefix)
        width = metrics.horizontalAdvance(crossed)
        p.drawText(26, 66, prefix)
        p.drawText(left, 66, crossed)
        strike = 66 - metrics.strikeOutPos()
        p.setPen(QColor('#ff796e'))
        p.drawLine(left-4, strike+1, left+width+4, strike-2)

        # Center the handwritten correction under just the crossed-out words.
        correction = QFont('Segoe Print', 10, QFont.Weight.Bold)
        correction.setPixelSize(16)
        p.setFont(correction)
        x = left + (width-p.fontMetrics().horizontalAdvance('Analyzer'))//2
        p.setPen(QColor('#10173e'))
        p.drawText(x+1, 86, 'Analyzer')
        p.setPen(QColor('#ffde98'))
        p.drawText(x, 85, 'Analyzer')
        p.end()
        return sky

    @staticmethod
    def sparkle(p, x, y, brightness):
        radius = round(4*brightness)
        glow = QColor(202, 221, 255, round(215*brightness))
        p.fillRect(x-radius, y, 2+2*radius, 2, glow)
        p.fillRect(x, y-radius, 2, 2+2*radius, glow)
        p.fillRect(x, y, 2, 2, QColor(255, 253, 229, round(255*brightness)))

    def paintEvent(self, event):
        if self.sky is None or self.sky.size() != self.size():
            self.sky = self.background()
        p = QPainter(self)
        p.drawPixmap(0, 0, self.sky)
        w = self.width()
        t = self.frame / self.PERIOD
        # Stars have different phases, all completing whole cycles per loop.
        for i, (x, y) in enumerate(((33, 7), (123, 10), (225, 7), (10, 62),
                                    (w-209, 29), (w-131, 12), (w-20, 38))):
            wave = math.sin(math.tau * ((2+i%3)*t + i*.27))
            self.sparkle(p, x, y, .15+.85*((wave+1)/2)**2)

        # A short, tapered meteor disappears behind the moon.
        moon = w-173
        if 28 <= self.frame < 47:
            start = max(284, moon-99)
            for i in range(24, -1, -1):
                progress = (self.frame-28-i/4)/12
                if 0 <= progress <= 1:
                    x = round(start+(moon-start)*progress)
                    y = round(3+31*progress)
                    p.fillRect(x, y, 2, 1+(i<12), QColor(255, 228, 166, 255-10*i))
                    if i == 0:
                        self.sparkle(p, x, y, .85)
        for y in range(-10, 11):
            half = round((105-y*y)**.5)*2
            p.fillRect(moon-half, 34+2*y, 2*half, 2, QColor('#ffde98'))
        # Clouds fade on either side of the moon before they wrap around.
        for y, length, offset in ((40, 20, .39), (44, 34, .55), (48, 28, .71),
                                  (52, 20, .15), (44, 18, .04), (48, 24, .21)):
            phase = (t+offset) % 1
            x = moon+round(80*phase)-40-length//2
            alpha = round(240*min(1, phase*5, (1-phase)*5))
            p.fillRect(x, y, length, 2, QColor(242, 179, 121, alpha))
        if 93 <= self.frame <= 109:
            self.sparkle(p, w-95, 14, 1-abs(self.frame-101)/8)
        p.end()


def label(text, name=None):
    item = QLabel(text)
    if name:
        item.setObjectName(name)
    return item


def heading(title, icon):
    row = QHBoxLayout()
    row.setSpacing(9)
    image = QLabel()
    image.setPixmap(QPixmap(str(UI / icon)))
    row.addWidget(image)
    row.addWidget(label(title, 'section'))
    rule = QFrame()
    rule.setObjectName('rule')
    rule.setFixedHeight(2)
    row.addWidget(rule, 1)
    return row


def field(grid, row, col, title, widget, tip):
    caption = label(title)
    caption.setMinimumWidth(84)
    caption.setBuddy(widget)
    widget.setToolTip(tip)
    widget.setAccessibleName(title)
    grid.addWidget(caption, row, col)
    grid.addWidget(widget, row, col+1)


def settings_grid():
    grid = QGridLayout()
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(10)
    grid.setColumnStretch(1, 1)
    grid.setColumnStretch(4, 1)
    grid.setColumnMinimumWidth(2, 6)
    return grid


def apply_theme(panel):
    style = (UI/'panel.qss').read_text(encoding='utf-8-sig')
    if panel.cfg.get('theme') == 'Midnight':
        style += '\n' + (UI/'midnight.qss').read_text(encoding='utf-8-sig')
    panel.setStyleSheet(style.replace('__UI__', UI.as_posix()))


def build_control_panel(panel):
    cfg = panel.cfg
    if os.name == 'nt' and not QFontDatabase.families():
        fonts = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        for filename in ('segoeui.ttf','segoeuib.ttf','seguisb.ttf','consola.ttf',
                         'consolab.ttf','times.ttf','timesbi.ttf','segoeprb.ttf'):
            QFontDatabase.addApplicationFont(str(fonts/filename))
    panel.setWindowTitle('Blunderware')
    panel.setMinimumSize(500, 450)
    apply_theme(panel)

    shell = QWidget()
    shell.setObjectName('shell')
    stack = QVBoxLayout(shell)
    stack.setContentsMargins(0, 0, 0, 0)
    stack.setSpacing(0)
    stack.addWidget(Masthead())

    settings = QWidget()
    settings.setObjectName('settings')
    body = QVBoxLayout(settings)
    body.setContentsMargins(22, 15, 22, 19)
    body.setSpacing(12)
    engine_heading = heading('Engine', 'chip.svg')
    panel.midnight = QCheckBox('Midnight theme')
    panel.midnight.setChecked(cfg.get('theme') == 'Midnight')
    panel.midnight.setToolTip('Use dark colors for the controls and separate analysis board.')
    engine_heading.addWidget(panel.midnight)
    body.addLayout(engine_heading)
    engine = QHBoxLayout()
    engine.setSpacing(10)
    panel.engine_label = label('', 'filename')
    panel.engine_label.setWordWrap(True)
    panel.engine_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    engine.addWidget(panel.engine_label, 1)
    panel.use_bundled = QPushButton('Use bundled')
    panel.use_bundled.setToolTip('Return to the included Stockfish 19 engine')
    panel.use_bundled.clicked.connect(lambda: panel.set_engine(''))
    engine.addWidget(panel.use_bundled)
    pick = QPushButton('Browse…')
    pick.clicked.connect(panel.choose_engine)
    engine.addWidget(pick)
    body.addLayout(engine)

    grid = settings_grid()
    panel.depth = QSpinBox()
    panel.depth.setRange(1, 40)
    panel.depth.setValue(cfg['depth'])
    panel.cpu_threads = QSpinBox()
    panel.cpu_threads.setRange(1, os.cpu_count() or 1)
    panel.cpu_threads.setValue(int(cfg.get('engine_threads', 4)))
    panel.think_time = QDoubleSpinBox()
    panel.think_time.setRange(.05, 30)
    panel.think_time.setSingleStep(.05)
    panel.think_time.setValue(float(cfg.get('think_time', 2.5)))
    panel.think_time.setSuffix(' s')
    panel.mpv = QSpinBox()
    panel.mpv.setRange(1, 5)
    panel.mpv.setValue(cfg['multipv'])
    field(grid, 0, 0, 'Search depth', panel.depth, 'Maximum search depth in half-moves.')
    field(grid, 0, 3, 'CPU threads', panel.cpu_threads, 'Threads available to Stockfish.')
    field(grid, 1, 0, 'Thinking time', panel.think_time, 'Time limit per position.')
    field(grid, 1, 3, 'Suggestions', panel.mpv, 'Show up to five candidate moves.')
    body.addLayout(grid)

    body.addSpacing(1)
    body.addLayout(heading('Board', 'board.svg'))
    grid = settings_grid()
    panel.orientation = QComboBox()
    panel.orientation.addItems(['Automatic', 'White', 'Black'])
    panel.orientation.setCurrentText(cfg['orientation'])
    panel.opacity = QDoubleSpinBox()
    panel.opacity.setRange(.15, 1)
    panel.opacity.setSingleStep(.05)
    panel.opacity.setValue(cfg['opacity'])
    field(grid, 0, 0, 'Orientation', panel.orientation, 'Color at the bottom of the board.')
    field(grid, 0, 3, 'Arrow opacity', panel.opacity, 'Set arrow opacity from 0.15 to 1.00.')
    body.addLayout(grid)

    checks = QHBoxLayout()
    panel.arrows = QCheckBox('Arrows')
    panel.arrows.setChecked(cfg['show_arrows'])
    panel.evals = QCheckBox('Evaluations')
    panel.evals.setChecked(cfg['show_evaluations'])
    panel.ratings = QCheckBox('Move badges')
    panel.ratings.setChecked(cfg.get('show_ratings', True))
    panel.ratings.setToolTip('Local estimates for the last move in bot practice or review.')
    for widget in (panel.arrows, panel.evals, panel.ratings):
        checks.addWidget(widget, 1)
    body.addLayout(checks)

    separate = QHBoxLayout()
    panel.separate_view = QCheckBox('Separate analysis board')
    panel.separate_view.setChecked(bool(cfg.get('separate_board', False)))
    panel.separate_view.setToolTip('Move the analysis from the browser overlay to a separate window.')
    separate.addWidget(panel.separate_view, 1)
    open_board = QPushButton('Open board')
    open_board.clicked.connect(panel.open_analysis_board)
    separate.addWidget(open_board)
    body.addLayout(separate)

    recovery = QHBoxLayout()
    recovery.setSpacing(10)
    recovery.addWidget(label('Side to move for recovery'))
    panel.recovery_turn = QComboBox()
    panel.recovery_turn.addItems(['Automatic', 'White', 'Black'])
    panel.recovery_turn.setAccessibleName('Side to move for recovery')
    panel.recovery_turn.setToolTip('If recognition loses track, choose the side to move and click Recalibrate.')
    recovery.addWidget(panel.recovery_turn, 1)
    repair = QPushButton('Recalibrate')
    repair.clicked.connect(panel.recalibrate)
    recovery.addWidget(repair)
    for button in (repair, open_board, pick):
        button.setMinimumWidth(98)
    body.addLayout(recovery)
    body.addStretch(1)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(settings)
    stack.addWidget(scroll, 1)

    console = QFrame()
    console.setObjectName('console')
    strip = QHBoxLayout(console)
    strip.setContentsMargins(22, 12, 20, 12)
    strip.setSpacing(14)
    messages = QVBoxLayout()
    messages.setSpacing(3)
    panel.status = label('Analysis stopped', 'status')
    panel.status.setWordWrap(True)
    messages.addWidget(panel.status)
    messages.addWidget(label('Right Shift to start or stop', 'key'))
    strip.addLayout(messages, 1)
    panel.toggle = QPushButton('Start analysis')
    panel.toggle.setObjectName('launch')
    panel.toggle.setCheckable(True)
    panel.toggle.clicked.connect(panel.toggle_analysis)
    strip.addWidget(panel.toggle)
    stack.addWidget(console)
    panel.setCentralWidget(shell)
    panel.resize(548, 582)
