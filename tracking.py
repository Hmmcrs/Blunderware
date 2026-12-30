"""Stable observations and legal history recovery, independent of screen capture."""
from dataclasses import dataclass
import chess


@dataclass
class TrackingResult:
    board: chess.Board | None
    message: str


class PositionTracker:
    def __init__(self):
        self.board = chess.Board()
        self.key = None
        self.frames = 0
        self.history_unknown = False
        self.orientation = 'White'

    @staticmethod
    def placement(board):
        return tuple(board.piece_at(s).symbol() if board.piece_at(s) else '.'
                     for s in chess.SQUARES)

    def _stable(self, key):
        self.frames = self.frames + 1 if key == self.key else 1
        self.key = key
        return self.frames >= 2

    def follow_line(self, moves, orientation):
        """Commit a uniquely matched line only after two stable observations."""
        key = ('line', self.board.fen(), moves, orientation)
        if not self._stable(key):
            return TrackingResult(None, 'Board changed; waiting for animation to finish')
        candidate = self.board.copy()
        for move in moves:
            if not candidate.is_legal(move):
                return TrackingResult(None, 'Move unclear; waiting for a clear board')
            candidate.push(move)
        self.orientation = orientation
        self.board = candidate
        return TrackingResult(candidate.copy(), 'Move verified by square changes')

    def update(self, symbols, highlights=(), turn_override=None, orientation='White'):
        symbols = tuple(symbols)
        if len(symbols) != 64 or any(p not in '.KQRBNPkqrbnp' for p in symbols):
            self.key = None
            self.frames = 0
            return TrackingResult(None, 'Pieces unclear; waiting for a clear board')
        key = (symbols, orientation, turn_override)
        if not self._stable(key):
            return TrackingResult(None, 'Board changed; waiting for animation to finish')
        self.orientation = orientation
        if symbols == self.placement(chess.Board()):
            self.board = chess.Board()
            self.history_unknown = False
            return TrackingResult(self.board.copy(), 'Position verified')
        if symbols == self.placement(self.board) and (turn_override is None or self.board.turn == turn_override):
            return TrackingResult(self.board.copy(), 'Position verified')
        # Search only when the observation or turn changes. Never advance state
        # on a partial match: every one of the 64 cells must agree.
        if self.frames == 2:
            frontier = [self.board]
            for depth in (1, 2):
                matches = {}
                following = []
                for parent in frontier:
                    for move in parent.legal_moves:
                        child = parent.copy()
                        child.push(move)
                        if symbols == self.placement(child) and (turn_override is None or child.turn == turn_override):
                            matches[child.fen()] = child
                        if depth == 1:
                            following.append(child)
                if matches:
                    if len(matches) == 1:
                        self.board = next(iter(matches.values()))
                        return TrackingResult(self.board.copy(), 'Move history recovered')
                    break
                frontier = following
        if self.frames < 3:
            return TrackingResult(None, 'Recovering position from stable board')
        # A larger gap needs a full snapshot. Never carry castling rights from
        # an unrelated position, or invent a turn when highlights are ambiguous.
        snapshot = chess.Board(None)
        for square, symbol in enumerate(symbols):
            if symbol != '.':
                snapshot.set_piece_at(square, chess.Piece.from_symbol(symbol))
        occupied = [s for s in highlights if snapshot.piece_at(s)]
        empty = [s for s in highlights if not snapshot.piece_at(s)]
        inferred = {not snapshot.piece_at(s).color for s in occupied}
        turn = turn_override
        if turn is None and empty and len(inferred) == 1:
            turn = inferred.pop()
        if turn is None:
            return TrackingResult(None, 'Recovery needs Side to move: choose White or Black, then Recalibrate')
        snapshot.turn = turn
        # Recover an en passant target only from an unambiguous double push.
        if len(occupied) == 1 and len(empty) == 1:
            to, origin = occupied[0], empty[0]
            piece = snapshot.piece_at(to)
            if (piece.piece_type == chess.PAWN and piece.color != turn
                    and chess.square_file(to) == chess.square_file(origin)
                    and chess.square_rank(origin) == (1 if piece.color else 6)
                    and to - origin == (16 if piece.color else -16)
                    and not snapshot.piece_at((to + origin)//2)):
                snapshot.ep_square = (to + origin)//2
        if not snapshot.is_valid():
            return TrackingResult(None, 'Recognized position invalid; waiting for clear pieces or correct Side to move')
        self.board = snapshot
        self.history_unknown = True
        return TrackingResult(snapshot.copy(), 'Position recovered; earlier history unavailable')
