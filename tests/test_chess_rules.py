import unittest
import importlib.util
if importlib.util.find_spec("chess") is None:
    raise unittest.SkipTest("Install requirements.txt to run chess rule tests")
import chess

class ChessRulesTests(unittest.TestCase):
    def test_standard_position_and_castling(self):
        b=chess.Board(); self.assertTrue(b.is_valid())
        b.push_san("Nf3"); b.push_san("Nf6"); b.push_san("g3"); b.push_san("g6")
        b.push_san("Bg2"); b.push_san("Bg7"); b.push_san("O-O")
        self.assertFalse(b.has_kingside_castling_rights(chess.WHITE))
    def test_en_passant_and_promotion(self):
        b=chess.Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1")
        self.assertTrue(b.is_legal(chess.Move.from_uci("e5d6")))
        b=chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        self.assertTrue(b.is_legal(chess.Move.from_uci("a7a8q")))
    def test_san_and_mate_score(self):
        b=chess.Board(); move=b.parse_san("e4")
        self.assertEqual(b.san(move),"e4")
        self.assertFalse(chess.Board().is_checkmate())

if __name__=="__main__": unittest.main()
