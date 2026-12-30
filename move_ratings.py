"""Local estimates for the last legal move on a verified practice board."""
from dataclasses import dataclass

import chess
import chess.engine


@dataclass(frozen=True)
class Rating:
    move: chess.Move
    san: str
    label: str
    mating_side: chess.Color | None = None
    mate_in: int | None = None

    @property
    def mate_text(self):
        if self.mate_in is None:
            return ''
        if self.mate_in == 0:
            return 'Checkmate'
        side = 'White' if self.mating_side == chess.WHITE else 'Black'
        return f'{side} · Mate in {self.mate_in}'


@dataclass(frozen=True)
class Evaluation:
    # Both expectations are from the side to move's perspective.
    best: chess.Move
    expected: float
    second: float | None = None
    # Signed from the side to move. Only the best line determines forced mate.
    mate: int | None = None


def _opening_prefixes():
    # A small local repertoire. Match actual move history, never a partial
    # history inferred from a midgame screenshot.
    prefixes = set()
    for line in (
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7",
        "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6",
        "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5",
        "e4 e5 Nf3 Nc6 d4 exd4 Nxd4",
        "e4 e5 Nf3 Nf6 Nxe5 d6",
        "e4 e5 f4 exf4 Nf3",
        "e4 e5 Nc3 Nf6 f4",
        "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6",
        "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4",
        "e4 c5 Nc3 Nc6 Nge2 g6 d4 cxd4 Nxd4 Bg7",
        "e4 e6 d4 d5 Nc3 Nf6",
        "e4 e6 d4 d5 e5 c5",
        "e4 c6 d4 d5 e5 Bf5",
        "e4 d5 exd5 Qxd5 Nc3",
        "e4 d6 d4 Nf6 Nc3 g6",
        "d4 d5 c4 e6 Nc3 Nf6",
        "d4 d5 c4 c6 Nf3 Nf6",
        "d4 d5 c4 dxc4 e4 e5 Nf3 exd4 Bxc4",
        "d4 d5 Bf4 Nf6 e3",
        "d4 d5 Nf3 Nf6 Bf4",
        "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6",
        "d4 Nf6 c4 e6 Nc3 Bb4",
        "c4 e5 Nc3 Nf6",
        "c4 c5 Nc3 Nc6",
        "Nf3 d5 c4",
        "Nf3 Nf6 g3 g6",
    ):
        board = chess.Board()
        for san in line.split():
            board.push_san(san)
            prefixes.add(tuple(board.move_stack))
    return prefixes


BOOK = _opening_prefixes()


def evaluation(board, infos):
    choices = []
    mate = None
    for rank, info in enumerate(infos, 1):
        pv = info.get("pv")
        if not pv or "score" not in info or not board.is_legal(pv[0]):
            continue
        score = info["score"].pov(board.turn)
        if score.is_mate():
            expected = float(score.mate() > 0)
            if (rank == 1 and info.get('multipv', 1) == 1
                    and not info.get('lowerbound') and not info.get('upperbound')):
                mate = score.mate()
        else:
            expected = score.wdl(model="lichess").expectation()
        choices.append((pv[0], expected))
        if len(choices) == 2:
            break
    if choices:
        return Evaluation(*choices[0], choices[1][1] if len(choices) > 1 else None, mate)


def _offers_material(before, move, after):
    # Only count an immediate legal capture that would win at least two
    # points even after the obvious recapture. Exclude ordinary trades.
    values = {None: 0, chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
              chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
    target = move.to_square
    offered = values[before.piece_type_at(move.from_square)]
    if offered < 3 or move.promotion:
        return False
    gain = values[before.piece_type_at(target)]
    for reply in after.legal_moves:
        if reply.to_square != target:
            continue
        taken = after.copy(stack=False)
        taken.push(reply)
        trade = (values[taken.piece_type_at(target)] if
                 any(m.to_square == target for m in taken.legal_moves) else 0)
        if offered - gain - trade >= 2:
            return True
    return False


def classify(before, move, after, baseline, played):
    """Compare expectations for the mover, regardless of board orientation."""
    loss = round(baseline.expected - played, 6)
    if move == baseline.best or loss < .02:
        if (.45 <= played and baseline.expected < .85
                and _offers_material(before, move, after)):
            return "Brilliant"
        if move == baseline.best:
            if (baseline.second is not None and played >= .45
                    and baseline.expected - baseline.second >= .15):
                return "Great"
            return "Best"
        return "Excellent"
    if baseline.expected >= .70 and .40 <= played <= .55:
        return "Miss"
    if loss < .05:
        return "Good"
    if loss < .10:
        return "Inaccuracy"
    if loss < .20:
        return "Mistake"
    return "Blunder"


class MoveRater:
    def __init__(self):
        self.recent = {}

    def _remember(self, board, score):
        key = board.fen()
        self.recent.pop(key, None)
        self.recent[key] = score
        if len(self.recent) > 3:
            del self.recent[next(iter(self.recent))]

    def rate(self, board, infos, engine=None):
        current = evaluation(board, infos)
        if current:
            self._remember(board, current)
        if not board.move_stack:
            return None
        before = board.copy(stack=1)
        move = before.pop()
        if not before.is_legal(move):
            return None
        san = before.san(move)
        outcome = board.outcome()
        if board.is_checkmate():
            return Rating(move, san, "Best", before.turn, 0)
        mating_side = mate_in = None
        if not outcome and current and current.mate:
            mating_side = board.turn if current.mate > 0 else before.turn
            mate_in = abs(current.mate)
        if tuple(board.move_stack) in BOOK and board.root().fen() == chess.STARTING_FEN:
            return Rating(move, san, "Book", mating_side, mate_in)
        if outcome:
            played = .5
        elif current:
            # The next search reports the opponent's expectation.
            played = 1 - current.expected
        else:
            return None
        baseline = self.recent.get(before.fen())
        if baseline is None:
            if engine is None:
                # Never interrupt an active search to fill a missing score.
                return None
            # A fast reply may have cancelled the preceding search. Run this
            # only after the current recommendations have already gone out.
            missing = engine.analyse(before, chess.engine.Limit(time=.05, depth=12), multipv=2)
            baseline = evaluation(before, missing)
            if baseline:
                self._remember(before, baseline)
        if baseline:
            return Rating(move, san, classify(before, move, board, baseline, played),
                          mating_side, mate_in)
