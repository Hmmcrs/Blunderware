import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import chess
import chess.engine
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFontMetrics, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

import chess_analyzer as app
from mirror_board import BADGES, badge_rect, badge_sheet, draw_badge, mate_rect
from move_ratings import Evaluation, MoveRater, Rating, classify


def line(board, san, cp):
    return {'pv': [board.parse_san(san)],
            'score': chess.engine.PovScore(chess.engine.Cp(cp), board.turn)}


def mate_line(board, san, moves):
    return {'pv': [board.parse_san(san)],
            'score': chess.engine.PovScore(chess.engine.Mate(moves), board.turn)}


class RatingTests(unittest.TestCase):
    def test_forced_mate_counts_remaining_moves_for_the_attacking_side(self):
        board = chess.Board()
        for san in 'e4 e5 Nf3 d6 Bc4 Bg4 Nc3 g6 Nxe5'.split():
            board.push_san(san)
        rater = MoveRater()
        rater.rate(board, [line(board, 'dxe5', 0)])
        for played, reply, distance, expected in [
                ('Bxd1', 'Bxf7+', 2, 'White · Mate in 2'),
                ('Bxf7+', 'Ke7', -1, 'White · Mate in 1'),
                ('Ke7', 'Nd5#', 1, 'White · Mate in 1'),
                ('Nd5#', None, None, 'Checkmate')]:
            board.push_san(played)
            rating = rater.rate(board, [mate_line(board, reply, distance)] if reply else [])
            self.assertEqual(rating.mating_side, chess.WHITE)
            self.assertEqual(rating.mate_text, expected)

    def test_black_mate_and_revised_score(self):
        board = chess.Board()
        board.push_san('f3')
        board.push_san('e5')
        rater = MoveRater()
        rater.rate(board, [line(board, 'e4', 0)])
        board.push_san('g4')
        win = mate_line(board, 'Qh4#', 1)
        rating = rater.rate(board, [win])
        self.assertEqual(rating.mate_text, 'Black · Mate in 1')
        self.assertEqual(rating.label, 'Blunder')
        large = line(board, 'Nc6', 5000)
        for infos in ([large], [large, win], [dict(win, lowerbound=True)],
                      [dict(win, upperbound=True)], [dict(win, multipv=2)]):
            self.assertEqual(rater.rate(board, infos).mate_text, '')
        board.push_san('Qh4#')
        self.assertEqual(rater.rate(board, []).mate_text, 'Checkmate')

    def test_loss_bands_and_specials(self):
        before = chess.Board()
        after = before.copy()
        move = after.push_san('a3')
        other = before.parse_san('e4')
        for expected, played, label in [
                (.5,.51,'Excellent'), (.5,.48,'Good'), (.5,.45,'Inaccuracy'),
                (.5,.4,'Mistake'), (.5,.3,'Blunder'), (.77,.5,'Miss')]:
            with self.subTest(label=label):
                self.assertEqual(classify(before, move, after, Evaluation(other, expected), played), label)
        self.assertEqual(classify(before, move, after, Evaluation(move, .6), .6), 'Best')
        self.assertEqual(classify(before, move, after, Evaluation(move,.6,.35), .6), 'Great')

    def test_sacrifice_must_be_sound(self):
        before = chess.Board('4k3/5ppp/8/8/2B5/8/8/4K3 w - - 0 1')
        after = before.copy()
        move = after.push_san('Bxf7+')
        baseline = Evaluation(before.parse_san('Bd3'), .6)
        self.assertEqual(classify(before, move, after, baseline, .6), 'Brilliant')
        self.assertEqual(classify(before, move, after, baseline, .2), 'Blunder')

    def test_both_colors_use_movers_expectation_and_reuse_search(self):
        for white in (True, False):
            board = chess.Board()
            board.turn = white
            engine = Mock()
            rater = MoveRater()
            self.assertIsNone(rater.rate(board, [line(board, 'e4' if white else 'e5', 50)], engine))
            move = board.push_san('a3' if white else 'a6')
            rating = rater.rate(board, [line(board, 'e5' if white else 'e4', 300)], engine)
            self.assertEqual((rating.move, rating.label), (move, 'Blunder'))
            engine.analyse.assert_not_called()

    def test_book_requires_real_history_and_mate_needs_no_next_line(self):
        engine = Mock()
        board = chess.Board()
        rater = MoveRater()
        board.push_san('e4')
        self.assertEqual(rater.rate(board, [], engine).label, 'Book')
        self.assertIsNone(rater.rate(chess.Board(board.fen()), [], engine))
        for san in 'e5 Qh5 Nc6 Bc4 Nf6 Qxf7#'.split():
            board.push_san(san)
        self.assertEqual(rater.rate(board, [], engine).label, 'Best')
        engine.analyse.assert_not_called()

    def test_cancelled_parent_search_recovers_previous_position(self):
        board = chess.Board()
        board.push_san('e4')
        engine = Mock()
        engine.analyse.return_value = [line(board, 'e5', 0)]
        parent = board.fen()
        board.push_san('h6')
        rater = MoveRater()
        self.assertIsNone(rater.rate(board, [line(board, 'd4', 100)]))
        rating = rater.rate(board, [line(board, 'd4', 100)], engine)
        self.assertEqual(engine.analyse.call_args.args[0].fen(), parent)
        self.assertEqual(rating.move.to_square, chess.H6)
        self.assertEqual(rating.label, 'Inaccuracy')
        self.assertEqual(rater.rate(board, [line(board, 'd4', 100)]), rating)
        engine.analyse.assert_called_once()

    def test_special_moves_anchor_to_destination(self):
        for fen, san, target in [
                ('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1', 'exd6', chess.D6),
                ('4k3/P7/8/8/8/8/8/4K3 w - - 0 1', 'a8=Q+', chess.A8),
                ('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'O-O', chess.G1)]:
            board = chess.Board(fen)
            engine = Mock()
            engine.analyse.return_value = [line(board, san, 0)]
            board.push_san(san)
            reply = board.san(next(iter(board.legal_moves)))
            rating = MoveRater().rate(board, [line(board, reply, 0)], engine)
            self.assertEqual(rating.move.to_square, target)


class BadgeDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def test_suggestion_text_uses_the_side_to_move(self):
        worker = app.EngineWorker(app.DEFAULTS.copy())
        results = []
        worker.result.connect(lambda lines, fen: results.append(lines[0]['score']))
        board = chess.Board()
        for san in 'e4 e5 Nf3 d6 Bc4 Bg4 Nc3 g6 Nxe5 Bxd1'.split():
            board.push_san(san)
        for move, distance in [('Bxf7+', 2), ('Ke7', -1), ('Nd5#', 1)]:
            worker._publish([mate_line(board, move, distance)], board, 0)
            board.push_san(move)
        self.assertEqual(results, ['Mate in 2', 'Mated in 1', 'Mate in 1'])

    def test_badges_use_source_pixels_with_transparent_corners(self):
        sheet = badge_sheet()
        self.assertEqual((sheet.width(), sheet.height()), (480, 360))
        self.assertTrue(sheet.hasAlphaChannel())
        self.assertLess(BADGES['Excellent'].x(), BADGES['Good'].x())
        move = chess.Move.from_uci('a7a8q')
        # A 143px square gives a 53px badge with no scaling.
        rect = QRect(0, 0, 143*8, 143*8)
        tile = badge_rect(rect, 'White', move.to_square)
        for label, source in BADGES.items():
            with self.subTest(label=label):
                pixmap = QPixmap(143, 143)
                pixmap.fill(Qt.GlobalColor.transparent)
                painter = QPainter(pixmap)
                try:
                    draw_badge(painter, rect, 'White', Rating(move, 'a8=Q', label))
                finally:
                    painter.end()
                rendered = pixmap.copy(tile).toImage()
                self.assertEqual(rendered.pixelColor(0, 0).alpha(), 0)
                self.assertEqual(rendered.pixelColor(26, 26).alpha(), 255)
                self.assertEqual(rendered, sheet.copy(source).toImage())

    def test_top_right_inside_all_squares(self):
        rect = QRect(16, 58, 488, 488)
        for orientation in ('White', 'Black'):
            for square in chess.SQUARES:
                display = 63-square if orientation == 'Black' else square
                tile = QRect(16+61*chess.square_file(display), 58+61*(7-chess.square_rank(display)), 61, 61)
                badge = badge_rect(rect, orientation, square)
                self.assertTrue(tile.contains(badge))
                self.assertGreater(badge.center().x(), tile.center().x())
                self.assertLess(badge.center().y(), tile.center().y())

    def test_mate_label_stays_on_board_and_clear_of_grade(self):
        metrics = QFontMetrics(self.qt.font())
        for side in (328, 488, 784):
            rect = QRect(0, 0, side, side)
            for orientation in ('White', 'Black'):
                for square in chess.SQUARES:
                    tile = badge_rect(rect, orientation, square)
                    box = mate_rect(rect, tile, metrics, 'White · Mate in 100')
                    self.assertTrue(rect.contains(box))
                    self.assertFalse(tile.intersects(box))

    def test_both_views_badge_toggle_and_stale_events(self):
        with patch.object(app,'BoardRecognizer'), patch.object(app,'AnalysisHotkey'), patch.object(app,'save_config'):
            panel = app.ControlPanel()
            try:
                panel.worker = Mock()
                panel.running = True
                panel.ratings.setChecked(True)
                board = chess.Board()
                move = board.push_san('e4')
                panel.recognizer.effective_orientation = 'Black'
                panel.recognizer.observe.return_value = app.Recognition(board, 1, 'OK', (0,0,640,640))
                panel.poll()
                views = (panel.overlay, panel.analysis_board)
                for label in BADGES:
                    rating = Rating(move, 'e4', label, chess.BLACK, 3)
                    panel.on_rating(rating, board.fen())
                    for view in views:
                        self.assertEqual(view.rating, rating)
                        image = QPixmap(view.size())
                        view.render(image)
                panel.ratings.setChecked(False)
                self.assertFalse(panel.cfg['show_ratings'])
                panel.worker.submit.assert_called_once()
                panel.ratings.setChecked(True)
                panel.recognizer.observe.return_value = app.Recognition(None, 0, 'Uncertain', None)
                panel.poll()
                panel.on_rating(rating, board.fen())
                self.assertTrue(all(v.rating is None for v in views))
            finally:
                panel.close()
