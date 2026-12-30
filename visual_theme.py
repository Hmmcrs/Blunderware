"""Session-local piece descriptors learned from a standard opening position."""

import cv2
import numpy as np


def normalized_cells(image):
    # Resize the grid together so each tile includes the same fractional
    # boundaries, including when a browser board is e.g. 787 pixels wide.
    grid = cv2.resize(image, (256, 256), interpolation=cv2.INTER_AREA)
    return grid.reshape(8, 32, 8, 32, 3).transpose(0, 2, 1, 3, 4)


def describe(tile):
    # Exclude labels and the outermost pixels where fractional square sizes
    # can include a neighboring square. Each tile has its own background.
    small = tile.astype(np.float32)
    margins = small[5:27, [2, 3, 28, 29]]
    bg = np.median(margins.reshape(-1, 3), axis=0)
    sample = small[3:-3, 3:-3].copy()
    sample[:4, :3] = bg
    sample[-4:, -3:] = bg
    contrast = np.max(np.abs(sample - bg), axis=2)
    # Gentle shading can cover a large area. Require a small core of
    # stronger contrast as well, such as a low-contrast piece's outline.
    if np.mean(contrast > 17) < .045 or np.mean(contrast > 25) < .025:
        return None
    return sample, contrast, bg


class OpeningTheme:
    def __init__(self, examples):
        self.labels = tuple(examples)
        self.samples, self.contrast, self.backgrounds = map(np.stack, zip(*examples.values()))

    def classify(self, tile):
        item = describe(tile)
        return self.match(item) if item is not None else ('.', .92)

    def match(self, item):
        sample, contrast, bg = item
        # A translucent pixel changes by the background difference times
        # its transparency. Fit that fraction without needing a sprite mask.
        union = np.maximum(contrast, self.contrast)
        delta = (self.backgrounds - bg)[:, None, None, :]
        diff = self.samples - sample
        fraction = (diff * delta).sum(axis=3) / np.maximum(1, (delta*delta).sum(axis=3))
        fraction = np.clip(fraction, 0, 1 - union/255)
        paint = np.abs(diff - fraction[:, :, :, None] * delta).mean(axis=3)
        errors = np.minimum(paint, np.maximum(0, union - 12))
        scores = np.minimum(errors, 85).sum(axis=(1, 2)) / np.maximum(
            1, (union > 24).sum(axis=(1, 2)))
        first, second = np.argsort(scores)[:2]
        best = scores[first]
        gap = scores[second] - best
        if best > 24 or gap < 1 or (gap < 2 and gap < best):
            return '?', .15
        return self.labels[first], min(.99, .75 + float(gap)/80)

    @classmethod
    def learn(cls, cells, orientation):
        # Never fit a theme to arbitrary midgame squares or a moving piece.
        pieces = {}
        for r in (3, 4, 2, 5, 1, 6, 0, 7):
            for c in range(8):
                item = describe(cells[r][c])
                if (item is None) != (2 <= r <= 5):
                    return None
                if item is not None:
                    pieces[r, c] = item

        # Compare whole pawn ranks, which sample both background colors
        # equally. Require consistent contrast before inferring orientation.
        if orientation == 'Automatic':
            diffs = [pieces[6, c][0].mean() - pieces[1, 7-c][0].mean()
                     for c in range(8)]
            if min(diffs) > 4:
                orientation = 'White'
            elif max(diffs) < -4:
                orientation = 'Black'
            else:
                return None

        ranks = ('rnbqkbnr', 'pppppppp', 'PPPPPPPP', 'RNBQKBNR')
        if orientation == 'Black':
            ranks = tuple(row[::-1] for row in ranks[::-1])
        labels = {(r, c): row[c] for r, row in zip((0, 1, 6, 7), ranks) for c in range(8)}
        # Keep one descriptor per piece type. Repeated pieces must agree
        # across square colors before the model is ever used for tracking.
        examples = {}
        for (r, c), label in labels.items():
            if label not in examples or c in (3, 4):
                examples[label] = pieces[r, c]
        theme = cls(examples)
        if any(theme.match(pieces[pos])[0] != label for pos, label in labels.items()):
            return None
        return theme
