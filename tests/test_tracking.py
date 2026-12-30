import unittest
import chess
from tracking import PositionTracker


class TrackingTests(unittest.TestCase):
    def feed(self, tracker, board, highlights=(), turn=None):
        result = None
        for _ in range(3):
            result = tracker.update(tracker.placement(board), highlights, turn)
        return result

    def test_every_move_of_capture_and_castling_game(self):
        tracker = PositionTracker()
        board = chess.Board()
        moves = 'd4 d5 c4 dxc4 e4 e5 Nf3 exd4 Bxc4 Nc6 O-O Be6 Nbd2 Qd7 Bb5 Rd8 Nb3 a6 Ne5 Qd6 Bxc6+ bxc6 Nd3 Bc4 Bf4 Qe6 Bxc7 Bxb3 axb3 Rc8 Nf4 Qe7 Ba5 Qe5 Nd3 Qb5 Re1 Nh6'.split()
        for san in moves:
            move = board.parse_san(san)
            board.push(move)
            result = self.feed(tracker, board, (move.from_square, move.to_square))
            self.assertIsNotNone(result.board, (san, result.message))
            self.assertEqual(result.board.fen(), board.fen())
        self.assertFalse(tracker.history_unknown)

    def test_skipped_frame_preserves_rule_history(self):
        tracker = PositionTracker()
        board = chess.Board()
        board.push_san('e4'); board.push_san('d5')
        result = self.feed(tracker, board)
        self.assertEqual(result.board.fen(), board.fen())
        self.assertFalse(tracker.history_unknown)

    def test_long_gap_recovers_snapshot(self):
        tracker = PositionTracker()
        board = chess.Board()
        for san in ('e4', 'e5', 'Nf3', 'Nc6', 'Bb5', 'a6'):
            move = board.parse_san(san); board.push(move)
        result = self.feed(tracker, board, (move.from_square, move.to_square))
        self.assertEqual(result.board.board_fen(), board.board_fen())
        self.assertEqual(result.board.turn, board.turn)
        self.assertTrue(tracker.history_unknown)
        self.assertFalse(result.board.castling_rights)

    def test_manual_turn_recovers_without_any_highlights(self):
        tracker = PositionTracker()
        board = chess.Board()
        for san in ('e4', 'e5', 'Nf3', 'Nc6'):
            board.push_san(san)
        self.assertIsNone(self.feed(tracker, board).board)
        recovered = self.feed(tracker, board, turn=chess.WHITE)
        self.assertEqual(recovered.board.board_fen(), board.board_fen())

    def test_ambiguous_highlights_do_not_guess_turn(self):
        tracker = PositionTracker()
        board = chess.Board()
        for san in ('e4', 'e5', 'Nf3', 'Nc6'):
            board.push_san(san)
        result = self.feed(tracker, board, (chess.B8,chess.C6,chess.F3))
        self.assertIsNone(result.board)
        self.assertIn('Side to move', result.message)

    def test_animation_and_unknown_cell_cannot_advance_history(self):
        tracker = PositionTracker()
        board = chess.Board(); board.push_san('e4')
        result = tracker.update(tracker.placement(board))
        self.assertIsNone(result.board)
        partial = list(tracker.placement(board)); partial[chess.E4] = '?'
        self.assertIsNone(tracker.update(partial).board)
        self.assertEqual(tracker.board.fen(), chess.Board().fen())

    def test_special_moves_and_new_game_reset(self):
        for fen, san in [('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1','exd6'),
                         ('4k3/P7/8/8/8/8/8/4K3 w - - 0 1','a8=Q+'),
                         ('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1','O-O')]:
            with self.subTest(move=san):
                tracker=PositionTracker(); tracker.board=chess.Board(fen)
                board=tracker.board.copy(); board.push_san(san)
                result=self.feed(tracker,board)
                self.assertEqual(result.board.fen(),board.fen())
                self.assertEqual(self.feed(tracker,chess.Board()).board.fen(),chess.Board().fen())

if __name__ == '__main__':
    unittest.main()
