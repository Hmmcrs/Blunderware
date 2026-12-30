"""Shared ranked arrows for the overlay and the analysis board."""
from dataclasses import dataclass
import math

import chess
from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QLinearGradient, QPainterPath

COLORS = ('#32e499', '#69b4ff', '#ffb959', '#b69bff', '#fa8eaf')
INK = '#10192a'


def square_center(rect, orientation, square):
    if orientation == 'Black':
        square = 63 - square
    size = rect.width()/8
    return (rect.x() + (chess.square_file(square)+.5)*size,
            rect.y() + (7-chess.square_rank(square)+.5)*size)


@dataclass(frozen=True)
class Arrow:
    rank: int
    start: tuple
    tip: tuple
    marker: tuple
    radius: float


def layout_arrows(rect, orientation, lines, board=None, reserved=None):
    """Allocate parallel lanes on a shared ray and space converging labels."""
    size = rect.width()/8
    rays = {}
    moves = []
    destinations = []
    for rank, line in enumerate(lines[:5], 1):
        try:
            move = chess.Move.from_uci(line['uci'])
        except (KeyError, TypeError, ValueError):
            continue
        if not move or move.drop or (board is not None and not board.is_legal(move)):
            continue
        x, y = square_center(rect, orientation, move.from_square)
        tx, ty = square_center(rect, orientation, move.to_square)
        dx, dy = tx-x, ty-y
        length = math.hypot(dx, dy)
        if not length:
            continue
        ux, uy = dx/length, dy/length
        ray = rays.setdefault((move.from_square, round(ux, 4), round(uy, 4)), [])
        ray.append(rank)
        destinations.append(move.to_square)
        moves.append((rank, x, y, ux, uy, length, ray, move.to_square))

    arrows = []
    for rank, x, y, ux, uy, length, ray, target in moves:
        # On a crowded file reserve extra space beside the wider first arrow.
        index = ray.index(rank)
        if len(ray) >= 4 and ray[0] == 1:
            offset = (-.30 if not index else -.05 + (index-1)*.35/(len(ray)-2))*size
        else:
            gap = min(.32, .60/max(1, len(ray)-1))
            offset = (index - (len(ray)-1)/2)*gap*size
        x, y = x-uy*offset, y+ux*offset
        start = (x+ux*size*.14, y+uy*size*.14)
        shared = destinations.count(target) > 1
        promotions = shared and len(ray) > 1 and length <= size*1.5
        inset = .30 if shared and not promotions else .055
        tip = (x+ux*(length-size*inset), y+uy*(length-size*inset))
        radius = max(6, size*(.185 if rank == 1 else .155))
        if promotions:
            radius = max(5, size*(.15 if rank == 1 else .13))
        elif len(ray) >= 3 and abs(offset) > size*.25:
            radius = min(radius, size*(.157 if rank == 1 else .15))

        # Give the higher rank first choice. Slide lower ranks back down
        # their own shafts if two suggestions end on the same square.
        margin = math.ceil(radius)
        avoid = reserved.adjusted(-margin,-margin,margin,margin) if reserved is not None else None
        for back in (.25, .385, .545, .71, .96):
            distance = min(size*back, length-size*(inset+.20), size*(1.04 if avoid is not None else .86)-size*inset)
            marker = (tip[0]-ux*distance, tip[1]-uy*distance)
            if avoid is not None and avoid.contains(round(marker[0]),round(marker[1])):
                continue
            if all(math.dist(marker, a.marker) > radius+a.radius+max(1, size*.105) for a in arrows):
                break
        arrows.append(Arrow(rank, start, tip, marker, radius))
    return arrows


def score_panel(rect, arrows, count):
    """Prefer the usual top left corner, keeping the best move in view."""
    width = min(rect.width()-18, 220)
    height = 16+24*count
    corners = [QRect(x,y,width,height)
               for y in (rect.top()+5,rect.bottom()-height-4)
               for x in (rect.left()+5,rect.right()-width-12)]

    def cost(box):
        hits = 0
        for arrow in arrows:
            margin = math.ceil(arrow.radius)
            area = box.adjusted(-margin,-margin,margin,margin)
            midpoint = tuple((a+b)/2 for a,b in zip(arrow.start,arrow.tip))
            for x, y in (arrow.start, arrow.tip, arrow.marker, midpoint):
                if area.contains(round(x), round(y)):
                    hits += 20 if arrow.rank == 1 else 1
        return hits

    return min(corners, key=cost)


def _pointer(arrow):
    """Round the back of each arrowhead around the upright rank number."""
    x, y = arrow.marker
    dx, dy = arrow.tip[0]-x, arrow.tip[1]-y
    distance = math.hypot(dx, dy)
    ux, uy = dx/distance, dy/distance
    r = arrow.radius

    def point(forward, side):
        return QPointF(x+r*(ux*forward-uy*side), y+r*(uy*forward+ux*side))

    nose = min(1.94, distance/r+.62)
    if distance > r*4:
        nose = max(nose, distance/r-2.0)
    path = QPainterPath(point(-1, -.40))
    path.quadTo(point(-1, -.94), point(-.46, -.94))
    path.lineTo(point(.28, -.94))
    path.lineTo(point(.28, -1.16))
    path.quadTo(point(.28, -1.36), point(.50, -1.22))
    path.lineTo(point(nose, -.13))
    path.quadTo(point(nose+.15, 0), point(nose, .13))
    path.lineTo(point(.50, 1.22))
    path.quadTo(point(.28, 1.36), point(.28, 1.16))
    path.lineTo(point(.28, .94))
    path.lineTo(point(-.46, .94))
    path.quadTo(point(-1, .94), point(-1, .40))
    path.closeSubpath()
    return path


def draw_arrows(p, arrows, size, opacity):
    if not arrows:
        return
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setOpacity(opacity)
    for arrow in reversed(arrows):
        best = arrow.rank == 1
        color = QColor(COLORS[arrow.rank-1])
        start, end = QPointF(*arrow.start), QPointF(*arrow.marker)
        width = max(2.4, size*(.118 if best else .061))
        fade = QLinearGradient(start, end)
        tail = QColor(color)
        tail.setAlpha(0)
        fade.setColorAt(0, tail)
        fade.setColorAt(.38, color)
        fade.setColorAt(1, color)
        pen = QPen(QBrush(fade), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(start, end)

    # Draw every head above the stems. A single rim separates its fill from
    # either square color, and a short shadow gives it a legible lower edge.
    for arrow in reversed(arrows):
        best = arrow.rank == 1
        color = QColor(COLORS[arrow.rank-1])
        x, y = arrow.marker
        r = arrow.radius
        path = _pointer(arrow)
        for width, alpha in ((.22, 32), (.10, 70)):
            shadow = QColor(6, 14, 32, alpha)
            p.setPen(QPen(shadow, max(1, r*width)))
            p.setBrush(shadow)
            p.drawPath(path.translated(0, max(1,r*.12)))
        p.setBrush(color if best else QColor(INK))
        p.setPen(QPen(QColor('#dcfff1') if best else color, max(1.1, r*.12)))
        p.drawPath(path)
        font = QFont('Segoe UI', 10, QFont.Weight.Bold)
        font.setPixelSize(round(r*1.41))
        p.setFont(font)
        p.setPen(QColor(INK if best else '#f7faff'))
        p.drawText(QRectF(x-r, y-1.05*r, 2*r, 2*r), Qt.AlignmentFlag.AlignCenter, str(arrow.rank))
    p.restore()
