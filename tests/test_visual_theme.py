"""Exercise unknown artwork without shipping extra images or theme files."""
import unittest

import chess
import cv2
import numpy as np

from chess_analyzer import BoardRecognizer
from tracking import PositionTracker
from visual_theme import OpeningTheme, normalized_cells as split


def render(board, flipped=False, colors=((210, 170, 145), (155, 80, 45)), size=640):
    image = np.empty((640, 640, 3), dtype=np.uint8)
    last = board.peek() if board.move_stack else None
    for i, square in enumerate(chess.SQUARES):
        rank, file = divmod(i, 8)
        r, c = (rank, 7-file) if flipped else (7-rank, file)
        tile = image[r*80:(r+1)*80, c*80:(c+1)*80]
        tile[:] = colors[(r+c) % 2]
        if last and square in (last.from_square, last.to_square):
            tile[:] = (205, 114, 195)
        piece = board.piece_at(square)
        if piece:
            ink, edge = ((248,)*3, (20,)*3) if piece.color else ((27,)*3, (99,)*3)
            for color, thickness in ((edge, 13), (ink, 8)):
                cv2.putText(tile, piece.symbol().upper(), (17, 61),
                            cv2.FONT_HERSHEY_SIMPLEX, 2, color, thickness, cv2.LINE_AA)
    return cv2.resize(image, (size, size), interpolation=cv2.INTER_LINEAR)


def observer():
    rec = BoardRecognizer.__new__(BoardRecognizer)
    rec.cfg = {'orientation':'Automatic'}
    rec.effective_orientation = 'White'
    rec.tracker = PositionTracker()
    rec.templates = {}
    rec.resync_requested = False
    rec.last_fingerprint = None
    return rec


class ThemeTests(unittest.TestCase):
    def test_existing_sprites_learned_from_pixels_only(self):
        # Use the normal artwork only in the renderer. The observer has
        # no reference assets, and the board flips partway through.
        from test_sprite_recognition import SpriteRecognitionTests
        SpriteRecognitionTests.setUpClass()
        renderer = SpriteRecognitionTests()
        for moves in ('e4 a6 e5 d5 exd6', 'a4 h5 a5 h4 a6 h3 axb7 hxg2 bxa8=Q'):
            rec = observer()
            board = chess.Board()
            for san in [None] + moves.split():
                if san:
                    board.push_san(san)
                image = renderer.render_position(board)
                if board.ply() >= 4:
                    grid = image.reshape(8, 80, 8, 80, 3)
                    image = grid[::-1, :, ::-1].reshape(640, 640, 3)
                rec._capture = lambda: (image, (0, 0, 640, 640))
                rec.observe()
                result = rec.observe()
                self.assertIsNotNone(result.board, (san, result.message))
                self.assertEqual(result.board.fen(), board.fen())
                self.assertFalse(rec.templates)

    def test_automatic_tracking_without_any_templates(self):
        for flipped in (False, True):
            for colors in (((210, 170, 145), (155, 80, 45)), ((100,)*3, (55,)*3)):
                rec = observer()
                board = chess.Board()
                for san in [None] + 'e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7'.split():
                    if san:
                        board.push_san(san)
                    if san == 'e5':
                        continue  # Two moves between observations
                    size = 640 if board.ply() < 4 else 787
                    image = render(board, flipped, colors, size)
                    rec._capture = lambda: (image, (0, 0, size, size))
                    self.assertIsNone(rec.observe().board)
                    result = rec.observe()
                    self.assertIsNotNone(result.board, (flipped, colors, san, result.message))
                    self.assertEqual(result.board.fen(), board.fen())
                    self.assertFalse(rec.tracker.history_unknown)
                    self.assertEqual(rec.effective_orientation, 'Black' if flipped else 'White')

    def test_highlight_recovery_after_learning_and_new_session_safety(self):
        rec = observer()
        board = chess.Board()
        image = render(board)
        rec._capture = lambda: (image, (0, 0, 640, 640))
        rec.observe()
        self.assertIsNotNone(rec.observe().board)
        for move in 'e4 e5 Nf3 Nc6 Bb5'.split():
            board.push_san(move)
        image = render(board)
        rec.observe()
        rec.observe()
        result = rec.observe()
        self.assertTrue(rec.tracker.history_unknown)
        self.assertEqual(result.board.board_fen(), board.board_fen())
        self.assertEqual(result.board.turn, board.turn)
        fresh = observer()
        fresh._capture = rec._capture
        for _ in range(3):
            self.assertIsNone(fresh.observe().board)

    def test_learn_and_generalize(self):
        for flipped in (False, True):
            board = chess.Board()
            theme = OpeningTheme.learn(split(render(board, flipped)), 'Automatic')
            self.assertIsNotNone(theme)
            for san in 'e4 d5 exd5 Qxd5 Nc3 Qa5'.split():
                board.push_san(san)
                cells = split(render(board, flipped, size=787))
                for i, square in enumerate(chess.SQUARES):
                    rank, file = divmod(i, 8)
                    r, c = (rank, 7-file) if flipped else (7-rank, file)
                    expected = board.piece_at(square)
                    actual = theme.classify(cells[r][c])[0]
                    self.assertEqual(actual, expected.symbol() if expected else '.',
                                     (flipped, san, chess.square_name(square)))

    def test_no_learning_from_unrelated_or_incomplete_layouts(self):
        board = chess.Board()
        board.push_san('e4')
        self.assertIsNone(OpeningTheme.learn(split(render(board)), 'Automatic'))
        image = render(chess.Board())
        image[:80, :80] = image[:80, 160:240]
        self.assertIsNone(OpeningTheme.learn(split(image), 'Automatic'))
        self.assertIsNone(OpeningTheme.learn(split(np.zeros_like(image)), 'Automatic'))

    def test_detect_other_palettes(self):
        for colors in (((210, 170, 145), (155, 80, 45)), ((115, 163, 209), (60, 83, 125)),
                       ((182, 149, 85), (60, 112, 200)), ((100,)*3, (55,)*3)):
            screen = np.full((900, 1350, 3), 28, np.uint8)
            screen[81:721, 120:760] = render(chess.Board(), colors=colors)
            rect = BoardRecognizer._find_board(screen)
            self.assertIsNotNone(rect, colors)
            self.assertTrue(all(abs(a-b)<=2 for a,b in zip(rect, (120,81,640,640))), rect)
