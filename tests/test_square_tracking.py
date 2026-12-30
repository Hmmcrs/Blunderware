"""Track chess with indistinguishable piece types and no sprite matcher."""
import unittest
from unittest.mock import Mock

import chess
import cv2
import numpy as np

from chess_analyzer import BoardRecognizer
from square_tracking import SquareFrame, follow
from tracking import PositionTracker


def disc_board(board, flipped=False, marks=False):
    image = np.empty((512, 512, 3), np.uint8)
    last = board.peek() if marks and board.move_stack else None
    for s in chess.SQUARES:
        rank, file = divmod(s, 8)
        r, c = (rank, 7-file) if flipped else (7-rank, file)
        tile = image[r*64:(r+1)*64, c*64:(c+1)*64]
        tile[:] = ((196, 159, 138), (140, 73, 52))[(r+c) % 2]
        if last and s in (last.from_square, last.to_square):
            tile[:] = (67, 200, 201)
        piece = board.piece_at(s)
        if piece:
            cv2.circle(tile, (32,32), 20, (245,)*3 if piece.color else (15,)*3, -1)
    return image


def make_observer():
    rec = BoardRecognizer.__new__(BoardRecognizer)
    rec.cfg = {'orientation':'Automatic'}
    rec.effective_orientation = 'White'
    rec.tracker = PositionTracker()
    rec.resync_requested = False
    rec.last_fingerprint = None
    rec._recover_from_art = Mock(side_effect=AssertionError('Tried to identify a piece'))
    return rec


class SquareTrackingTests(unittest.TestCase):
    def play(self, moves, flipped=False, marks=False, skip=None):
        rec = make_observer()
        board = chess.Board()
        for san in [None] + moves.split():
            if san:
                board.push_san(san)
                if skip == san:
                    continue
            image = disc_board(board, flipped, marks)
            rec._capture = lambda: (image, (0,0,512,512))
            self.assertIsNone(rec.observe().board)
            result = rec.observe()
            self.assertIsNotNone(result.board, (san,result.message))
            self.assertEqual(result.board.fen(), board.fen(), san)
            self.assertEqual(result.board.move_stack, board.move_stack)
            self.assertFalse(rec.tracker.history_unknown)
        rec._recover_from_art.assert_not_called()

    def test_only_discs_no_piece_shapes(self):
        for flipped in (False, True):
            with self.subTest(flipped=flipped):
                self.play('d4 d5 c4 dxc4 e4 e5 Nf3 exd4 Bxc4 Nc6 O-O Be6 Nbd2 Qd7 '
                          'Bb5 Rd8 Nb3 a6 Ne5 Qd6 Bxc6+ bxc6 Nd3 Bc4 Bf4 Qe6 Bxc7 '
                          'Bxb3 axb3 Rc8 Nf4 Qe7 Ba5 Qe5 Nd3 Qb5 Re1 Nh6',
                          flipped=flipped, marks=flipped)

    def test_en_passant_and_missing_observation(self):
        self.play('e4 a6 e5 d5 exd6', marks=True, skip='a6')
        self.play('e4 d5 exd5 Qxd5', skip='d5')

    def test_promotion_cannot_be_inferred(self):
        before = chess.Board('4k3/P7/8/8/8/8/8/4K3 w - - 0 1')
        after = before.copy()
        after.push_san('a8=N')
        old = SquareFrame(disc_board(before)).ordered('White')
        frame = SquareFrame(disc_board(after))
        self.assertIsNone(follow(before, old, frame, 'White', [(1,0),(0,0)]))

    def test_capture_requires_visible_replacement(self):
        board = chess.Board()
        for san in ('e4','d5'):
            board.push_san(san)
        old = SquareFrame(disc_board(board)).ordered('White')
        board_image = disc_board(board)
        # Lifting the e4 pawn alone must not suggest exd5.
        board_image[4*64:5*64,4*64:5*64] = board_image[4*64:5*64,2*64:3*64]
        self.assertIsNone(follow(board, old, SquareFrame(board_image), 'White', []))
        before = board.copy()
        capture = board.push_san('exd5')
        self.assertEqual(follow(before, old,
                                SquareFrame(disc_board(board)), 'White', []),
                         ('White', (capture,)))

    def test_return_to_start_keeps_history(self):
        self.play('Nf3 Nf6 Ng1 Ng8 e4')

    def test_drag_and_move_target_dot(self):
        board = chess.Board()
        rec = make_observer()
        image = disc_board(board)
        rec._capture = lambda: (image, (0,0,512,512))
        rec.observe()
        rec.observe()
        old = rec._reference[1]
        image[6*64:7*64,4*64:5*64] = image[4*64:5*64,4*64:5*64]
        cv2.circle(image, (288,288), 10, (77,)*3, -1)
        self.assertIsNone(follow(board,old,SquareFrame(image),'White',[]))
        cv2.circle(image, (288,298), 20, (245,)*3, -1)
        self.assertIsNone(rec.observe().board)
        board.push_san('e4')
        image = disc_board(board)
        self.assertIsNone(rec.observe().board)
        self.assertEqual(rec.observe().board.fen(), board.fen())
