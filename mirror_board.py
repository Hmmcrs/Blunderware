"""A separate, read-only analysis board. It never makes browser moves."""
from functools import lru_cache
from pathlib import Path
import chess
from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from move_arrows import COLORS, draw_arrows, layout_arrows, square_center

# Source rectangles in the supplied 480 x 360 image. The yellow dash in
# row two has no corresponding grade in the local classifier.
BADGES = {
    'Brilliant': QRect(5, 54, 53, 53),
    'Great': QRect(64, 54, 53, 53),
    'Best': QRect(123, 54, 53, 53),
    'Excellent': QRect(182, 54, 53, 53),
    'Good': QRect(241, 54, 53, 53),
    'Book': QRect(300, 54, 53, 53),
    'Inaccuracy': QRect(359, 54, 53, 53),
    'Mistake': QRect(418, 54, 53, 53),
    'Miss': QRect(64, 111, 53, 53),
    'Blunder': QRect(123, 111, 53, 53),
}


@lru_cache(maxsize=1)
def badge_sheet():
    # Load after QApplication starts. The source file stays unmodified.
    sheet = QPixmap(str(Path(__file__).resolve().parent / 'assets' / 'move-badges.png'))
    if not sheet.isNull():
        sheet.setMask(sheet.createMaskFromColor(QColor('#000000'), Qt.MaskMode.MaskInColor))
    return sheet


def badge_rect(rect, orientation, square):
    """Keep the badge inside the board, including on the top and right edges."""
    square = 63-square if orientation == 'Black' else square
    size = rect.width()/8
    diameter = max(17, round(size*.37))
    right = rect.x()+round((chess.square_file(square)+1)*size)
    top = rect.y()+round((7-chess.square_rank(square))*size)
    return QRect(right-diameter-1, top+1, diameter, diameter)


def suggestion_arrows(rect, orientation, lines, rating, board=None):
    reserved = badge_rect(rect, orientation, rating.move.to_square) if rating else None
    return layout_arrows(rect, orientation, lines, board, reserved)


def mate_rect(rect, tile, metrics, text):
    width = metrics.horizontalAdvance(text) + 14
    height = metrics.height() + 4
    x = tile.right() + 3
    if x + width > rect.right() - 8:
        x = tile.left() - width - 2
    y = max(rect.top()+1, tile.y() + (tile.height()-height)//2)
    return QRect(x, y, width, height)


def draw_badge(painter, rect, orientation, rating, *, compact_header=False):
    tile = badge_rect(rect, orientation, rating.move.to_square)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawPixmap(tile, badge_sheet(), BADGES[rating.label])
    text = rating.mate_text
    if text:
        font = QFont('Segoe UI', 10, QFont.Weight.Bold)
        font.setPixelSize(max(11, min(18, round(tile.width() * .42))))
        painter.setFont(font)
        box = mate_rect(rect, tile, painter.fontMetrics(), text)
        if compact_header:
            # Keep the text clear of pieces and arrows on the smallest boards.
            box.moveRight(rect.right())
            box.moveTop(rect.top()-55)
        light, dark = QColor('#fff2c6'), QColor('#101931')
        ink, fill = (dark, light) if rating.mating_side == chess.WHITE else (light, dark)
        painter.setPen(QPen(ink, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(box, 6, 6)
        painter.setPen(ink)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()


class AnalysisBoard(QWidget):
    def __init__(self,cfg):
        super().__init__()
        self.cfg=cfg;self.board=None;self.lines=[];self.orientation='White'
        self.verified=False;self.rating=None;self.end_caption=None
        self.setWindowFlags(Qt.WindowType.Tool|Qt.WindowType.WindowTitleHint|
                            Qt.WindowType.WindowSystemMenuHint|Qt.WindowType.WindowCloseButtonHint)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose,False)
        self.setWindowTitle('Blunderware — Analysis board')
        self.resize(520,680);self.setMinimumSize(360,520)
        root=Path(__file__).resolve().parent
        self.setWindowIcon(QIcon(str(root/'assets/ui/tray.svg')))
        self.knight=QPixmap(str(root/'assets/ui/tray.svg'))
        self.pieces={}
        self.outlines={}
        for symbol in 'KQRBNPkqrbnp':
            name=('w' if symbol.isupper() else 'b')+symbol.lower()+'.png'
            piece=QPixmap(str(root/'assets/pieces'/name))
            self.pieces[symbol]=piece
            if symbol.islower() and not piece.isNull():
                # Cache a pale silhouette so black pieces remain distinct on navy.
                outline = piece.copy()
                painter = QPainter(outline)
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                painter.fillRect(outline.rect(), QColor('#c3d4ff'))
                painter.end()
                self.outlines[symbol] = outline

    def set_position(self,board,orientation):
        changed=self.board is None or self.board.fen()!=board.fen()
        self.board=board.copy();self.orientation=orientation;self.verified=True
        if changed:
            self.lines=[];self.rating=None
            self.end_caption=('Checkmate' if board.is_checkmate() else 'Stalemate'
                              if board.is_stalemate() else 'Draw' if board.outcome() else None)
        self.update()

    def update_data(self,lines):
        self.lines=list(lines or []);self.update()

    def mark_uncertain(self):
        self.verified=False;self.lines=[];self.rating=None;self.update()

    def board_rect(self):
        side=min(self.width()-32,self.height()-192)
        return QRect((self.width()-side)//2,68,side,side)

    def square_center(self,square):
        return square_center(self.board_rect(),self.orientation,square)

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect=self.board_rect();size=rect.width()/8
        midnight = self.cfg.get('theme') == 'Midnight'
        squares = ('#3c4e7a', '#27375f') if midnight else ('#e5e6f4', '#c6cfe7')
        p.fillRect(self.rect(),QColor('#0b1027' if midnight else '#171f4a'))
        p.drawPixmap(QRect(rect.left()-2, 9, 44, 44), self.knight, self.knight.rect())
        title=QFont('Times New Roman', 12, QFont.Weight.Bold)
        title.setItalic(True);title.setPixelSize(25)
        p.setFont(title);p.setPen(QColor('#fff2c6'))
        p.drawText(rect.left()+49,29,'Analysis board')
        caption_font=QFont('Segoe UI')
        caption_font.setPixelSize(12)
        p.setFont(caption_font);p.setPen(QColor('#d5e1ff'))
        caption=(('White' if self.board.turn else 'Black')+' to move' if self.verified
                 else 'Last position shown. Looking for the board…') if self.board else 'Waiting for a verified position'
        if self.verified and self.end_caption:
            caption=self.end_caption
        show_rating = self.verified and self.rating and self.cfg.get('show_ratings', True)
        if show_rating:
            caption += f'    /    {self.rating.san}   {self.rating.label} (local)'
        p.drawText(rect.left()+49,48,caption)
        p.fillRect(rect.x()-2,rect.y()-2,rect.width()+4,rect.height()+4,
                   QColor('#536591' if midnight else '#8392c6'))
        # Keep the RGB distance below the recognizer's contrast threshold.
        for r in range(8):
            for c in range(8):
                tile=QRect(round(rect.x()+c*size),round(rect.y()+r*size),
                           round((c+1)*size)-round(c*size),round((r+1)*size)-round(r*size))
                p.fillRect(tile,QColor(squares[(r+c)%2]))
                square=chess.square(c,7-r)
                if self.orientation=='Black':square=63-square
                piece=self.board.piece_at(square) if self.board else None
                if piece:
                    pixmap=self.pieces[piece.symbol()]
                    if midnight and piece.symbol() in self.outlines:
                        outline = self.outlines[piece.symbol()]
                        for dx, dy in ((1,0), (-1,0), (0,1), (0,-1)):
                            p.drawPixmap(tile.translated(dx,dy), outline, outline.rect())
                    if not pixmap.isNull():p.drawPixmap(tile,pixmap,pixmap.rect())
        coordinates=QFont('Consolas')
        coordinates.setPixelSize(11)
        p.setFont(coordinates);p.setPen(QColor('#b8c5ed'))
        for index in range(8):
            offset=round((index+.5)*size)
            rank=str(index+1 if self.orientation=='Black' else 8-index)
            file_name=chr(104-index if self.orientation=='Black' else 97+index)
            p.drawText(QRect(rect.x()-16,rect.y()+offset-7,14,14),Qt.AlignmentFlag.AlignCenter,rank)
            p.drawText(QRect(rect.x()+offset-7,rect.bottom()+3,14,14),Qt.AlignmentFlag.AlignCenter,file_name)
        if self.verified and self.board is not None and self.cfg['show_arrows']:
            arrows=suggestion_arrows(rect,self.orientation,self.lines,self.rating if show_rating else None,self.board)
            draw_arrows(p,arrows,size,float(self.cfg['opacity']))
        if show_rating:
            draw_badge(p, rect, self.orientation, self.rating, compact_header=rect.width()<480)
        self.draw_suggestions(p,rect,caption_font)
        p.end()

    def draw_suggestions(self, p, rect, caption_font):
        lines = self.lines[:5] if self.verified else []
        y = rect.bottom()+24
        center = Qt.AlignmentFlag.AlignCenter
        show_scores = self.cfg['show_evaluations']
        move_font = QFont('Consolas', 10, QFont.Weight.Bold)
        move_font.setPixelSize(16 if rect.width() >= 400 else 14)
        for i, line in enumerate(lines):
            x = rect.x()+i*rect.width()//len(lines)
            width = (i+1)*rect.width()//len(lines) - (x-rect.x())
            p.fillRect(x+3,y,width-6,3,QColor(COLORS[i]))
            p.setFont(move_font)
            p.setPen(QColor('#fff2c6' if i == 0 else '#eef1ff'))
            p.drawText(QRect(x,y+7,width,24 if show_scores else 42),center,line['move'])
            if show_scores:
                p.setFont(caption_font);p.setPen(QColor('#d5e1ff'))
                if p.fontMetrics().horizontalAdvance(line['score']) > width-2:
                    compact = QFont(caption_font)
                    compact.setPixelSize(10)
                    p.setFont(compact)
                p.drawText(QRect(x,y+31,width,18),center,line['score'])
        p.setFont(caption_font);p.setPen(QColor('#bbc9ef'))
        if not lines:
            message = self.end_caption if self.verified else 'Waiting for a verified position'
            p.drawText(QRect(rect.x(),y,rect.width(),51),center,message or 'Analyzing…')
        p.fillRect(rect.x(),y+62,rect.width(),1,QColor('#394978'))
        p.drawText(QRect(rect.x(),y+63,rect.width(),36),center,
                   'Read only   /   Keep the browser board visible')
