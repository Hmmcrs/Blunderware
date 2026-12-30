"""Track a standard game by square changes, without identifying piece types."""
import chess
import numpy as np

from visual_theme import describe, normalized_cells


START_OCCUPANCY = chess.Board().occupied


def square_content(tile):
    item = describe(tile)
    if item is not None:
        # A legal-destination dot can remain after a piece is lifted. A dot
        # confined to the center cannot establish a newly occupied square.
        contrast = item[1]
        if not (np.any(contrast[:6] > 25) or np.any(contrast[-6:] > 25)
                or np.any(contrast[:, :6] > 25) or np.any(contrast[:, -6:] > 25)):
            return None
    return item


class SquareFrame:
    def __init__(self, image):
        self.cells = normalized_cells(image)
        # Native ordering is a1..h8 when White is at the bottom.
        self.items = tuple(square_content(tile) for row in self.cells[::-1] for tile in row)
        self.occupied = sum(1 << i for i, item in enumerate(self.items) if item is not None)

    def opening(self, orientation):
        if self.occupied != START_OCCUPANCY:
            return None
        if orientation != 'Automatic':
            return orientation
        # Compare corresponding pawns on the same square color. The two
        # ranks need to agree on which side is lighter.
        differences = [self.items[i][0].mean() - self.items[63-i][0].mean()
                       for i in range(8, 16)]
        if min(differences) > 4:
            return 'White'
        if max(differences) < -4:
            return 'Black'
        return None

    def ordered(self, orientation):
        return self.items if orientation == 'White' else self.items[::-1]

    def still_moving(self, previous):
        diff = np.abs(self.cells.astype(np.int16) - previous.cells)
        return diff.mean(axis=(2, 3, 4)).max() > 4


def replaced(old, new):
    """Distinguish a capture from a background highlight on a filled tile."""
    a, contrast_a, bg_a = old
    b, contrast_b, bg_b = new
    if np.array_equal(a, b):
        return False
    # Ignore pixels explained by alpha blending over a changed background.
    delta = bg_b - bg_a
    diff = b - a
    weight = (diff * delta).sum(axis=2) / max(1, float((delta * delta).sum()))
    transparency = 1 - np.maximum(contrast_a, contrast_b)/255
    remaining = diff - np.clip(weight, 0, transparency)[:, :, None] * delta
    return np.mean(np.abs(remaining).mean(axis=2) > 38) > .085


def legal_paths(board, occupied, changed, highlights):
    """Yield matching one- and two-ply paths, including special moves."""
    probe = board.copy(stack=False)

    def matches(move):
        if probe.occupied != occupied:
            return False
        if highlights and {move.from_square, move.to_square} != highlights:
            return False
        # Occupancy alone misses captures. Every replaced piece must also
        # agree with the changed squares, including a possible recapture.
        return all((board.piece_at(s) != probe.piece_at(s)) == (s in changed)
                   for s in chess.SQUARES)

    for first in probe.legal_moves:
        if first.from_square not in changed:
            continue
        probe.push(first)
        if matches(first):
            yield (first,)
        for second in probe.legal_moves:
            if second.from_square not in changed:
                continue
            probe.push(second)
            if matches(second):
                yield (first, second)
            probe.pop()
        probe.pop()


def follow(board, previous, frame, orientation, highlights):
    """Return a unique orientation and move sequence or defer to recovery."""
    options = ('White', 'Black') if orientation == 'Automatic' else (orientation,)
    found = None
    for side in options:
        items = frame.ordered(side)
        occupied = sum(1 << i for i, item in enumerate(items) if item is not None)
        if (board.occupied ^ occupied).bit_count() > 8:
            continue
        changed = set()
        for square, (a, b) in enumerate(zip(previous, items)):
            if (a is None) != (b is None) or (a is not None and b is not None and replaced(a, b)):
                changed.add(square)
        if len(changed) > 8:
            continue
        marked = {chess.square(c, 7-r) if side == 'White' else chess.square(7-c, r)
                  for r, c in highlights}
        paths = legal_paths(board, occupied, changed, marked) if changed else [()]
        for path in paths:
            # Promoted pieces share the same destination. Never assume queen.
            if found is not None or any(m.promotion for m in path):
                return None
            found = side, path
    return found
