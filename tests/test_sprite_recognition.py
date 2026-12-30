"""Synthetic sprite checks; these need no additional screenshots from the user."""
import importlib.util
import unittest
from pathlib import Path

import cv2
import numpy as np

if importlib.util.find_spec("chess") is None:
    raise unittest.SkipTest("Install requirements.txt to run recognizer integration tests")

from chess_analyzer import BoardRecognizer
import chess
from tracking import PositionTracker

ROOT = Path(__file__).resolve().parents[1]

class SpriteRecognitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recognizer = BoardRecognizer.__new__(BoardRecognizer)
        cls.recognizer.templates = {}
        for symbol in "KQRBNPkqrbnp":
            name = ("w" if symbol.isupper() else "b") + symbol.lower() + ".png"
            image = cv2.imread(str(ROOT / "assets" / "pieces" / name), cv2.IMREAD_UNCHANGED)
            if image is not None:
                cls.recognizer.templates[symbol] = image

    def make_square(self, symbol, color):
        size = 80
        tile = np.full((size, size, 3), color, dtype=np.uint8)
        if symbol is None:
            return tile
        rgba = cv2.resize(self.recognizer.templates[symbol], (size, size), interpolation=cv2.INTER_AREA)
        alpha = rgba[:, :, 3:4].astype(np.float32) / 255
        tile = (rgba[:, :, :3] * alpha + tile * (1-alpha)).astype(np.uint8)
        return tile

    def test_all_twelve_piece_sprites_on_both_square_colors(self):
        self.assertEqual(len(self.recognizer.templates), 12)
        for symbol in "KQRBNPkqrbnp":
            for color in ((89, 143, 116), (210, 239, 238)):
                with self.subTest(piece=symbol, square=color):
                    piece, confidence = self.recognizer._classify_square(self.make_square(symbol, color))
                    self.assertEqual(piece, symbol)
                    self.assertGreaterEqual(confidence, .40)

    def test_empty_squares_are_not_misread_as_pieces(self):
        for color in ((89, 143, 116), (210, 239, 238)):
            piece, _ = self.recognizer._classify_square(self.make_square(None, color))
            self.assertEqual(piece, ".")

    def render_position(self, board):
        rows=[]
        for rank in range(7,-1,-1):
            row=[]
            for file in range(8):
                color=(89,143,116) if (file+rank)%2==0 else (210,239,238)
                piece=board.piece_at(chess.square(file,rank))
                row.append(self.make_square(piece.symbol() if piece else None,color))
            rows.append(np.concatenate(row,axis=1))
        return np.concatenate(rows,axis=0)

    def assert_position_recognized(self, board):
        image=self.render_position(board)
        observed=[]
        for screen_rank in range(8):
            row=[]
            for file in range(8):
                cell=image[screen_rank*80:(screen_rank+1)*80,file*80:(file+1)*80]
                symbol,_=self.recognizer._classify_square(cell)
                row.append(symbol)
            observed.append(row)
        for rank in range(8):
            for file in range(8):
                symbol=observed[7-rank][file]
                expected=board.piece_at(chess.square(file,rank))
                self.assertEqual(symbol,expected.symbol() if expected else ".")

    def test_synthetic_start_and_special_rule_positions(self):
        # These are generated from legal boards and the captured piece sprites;
        # they exercise vision without requiring the user to capture rare moves.
        self.assert_position_recognized(chess.Board())
        castle=chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        self.assert_position_recognized(castle)
        ep=chess.Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1")
        self.assert_position_recognized(ep)
        promotion=chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        self.assert_position_recognized(promotion)

    def test_capture_pipeline_highlights_resize_and_black_orientation(self):
        for orientation in ('White','Black','Automatic'):
            rec=BoardRecognizer.__new__(BoardRecognizer)
            rec.templates=self.recognizer.templates
            rec.tracker=PositionTracker()
            rec.cfg={'orientation':orientation}
            rec.resync_requested=False
            rec.effective_orientation='White'
            rec.last_fingerprint=None
            board=chess.Board()
            for san in (None,'e4','e5','Nf3','Nc6','Bb5','a6'):
                last=None
                if san:
                    last=board.parse_san(san); board.push(last)
                image=self.render_position(board)
                if last:
                    for square in (last.from_square,last.to_square):
                        r=7-chess.square_rank(square); c=chess.square_file(square)
                        # Actual captured green/yellow last-move backgrounds.
                        color=(80,205,190) if (r+c)%2 else (135,250,250)
                        p=board.piece_at(square)
                        image[r*80:(r+1)*80,c*80:(c+1)*80]=self.make_square(p.symbol() if p else None,color)
                if orientation=='Black':
                    image=np.concatenate([np.concatenate([image[r*80:(r+1)*80,c*80:(c+1)*80]
                                                        for c in range(7,-1,-1)],axis=1)
                                          for r in range(7,-1,-1)],axis=0)
                # Non-divisible board width reproduces real crop rounding.
                image=cv2.resize(image,(787,787),interpolation=cv2.INTER_LINEAR)
                rec._capture=lambda: (image,(0,0,787,787))
                rec.observe()
                result=rec.observe()
                self.assertIsNotNone(result.board,(orientation,san,result.message))
                self.assertEqual(result.board.fen(),board.fen())

    def test_brushed_board_with_shading_and_corner_rivets(self):
        board = chess.Board()
        rec = BoardRecognizer.__new__(BoardRecognizer)
        rec.templates = {}
        rec.cfg = {'orientation':'Automatic'}
        rec.effective_orientation = 'White'
        rec.tracker = PositionTracker()
        rec.resync_requested = False
        rec.last_fingerprint = None
        for san in (None, 'e4', 'c5', 'Nf3'):
            if san:
                board.push_san(san)
            image = np.empty((640,640,3), np.uint8)
            for r in range(8):
                for c in range(8):
                    base, step = (110,4) if (r+c)%2 else (210,10)
                    shade = ((r+3*c)%8 - 3)*step
                    piece = board.piece_at(chess.square(c,7-r))
                    symbol = piece.symbol() if piece else None
                    tile = self.make_square(symbol, (base+shade,)*3)
                    tile = (tile.astype(int) + (np.arange(80)%7-3)[None,:,None]).clip(0,255).astype(np.uint8)
                    for y in (4,75):
                        for x in (4,75):
                            cv2.circle(tile,(x,y),3,(145,)*3,-1)
                            cv2.circle(tile,(x,y),2,(245,)*3,-1)
                    image[r*80:(r+1)*80,c*80:(c+1)*80] = tile
            screen = np.full((834,834,3), 44, np.uint8)
            screen[7:829,7:829] = cv2.resize(image,(822,822))
            rect = BoardRecognizer._find_board(screen)
            self.assertEqual(rect, (7,7,822,822))
            rec._capture = lambda: (screen[7:829,7:829], rect)
            rec.observe()
            result = rec.observe()
            self.assertIsNotNone(result.board, (san,result.message))
            self.assertEqual(result.board.fen(), board.fen())

    def test_promotion_picker_waits_then_recovers_choice_or_cancel(self):
        fen = '2q1rn1k/4PQ2/p5pB/1p4N1/8/2b4P/P4PB1/4R1K1 w - - 8 36'
        for side in ('White', 'Black'):
            for choice in (None, 'q', 'r', 'b', 'n'):
                rec = BoardRecognizer.__new__(BoardRecognizer)
                rec.cfg = {'orientation':side}
                rec.effective_orientation = side
                rec.tracker = PositionTracker()
                rec.tracker.board = chess.Board(fen)
                rec.templates = self.recognizer.templates
                rec.last_fingerprint = fen
                rec.resync_requested = False
                def render(board):
                    image = self.render_position(board)
                    if side == 'Black':
                        image = image.reshape(8,80,8,80,3)[::-1,:,::-1].reshape(640,640,3)
                    return image
                image = render(rec.tracker.board)
                rec._capture = lambda: (image, (0,0,640,640))
                if side == 'White':
                    image[:320,400:480] = 255
                else:
                    image[-320:,160:240] = 255
                for _ in range(3):
                    self.assertEqual(rec.observe().message, 'Waiting for promotion choice')
                    self.assertEqual(rec.tracker.board.fen(), fen)
                after = chess.Board(fen)
                if choice:
                    after.push(chess.Move.from_uci('e7f8'+choice))
                image = render(after)
                self.assertIsNone(rec.observe().board)
                self.assertEqual(rec.observe().board.fen(), after.fen())

    def test_detector_rejects_larger_square_and_tracks_real_board_bounds(self):
        board=self.render_position(chess.Board())
        screen=np.full((1100,1800,3),28,dtype=np.uint8)
        # A larger non-board square used to win the largest-contour search.
        cv2.rectangle(screen,(900,30),(1700,830),(245,245,245),4)
        screen[121:761,91:731]=board
        rect=BoardRecognizer._find_board(screen)
        self.assertIsNotNone(rect)
        x,y,w,h=rect
        self.assertLessEqual(abs(x-91),2)
        self.assertLessEqual(abs(y-121),2)
        self.assertLessEqual(abs(w-640),2)
        self.assertLessEqual(abs(h-640),2)
        # Cropping off a row must be rejected instead of feeding shifted pieces.
        self.assertLess(BoardRecognizer._grid_quality(board[40:600,40:600]),.78)
        shifted=np.full_like(board,28)
        shifted[:560]=board[80:]
        self.assertLess(BoardRecognizer._grid_quality(shifted),.90)
        self.assertIsNone(BoardRecognizer._find_board(np.full((800,800,3),116,dtype=np.uint8)))

    def test_move_target_marks_are_not_accepted_as_pawns(self):
        for color in ((89,143,116),(210,239,238)):
            tile=self.make_square(None,color)
            cv2.circle(tile,(40,40),15,(65,95,65),4)
            symbol,_=self.recognizer._classify_square(tile)
            self.assertIn(symbol,('.', '?'))

    def test_reported_f4_position_recovers_after_losing_history(self):
        board=chess.Board('r4k2/1ppb3p/p1n4N/7p/1b3p2/1P2Pp2/PBP2RPP/R5K1 w - - 0 1')
        self.assertTrue(board.is_valid())
        image=self.render_position(board)
        # Reproduce the highlighted f5-f4 move and coordinate labels at the
        # screenshot's board size. These are synthetic pixels, not the attachment.
        for square,color in ((chess.F5,(135,250,250)),(chess.F4,(55,199,182))):
            r=7-chess.square_rank(square); c=chess.square_file(square)
            piece=board.piece_at(square)
            image[r*80:(r+1)*80,c*80:(c+1)*80]=self.make_square(piece.symbol() if piece else None,color)
        for r in range(8):
            cv2.putText(image,str(8-r),(4,r*80+16),cv2.FONT_HERSHEY_SIMPLEX,.4,(85,149,116),1)
        for c in range(8):
            cv2.putText(image,chr(97+c),(c*80+67,636),cv2.FONT_HERSHEY_SIMPLEX,.4,(210,239,238),1)
        image=cv2.resize(image,(774,774),interpolation=cv2.INTER_LINEAR)
        screen=np.full((913,872,3),48,dtype=np.uint8)
        screen[71:845,73:847]=image
        bounds=BoardRecognizer._find_board(screen)
        self.assertIsNotNone(bounds)
        x,y,w,h=bounds
        crop=screen[y:y+h,x:x+w]
        rec=BoardRecognizer.__new__(BoardRecognizer)
        rec.templates=self.recognizer.templates; rec.tracker=PositionTracker()
        rec.cfg={'orientation':'White'}; rec.effective_orientation='White'
        rec.resync_requested=False; rec.last_fingerprint=None
        rec._capture=lambda:(crop,bounds)
        rec.observe(); rec.observe(); result=rec.observe()
        self.assertIsNotNone(result.board,result.message)
        self.assertEqual(result.board.board_fen(),board.board_fen())
        self.assertEqual(result.board.turn,chess.WHITE)

    def test_actual_queen_f3_failure_capture_and_skipped_move_recovery(self):
        import json
        fixture=ROOT/'tests'/'fixtures'
        image=cv2.imread(str(fixture/'queen_f3.png'))
        details=json.loads((fixture/'queen_f3.json').read_text())
        rec=BoardRecognizer.__new__(BoardRecognizer)
        rec.templates=self.recognizer.templates
        rec.tracker=PositionTracker()
        rec.tracker.board=chess.Board(details['tracked_fen'])
        rec.cfg={'orientation':'White'}; rec.effective_orientation='White'
        rec.resync_requested=False; rec.last_fingerprint=None
        rec._capture=lambda:(image,tuple(details['region']))
        expected=rec.tracker.board.copy()
        expected.push_san('Qf3'); expected.push_san('f5')
        rec.observe(); result=rec.observe()
        self.assertIsNotNone(result.board,result.message)
        self.assertEqual(result.board.fen(),expected.fen())
        self.assertFalse(rec.tracker.history_unknown)
        # Starting here without the earlier moves must also recover using the
        # visible f6-f5 highlights, with White to move.
        rec.tracker=PositionTracker(); rec.last_fingerprint=None
        rec.observe(); rec.observe(); result=rec.observe()
        self.assertIsNotNone(result.board,result.message)
        self.assertEqual(result.board.board_fen(),expected.board_fen())
        self.assertEqual(result.board.turn,chess.WHITE)

    def test_unchanged_fast_path_still_detects_changed_pixels_and_settings(self):
        import json
        from unittest.mock import patch
        fixture=ROOT/'tests'/'fixtures'
        image=cv2.imread(str(fixture/'queen_f3.png'))
        details=json.loads((fixture/'queen_f3.json').read_text())
        rec=BoardRecognizer.__new__(BoardRecognizer)
        rec.templates=self.recognizer.templates; rec.tracker=PositionTracker()
        rec.tracker.board=chess.Board(details['tracked_fen'])
        rec.cfg={'orientation':'White'};rec.effective_orientation='White'
        rec.resync_requested=False;rec.last_fingerprint=None
        rec._capture=lambda:(image,tuple(details['region']))
        rec.observe();rec.observe()
        with patch.object(rec,'_grid_quality',wraps=rec._grid_quality) as grid:
            self.assertEqual(rec.observe().message,'Position unchanged')
            grid.assert_not_called()
            rec.resync_requested=True
            rec.observe()
            self.assertTrue(grid.called)
        changed=np.full_like(image,30)
        rec._capture=lambda:(changed,tuple(details['region']))
        observation=rec.observe()
        self.assertIsNone(observation.board)
        self.assertIn('obscured',observation.message)

if __name__ == "__main__":
    unittest.main()
