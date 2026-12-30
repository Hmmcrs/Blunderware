"""Chess.com screen observer and Stockfish analysis overlay.

Recognition intentionally fails closed: a visual board is not considered a valid
position until the image classifier has adequate confidence and legal continuity.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
import ctypes
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import chess
import chess.engine
from tracking import PositionTracker
from square_tracking import SquareFrame, follow
from visual_theme import OpeningTheme, normalized_cells
from hotkey import AnalysisHotkey
from client_ui import apply_theme, build_control_panel
from mirror_board import AnalysisBoard, draw_badge, suggestion_arrows
from move_arrows import COLORS, draw_arrows, score_panel
from move_ratings import MoveRater
import cv2
import mss
import numpy as np
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QRect
from PySide6.QtGui import QColor, QPainter, QFont, QIcon
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QSpinBox, QVBoxLayout, QWidget, QMessageBox, QSystemTrayIcon, QMenu)

ROOT = Path(__file__).resolve().parent
FROZEN = getattr(sys, 'frozen', False)
EXE_DIR = Path(sys.executable).resolve().parent if FROZEN else ROOT
# Single-file builds extract their resources to a temporary directory.
# Never store settings there or load an adjacent engine from Downloads.
SINGLE_FILE = FROZEN and ROOT != EXE_DIR / '_internal'
INSTALLED = FROZEN and (EXE_DIR / 'Uninstall.exe').is_file()
APP_DIR = EXE_DIR
if SINGLE_FILE or INSTALLED:
    APP_DIR = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Blunderware'
    APP_DIR.mkdir(parents=True, exist_ok=True)
BUNDLED_ENGINE = (ROOT if SINGLE_FILE else EXE_DIR) / "engines" / "stockfish" / "stockfish-windows-x86-64-universal.exe"
CONFIG_PATH = APP_DIR / "config.json"
LOG_PATH = APP_DIR / "analyzer.log"
logging.basicConfig(filename=LOG_PATH, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

DEFAULTS = {"stockfish_path": "", "depth": 16, "multipv": 3,
            "separate_board": False, "show_ratings": True, "theme": "Silver",
            "engine_threads": min(4,max(1,(os.cpu_count() or 1)-2)), "hash_mb": 128,
            "think_time": 2.5, "opacity": 0.82, "orientation": "Automatic", "show_arrows": True,
            "show_evaluations": True, "board_region": None, "poll_ms": 20,
            "confidence_threshold": 0.40}

def load_config():
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {**DEFAULTS, **data}
    except FileNotFoundError:
        return DEFAULTS.copy()
    except Exception:
        logging.exception("Could not load config; using defaults")
        return DEFAULTS.copy()

def save_config(cfg):
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

def engine_path(cfg):
    """Keep the bundled choice portable and retain temporarily missing overrides."""
    override = cfg.get("stockfish_path")
    if override and Path(override).is_file():
        return Path(override).resolve()
    return BUNDLED_ENGINE

def launch_engine(path):
    """Keep the UCI pipes, without opening a console for the Windows engine."""
    options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
    return chess.engine.SimpleEngine.popen_uci(str(path), **options)

@dataclass
class Recognition:
    board: Optional[chess.Board]
    confidence: float
    message: str
    rect: Optional[tuple[int, int, int, int]]

class BoardRecognizer:
    """Track visible square changes, with piece recognition for recovery."""
    def __init__(self, cfg):
        self.cfg = cfg
        self.sct = mss.mss()
        self.last_fingerprint = None
        self.tracker = PositionTracker()
        self.effective_orientation = "White"
        self.resync_requested = False
        self.diagnostics_enabled = True
        self._failure_frames = 0
        self._theme = None
        self._theme_attempt = None
        self._opening = None
        self._reference = None
        self.templates = {}
        for symbol in "KQRBNPkqrbnp":
            filename = ("w" if symbol.isupper() else "b") + symbol.lower() + ".png"
            path = ROOT / "assets" / "pieces" / filename
            if path.exists():
                rgba = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
                if rgba is not None and rgba.shape[2] == 4:
                    # cv2.imread already returns BGRA channel order.
                    self.templates[symbol] = rgba

    def _capture(self):
        region = self.cfg.get("board_region")
        if region:
            mon = {"left": int(region[0]), "top": int(region[1]),
                   "width": int(region[2]), "height": int(region[3])}
            return np.asarray(self.sct.grab(mon))[:, :, :3], tuple(region)
        cached=getattr(self,"_board_rect",None)
        if cached:
            x,y,w,h=cached
            try:
                image=np.asarray(self.sct.grab(dict(left=x,top=y,width=w,height=h)))[:,:,:3]
                # observe() validates changed images. An unchanged verified
                # image can bypass duplicate grid and sprite processing.
                return image,cached
            except Exception:
                logging.debug("Cached board no longer on screen",exc_info=True)
            self._board_rect=None
        # Multi-monitor capture; locate a near-square board using edge density.
        monitors = self.sct.monitors[1:]
        for mon in monitors:
            image = np.asarray(self.sct.grab(mon))[:, :, :3]
            rect = self._find_board(image)
            if rect:
                x, y, w, h = rect
                self._board_rect=(mon["left"]+x, mon["top"]+y, w, h)
                return image[y:y+h, x:x+w], self._board_rect
        return None, None

    @staticmethod
    def _grid_quality(image, highlights=None, menus=None):
        """Require alternating square backgrounds across the entire 8x8 grid."""
        h,w=image.shape[:2]
        if min(h,w)<200 or abs(h-w)>max(h,w)*.025:return 0.0
        colors=[]
        for r in range(8):
            for c in range(8):
                cell=image[r*h//8:(r+1)*h//8,c*w//8:(c+1)*w//8]
                # Sample the side margins, clear of corner rivets, labels
                # and the thin border surrounding textured squares.
                k=max(2,min(cell.shape[:2])//16)
                pixels=np.concatenate([cell[3*k:-3*k,k:2*k].reshape(-1,3),
                                       cell[3*k:-3*k,-2*k:-k].reshape(-1,3)])
                colors.append(np.median(pixels,axis=0))
        colors=np.array(colors)
        parity=np.array([(r+c)%2 for r in range(8) for c in range(8)])
        centers=[np.median(colors[parity==p],axis=0) for p in (0,1)]
        separation=np.linalg.norm(centers[0]-centers[1])
        if separation<45:return 0.0
        if menus is not None:
            # The promotion chooser replaces alternating square backgrounds
            # with a continuous panel extending inward from the last rank.
            grid=colors.reshape(8,8,3)
            for edge,rows in ((0,grid[:3]),(7,grid[::-1][:3])):
                for col in range(8):
                    if np.linalg.norm(rows[:,col]-rows[0,col],axis=1).max()<min(32,separation*.45):
                        menus.append((edge,col))
        distances=np.linalg.norm(colors-np.array(centers)[parity],axis=1)
        # A brushed finish can vary across the board. Estimate its spread
        # robustly so two highlighted squares cannot inflate the tolerance.
        spread=max(np.median(distances[parity==p]) for p in (0,1))
        tolerance=max(35,min(.45*separation,3*spread))
        if highlights is not None:
            # Only a single contrasting pair can indicate a last move.
            changed = [divmod(i, 8) for i, d in enumerate(distances) if d >= tolerance]
            if len(changed) == 2:
                highlights.extend(changed)
        return float(np.mean(distances<tolerance))

    @staticmethod
    def _find_board(image):
        # Inspect color boundaries at native resolution. Two different square
        # colors can have identical brightness in a grayscale edge detector.
        mask=np.zeros(image.shape[:2],dtype=np.uint8)
        if min(mask.shape)<240:return None
        for dst, current, neighbor in ((mask[:,1:],image[:,1:],image[:,:-1]),
                                       (mask[1:],image[1:],image[:-1])):
            dst |= ~cv2.inRange(cv2.absdiff(current,neighbor),(0,0,0),(17,17,17))
        mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        contours,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        candidates=[]
        for contour in contours:
            x,y,w,h=cv2.boundingRect(contour)
            # The far border is the first pixel outside the board.
            if x+w<image.shape[1]:w-=1
            if y+h<image.shape[0]:h-=1
            if min(w,h)>=240 and abs(w-h)<=max(w,h)*.025:
                quality=BoardRecognizer._grid_quality(image[y:y+h,x:x+w])
                if quality>=.90:candidates.append((w*h,x,y,w,h))
        if candidates:
            return max(candidates)[1:]
        h, w = image.shape[:2]
        scale = min(1.0, 1000 / max(h, w))
        small = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 130)
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []
        for c in contours:
            x, y, cw, ch = cv2.boundingRect(c)
            ratio = cw / max(ch, 1)
            area = cw * ch
            if 0.90 < ratio < 1.10 and min(cw, ch) > 240 * scale and area > (240*scale)**2:
                candidates.append((area, x, y, cw, ch))
        if not candidates:
            return None
        inv = 1 / scale
        for _,x,y,cw,ch in sorted(candidates,reverse=True):
            x,y,cw,ch=(int(v*inv) for v in (x,y,cw,ch))
            if BoardRecognizer._grid_quality(image[y:y+ch,x:x+cw])>=.90:
                return x,y,cw,ch
        return None

    def _classify_square(self, cell):
        """Classify the square using the bundled piece templates."""
        cell_h, cell_w = cell.shape[:2]
        size = min(cell_h, cell_w)
        if size < 16: return "?", 0.0
        if not self.templates: return "?", 0.0
        # Coordinate labels and move highlights can create edges on otherwise
        # empty squares. Detect substantial foreground area instead of using
        # a raw edge-count threshold.
        strip=max(3,size//10)
        corners=np.concatenate((cell[:strip,:strip].reshape(-1,3),
                                cell[:strip,-strip:].reshape(-1,3),
                                cell[-strip:,:strip].reshape(-1,3),
                                cell[-strip:,-strip:].reshape(-1,3)),axis=0)
        background=np.median(corners,axis=0)
        foreground=np.linalg.norm(cell.astype(np.float32)-background,axis=2)>48
        occupied=float(foreground.mean())>.055
        if not occupied:return ".",.92
        # Compare the entire composited silhouette, including its transparent
        # surroundings. Median error over opaque pixels made similar pieces tie.
        sample=cv2.resize(cell,(64,64),interpolation=cv2.INTER_AREA).astype(np.float32)
        scores=[]
        composites={}
        cache=getattr(self,"_sprite_cache",None)
        if cache is None:
            cache={symbol:cv2.resize(sprite,(64,64),interpolation=cv2.INTER_AREA).astype(np.float32)
                   for symbol,sprite in self.templates.items()}
            self._sprite_cache=cache
        for symbol,sprite in cache.items():
            alpha=sprite[:,:,3:4]/255.0
            expected=sprite[:,:,:3]*alpha+background*(1-alpha)
            composites[symbol]=expected
            # Exclude the border where rank/file coordinate labels appear.
            diff=np.mean(np.abs(sample[5:59,5:59]-expected[5:59,5:59]))
            scores.append((float(diff),symbol))
        scores.sort()
        # CSS squares can span fractional physical pixels. Resampling a 96/97px
        # cell to 64px can move the piece outline by one pixel in each axis.
        # Keep strict error limits but align the best candidate silhouettes first.
        if scores[0][0]>8 or scores[1][0]-scores[0][0]<3:
            aligned=[]
            for _,candidate in scores[:3]:
                expected=composites[candidate]
                variants=[(float(np.mean(np.abs(sample[5:59,5:59]-
                           np.roll(expected,(dy,dx),(0,1))[5:59,5:59]))),dy,dx)
                          for dy in (-1,0,1) for dx in (-1,0,1)]
                error,dy,dx=min(variants)
                composites[candidate]=np.roll(expected,(dy,dx),(0,1))
                aligned.append((error,candidate))
            scores=sorted(aligned+scores[3:])
        best,symbol=scores[0]
        margin=scores[1][0]-best
        if best>18 or margin<1.0:return "?",.15
        expected=composites[symbol]
        observed_mask=np.linalg.norm(sample[5:59,5:59]-background,axis=2)>48
        expected_mask=np.linalg.norm(expected[5:59,5:59]-background,axis=2)>48
        union=np.count_nonzero(observed_mask|expected_mask)
        overlap=np.count_nonzero(observed_mask&expected_mask)/max(1,union)
        if overlap<.50:return "?",.15
        return symbol,min(.99,.75+margin/40)

    def _read_tiles(self, tiles, classify):
        matrix, confidences = [], []
        cells=getattr(self,"_cell_cache",{})
        for r in range(8):
            row=[]
            for c in range(8):
                cell=tiles[r][c]
                previous=cells.get((r,c))
                if previous is not None and np.array_equal(previous[0],cell):
                    piece,conf=previous[1:]
                else:
                    piece,conf=classify(cell)
                    cells[(r,c)]=(cell.copy(),piece,conf)
                row.append(piece); confidences.append(conf)
            matrix.append(row)
        self._cell_cache=cells
        return matrix, confidences

    def _read_position(self, image, tiles, orient):
        theme = getattr(self, '_theme', None)
        if theme is None:
            result = self._read_tiles(tiles, self._classify_square)
        else:
            normalized = normalized_cells(image)
            result = self._read_tiles(normalized, theme.classify)
        if not any('?' in row for row in result[0]):
            return result
        # Try learning only from a new, complete start. Do not retry on
        # each timer tick during an animation or a midgame obstruction.
        if theme is None:
            normalized = normalized_cells(image)
        attempted = getattr(self, '_theme_attempt', None)
        if attempted is not None and attempted[0] == orient and np.array_equal(attempted[1], normalized):
            return result
        self._theme_attempt = (orient, normalized.copy())
        learned = OpeningTheme.learn(normalized, orient)
        if learned is None:
            return result
        self._theme = learned
        self._cell_cache = {}
        self._theme_attempt = None
        return self._read_tiles(normalized, learned.classify)

    def _recover_from_art(self, image, orient):
        sq = len(image)/8
        tiles=[[image[int(r*sq):int((r+1)*sq),int(c*sq):int((c+1)*sq)]
                for c in range(8)] for r in range(8)]
        # Select the original full-resolution matcher from the clean start,
        # never from a drag, popup or other partially obscured position.
        if getattr(self, '_opening', None) is not None:
            cells, side = self._opening
            back = cells[7] if side == 'White' else cells[0, ::-1]
            native = all(self._classify_square(tile)[0] == symbol
                         for tile, symbol in zip(back, 'RNBQKBNR'))
            self._theme = None if native else OpeningTheme.learn(cells, side)
            self._opening = None
            self._cell_cache = {}
            self._theme_attempt = None
        matrix, confidences = self._read_position(image, tiles, orient)
        if orient=="Automatic":
            # Prefer the orientation that matches known history (or a legal next
            # position). Initial board and later flips are handled identically.
            white=tuple(matrix[7-r][c] for r in range(8) for c in range(8))
            black=white[::-1]
            candidates=[self.tracker.board,chess.Board()]
            for move in self.tracker.board.legal_moves:
                board=self.tracker.board.copy(); board.push(move); candidates.append(board)
            white_match=any(white==PositionTracker.placement(b) for b in candidates)
            black_match=any(black==PositionTracker.placement(b) for b in candidates)
            if white_match!=black_match: self.effective_orientation="White" if white_match else "Black"
            orient=self.effective_orientation
        if orient=="Black":matrix=[row[::-1] for row in matrix[::-1]]
        symbols=tuple(matrix[7-r][c] for r in range(8) for c in range(8))
        return symbols, orient, float(np.mean(confidences))

    def observe(self):
        image, rect = self._capture()
        if image is None: return Recognition(None, 0.0, "Detecting board…", None)
        captured=image
        capture_key=(rect,self.cfg.get("orientation"),self.cfg.get("recovery_turn"))
        previous=getattr(self,"_verified_image",None)
        if (self.last_fingerprint and not self.resync_requested and previous is not None
                and capture_key==getattr(self,"_verified_capture_key",None)
                and np.array_equal(previous,image)):
            self.tracker.key=None; self.tracker.frames=0
            return Recognition(None,1.0,"Position unchanged",rect)
        highlights=[]
        menus=[]
        quality=self._grid_quality(image, highlights, menus)
        if menus and quality>=.90:
            targets={chess.square(7-c,r) if self.effective_orientation=="Black" else chess.square(c,7-r)
                     for r,c in menus}
            if any(m.promotion and m.to_square in targets for m in self.tracker.board.legal_moves):
                self.tracker.key=None
                self.tracker.frames=0
                self._pending_frame=None
                self.last_fingerprint=None
                return Recognition(None,0.0,"Waiting for promotion choice",rect)
        if quality<.90:
            self._board_rect=None
            self.tracker.key=None; self.tracker.frames=0
            self._save_failure(image,rect,"Board grid obscured or moved")
            return Recognition(None,0.0,"Board grid obscured or moved; detecting again",None)
        side=min(image.shape[:2])
        image=image[:side,:side]
        orient=self.cfg.get("orientation","Automatic")
        turn=self.cfg.get("recovery_turn","Automatic") if self.resync_requested else "Automatic"
        override={"White":chess.WHITE,"Black":chess.BLACK}.get(turn)
        frame=SquareFrame(image)
        opening=frame.opening(orient)
        ref=getattr(self, '_reference', None)
        line=None
        # Knights can legally return to the opening layout. Preserve that
        # history when the observations form a unique continuation.
        if (ref and ref[0]==self.tracker.board.fen() and override is None
                and (not opening or self.tracker.board.move_stack)):
            line=follow(self.tracker.board, ref[1], frame, orient, highlights)
        confidence=1.0
        symbols=()
        if line is not None:
            orient,moves=line
        elif opening:
            orient=opening
            symbols=PositionTracker.placement(chess.Board())
        else:
            symbols,orient,confidence=self._recover_from_art(image,orient)
        self.effective_orientation=orient
        highlight_squares=[chess.square(7-c,r) if orient=="Black" else chess.square(c,7-r)
                           for r,c in highlights]
        pending=getattr(self,'_pending_frame',None)
        self._pending_frame=frame if line is not None else None
        if line is not None:
            if pending is not None and frame.still_moving(pending):
                self.tracker.frames=0
            result=self.tracker.follow_line(moves,orient)
        else:
            result=self.tracker.update(symbols,highlight_squares,override,orient)
        if result.board is None:
            if symbols.count('?') >= 6 and not self.tracker.board.move_stack:
                result.message = "Unclear pieces. Show the standard starting position to learn this set."
            self._save_failure(image,rect,result.message,symbols,highlight_squares)
            if getattr(self,"diagnostics_enabled",False) and result.message!=getattr(self,"_last_message",None):
                logging.info("Recognition: %s; uncertain=%s; orientation=%s",result.message,
                             [chess.square_name(i) for i,p in enumerate(symbols) if p=="?"],orient)
                if symbols:
                    logging.info("Observed cells=%s region=%s", "/".join("".join(symbols[i:i+8]) for i in range(56,-1,-8)),rect)
            self._last_message=result.message
            return Recognition(None,confidence,result.message,rect)
        self.resync_requested=False
        self._failure_frames=0
        self._verified_image=captured.copy()
        self._verified_capture_key=capture_key
        fp=result.board.fen()
        self._reference=(fp,frame.ordered(orient))
        if opening:
            self._opening=(frame.cells,orient)
        if fp==self.last_fingerprint:return Recognition(None,confidence,"Position unchanged",rect)
        self.last_fingerprint=fp
        if getattr(self,"diagnostics_enabled",False):
            logging.info("Verified position: %s; history_unknown=%s",fp,self.tracker.history_unknown)
        return Recognition(result.board,confidence,result.message,rect)

    def _save_failure(self,image,rect,message,symbols=(),highlights=()):
        # Overwrite a single cropped board after a persistent failure. This
        # avoids logging full desktops or saving transient animation frames.
        if not getattr(self,"diagnostics_enabled",False):return
        self._failure_frames+=1
        if self._failure_frames!=6:return
        try:
            debug=APP_DIR/"debug"; debug.mkdir(exist_ok=True)
            cv2.imwrite(str(debug/"last_failure.png"),image)
            details={"time":time.strftime("%Y-%m-%d %H:%M:%S"),"reason":message,
                     "region":rect,"orientation":self.effective_orientation,
                     "observed":dict(zip(chess.SQUARE_NAMES,symbols)),
                     "highlights":[chess.square_name(s) for s in highlights],
                     "tracked_fen":self.tracker.board.fen()}
            (debug/"last_failure.json").write_text(json.dumps(details,indent=2),encoding="utf-8")
            logging.info("Saved board recognition failure to debug/last_failure.png: %s",message)
        except Exception:logging.exception("Could not save board diagnostics")

class EngineWorker(QThread):
    result=Signal(object, str)
    rated=Signal(object, str)
    status=Signal(str)
    def __init__(self, cfg):
        super().__init__(); self.cfg=cfg; self._lock=threading.Lock(); self._board=None; self._version=0; self._stop=False
        self._wake=threading.Event()
    def submit(self, board):
        with self._lock: self._board=board.copy(); self._version+=1
        self._wake.set()
        if not self.isRunning(): self.start()
    def stop(self):
        self._stop=True
        with self._lock: self._version+=1
        self._wake.set()
    def invalidate(self):
        """Discard pending work so an uncertain board cannot get stale advice."""
        with self._lock:
            self._version+=1
            self._board=None
    def _publish(self,infos,board,version):
        with self._lock:
            if version!=self._version or self._stop:return False
        lines=[]
        for info in infos:
            pv=info.get("pv",[])
            if not pv or "score" not in info:continue
            if not board.is_legal(pv[0]):continue
            score=info["score"].pov(board.turn)
            if score.is_mate():
                mate = score.mate()
                scoretxt = (f"Mate in {mate}" if mate > 0 else
                            f"Mated in {-mate}" if mate < 0 else "Checkmate")
            else:
                scoretxt=f"{score.score()/100:+.2f}"
            lines.append({"move":board.san(pv[0]),"uci":pv[0].uci(),"score":scoretxt,
                          "cp":score.score(mate_score=100000) or 0,
                          "pv":board.variation_san(pv[:5])})
        if not lines:return False
        self.returned_count=len(lines)
        self.result.emit(lines,board.fen())
        return True
    def _publish_rating(self,rater,board,infos,version,engine=None):
        try:
            rating=rater.rate(board,infos,engine)
            with self._lock: current=(version==self._version and not self._stop)
            if current and rating:
                self.rated.emit(rating,board.fen())
        except chess.engine.EngineTerminatedError:
            raise
        except Exception:
            logging.exception("Could not rate last move")
    def run(self):
        path=engine_path(self.cfg)
        if not path.is_file():
            self.status.emit("Engine missing. Restore the engines folder or use Browse."); return
        try: engine=launch_engine(path)
        except Exception as e:
            logging.exception("Stockfish launch failed"); self.status.emit(f"Engine error: {e}"); return
        try:
            applied_options=None
            rater=MoveRater()
            while not self._stop:
                with self._lock:
                    self._wake.clear()
                    board=self._board.copy() if self._board else None; version=self._version
                    cfg=self.cfg.copy()
                if board is None:
                    self._wake.wait(.5)
                    continue
                self.status.emit("Analyzing…")
                try:
                    wanted={"Threads":max(1,min(os.cpu_count() or 1,int(cfg.get("engine_threads",4)))),
                            "Hash":max(16,min(1024,int(cfg.get("hash_mb",128))))}
                    options={name:value for name,value in wanted.items() if name in engine.options}
                    if options!=applied_options:
                        engine.configure(options)
                        applied_options=options
                    limit=chess.engine.Limit(depth=int(cfg["depth"]),time=float(cfg.get("think_time",2.5)))
                    analysis=engine.analysis(board,limit,multipv=int(cfg["multipv"]))
                    finished=threading.Event()
                    def cancel_when_obsolete():
                        while not finished.wait(.005):
                            with self._lock:
                                obsolete=(version!=self._version or self._stop)
                            if obsolete:
                                try: analysis.stop()
                                except Exception: logging.exception("Could not stop obsolete engine search")
                                return
                    watcher=threading.Thread(target=cancel_when_obsolete,daemon=True)
                    watcher.start()
                    try:
                        last_update=0.0
                        sampled=False
                        best_info=None
                        for info in analysis:
                            with self._lock:current=(version==self._version and not self._stop)
                            if not current:
                                analysis.stop(); break
                            now=time.monotonic()
                            # Aggregated MultiPV can retain bound flags from an
                            # earlier depth even after an exact score arrives.
                            if info.get('multipv',1)==1 and info.get('pv') and 'score' in info:
                                best_info=info
                            if info.get("depth",0)>=4 and now-last_update>=.033:
                                if self._publish(analysis.multipv,board,version):
                                    self.status.emit("Analyzing (early suggestion)")
                                    last_update=now
                            if not sampled and info.get("depth",0)>=8 and info.get("multipv",1)==1:
                                # One preliminary badge for longer searches. No
                                # nested engine calls while analysis is active.
                                sampled=True
                                sample=analysis.multipv
                                if best_info:
                                    sample=[best_info,*sample[1:]]
                                self._publish_rating(rater,board,sample,version)
                        analysis.wait()
                        infos=analysis.multipv
                        if best_info:
                            infos=[best_info,*infos[1:]]
                    finally:
                        finished.set(); watcher.join(timeout=.2)
                    with self._lock: current=(version==self._version)
                    if current:
                        self.returned_count=0
                        self._publish(infos,board,version)
                        logging.info("Analysis complete: requested=%s returned=%s fen=%s",cfg["multipv"],getattr(self,"returned_count",0),board.fen())
                        self._publish_rating(rater,board,infos,version,engine if cfg.get('show_ratings',True) else None)
                        with self._lock: current=(version==self._version and not self._stop)
                        if current:self.status.emit("Ready")
                except chess.engine.EngineTerminatedError:
                    logging.exception("Stockfish terminated"); self.status.emit("Engine crashed; choose Stockfish and restart"); break
                except chess.engine.EngineError as error:
                    logging.exception("Engine configuration or analysis failed"); self.status.emit(f"Engine error: {error}"); break
                with self._lock:
                    if self._version==version: self._board=None
        finally:
            try: engine.quit()
            except Exception: pass

class Overlay(QWidget):
    def __init__(self,cfg):
        super().__init__(); self.cfg=cfg; self.lines=[]; self.board_rect=None; self.orientation="White"
        self.rating=None
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint|Qt.WindowType.Tool|Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        if not cfg.get('separate_board',False):self.show()
        self._exclude_from_screen_capture()
    def _exclude_from_screen_capture(self):
        """Prevent MSS from seeing our own arrows/evaluation panel on Windows."""
        if sys.platform != "win32": return
        try:
            hwnd=int(self.winId())
            # WDA_EXCLUDEFROMCAPTURE (Windows 10 2004+). It keeps the overlay
            # visible to the user while excluding its pixels from desktop capture.
            ok=ctypes.windll.user32.SetWindowDisplayAffinity(hwnd,0x00000011)
            if not ok: logging.warning("Windows could not exclude overlay from screen capture")
        except Exception:
            logging.exception("Could not exclude overlay from screen capture")
    def set_rect(self,r):
        if not r:return
        x,y,w,h=r; self.setGeometry(x,y,w,h); self.board_rect=r; self.update()
    def update_data(self,lines): self.lines=lines or []; self.update()
    def paintEvent(self,event):
        if not self.board_rect:return
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        opacity=float(self.cfg["opacity"])
        visible_lines=self.lines[:5]
        sq=self.width()/8
        rating=self.rating if self.cfg.get('show_ratings',True) else None
        arrows=suggestion_arrows(self.rect(),self.orientation,visible_lines,rating) if self.cfg["show_arrows"] else []
        draw_arrows(p,arrows,sq,opacity)
        if self.cfg["show_evaluations"] and self.lines:
            box=score_panel(self.rect(),arrows,len(visible_lines))
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(20,20,20,210)); p.drawRoundedRect(box,7,7)
            p.setFont(QFont("Segoe UI",10,QFont.Weight.Bold))
            for i,line in enumerate(visible_lines):
                p.setPen(QColor(COLORS[i]))
                p.drawText(box.x()+9,box.y()+23+i*24,f"{i+1}. {line['move']}  {line['score']}")
        # evaluation bar on right edge
        if self.lines:
            try: val=float(self.lines[0]["score"]); white=max(0,min(1,.5+val/12))
            except Exception: white=.5
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(245,245,245,210)); p.drawRect(self.width()-8,0,8,int(self.height()*white))
            p.setBrush(QColor(25,25,25,210)); p.drawRect(self.width()-8,int(self.height()*white),8,self.height()-int(self.height()*white))
        if rating:
            draw_badge(p,self.rect(),self.orientation,rating)
        p.end()

class ControlPanel(QMainWindow):
    def __init__(self):
        super().__init__(); self.cfg=load_config(); self.recognizer=BoardRecognizer(self.cfg); self.running=False; self.last_fen=None
        build_control_panel(self)
        self.refresh_engine_label()
        if sys.platform=="win32":
            self.setWindowFlags(Qt.WindowType.Tool|Qt.WindowType.WindowTitleHint|Qt.WindowType.WindowSystemMenuHint|Qt.WindowType.WindowCloseButtonHint)
            self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose,True)
        self.tray=None; self.tray_toggle=None
        self.position_note=""
        self.overlay=Overlay(self.cfg); self.analysis_board=AnalysisBoard(self.cfg)
        self.worker=self.create_worker()
        self.timer=QTimer(self); self.timer.setTimerType(Qt.TimerType.PreciseTimer); self.timer.timeout.connect(self.poll)
        self.hotkey=None
        if sys.platform=="win32":
            self.hotkey=AnalysisHotkey(self)
            self.hotkey.pressed.connect(self.toggle_analysis)
            self.hotkey.start()
        self.midnight.toggled.connect(self.change_theme)
        self.recovery_turn.currentTextChanged.connect(self.save_settings)
        for widget in (self.depth,self.cpu_threads,self.think_time,self.mpv,self.opacity,self.orientation,self.arrows,self.evals,self.ratings,self.separate_view):
            signal=getattr(widget,"valueChanged",None) or getattr(widget,"currentTextChanged",None) or getattr(widget,"toggled",None)
            signal.connect(self.save_settings)
        self.setup_tray()
        self.apply_display_mode()
    def create_worker(self):
        worker=EngineWorker(self.cfg)
        worker.result.connect(self.on_result)
        worker.rated.connect(self.on_rating)
        worker.status.connect(self.on_engine_status)
        return worker
    def setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():return
        icon=QIcon(str(ROOT/'assets'/'ui'/'tray.svg'))
        self.setWindowIcon(icon)
        self.tray=QSystemTrayIcon(icon,self)
        self.tray.setToolTip('Blunderware — Right Shift toggles analysis')
        self.tray_menu=QMenu(self)
        self.tray_menu.addAction('Show controls',self.show_controls)
        self.tray_menu.addAction('Hide controls',self.hide)
        self.tray_menu.addAction('Show analysis board',self.open_analysis_board)
        self.tray_toggle=self.tray_menu.addAction('Start analysis',self.toggle_analysis)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction('Quit Blunderware',self.close)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()
    def show_controls(self):
        self.showNormal(); self.raise_(); self.activateWindow()
    def on_tray_activated(self,reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_controls()
    def change_theme(self, enabled):
        self.cfg['theme'] = 'Midnight' if enabled else 'Silver'
        apply_theme(self)
        self.analysis_board.update()
        save_config(self.cfg)

    def save_settings(self,*_):
        analysis_keys=("depth","multipv","think_time","engine_threads")
        previous=tuple(self.cfg.get(key) for key in analysis_keys)
        previous_mode=bool(self.cfg.get('separate_board',False))
        self.cfg.update(depth=self.depth.value(),think_time=self.think_time.value(),multipv=self.mpv.value(),opacity=self.opacity.value(),orientation=self.orientation.currentText(),show_arrows=self.arrows.isChecked(),show_evaluations=self.evals.isChecked())
        self.cfg["engine_threads"]=self.cpu_threads.value()
        self.cfg["recovery_turn"]=self.recovery_turn.currentText()
        self.cfg['separate_board']=self.separate_view.isChecked()
        self.cfg['show_ratings']=self.ratings.isChecked()
        save_config(self.cfg); self.overlay.update()
        self.analysis_board.update()
        if previous_mode!=self.cfg['separate_board']:self.apply_display_mode()
        if self.running and self.last_fen and previous!=tuple(self.cfg.get(key) for key in analysis_keys):
            # A settings change must take effect even when no piece has moved.
            self.update_analysis_lines([])
            self.worker.cfg=self.cfg.copy()
            tracked=self.analysis_board.board
            self.worker.submit(tracked if tracked and tracked.fen()==self.last_fen else chess.Board(self.last_fen))
            self.status.setText("Analyzing with updated settings")
    def apply_display_mode(self):
        separate=bool(self.cfg.get('separate_board',False))
        self.overlay.setVisible(not separate)
        if separate:self.analysis_board.showNormal()
        else:self.analysis_board.hide()
    def open_analysis_board(self):
        if not self.separate_view.isChecked():self.separate_view.setChecked(True)
        self.analysis_board.showNormal();self.analysis_board.raise_();self.analysis_board.activateWindow()
    def update_analysis_lines(self,lines):
        if not lines:
            self.overlay.rating=self.analysis_board.rating=None
        self.overlay.update_data(lines)
        self.analysis_board.update_data(lines)
    def refresh_engine_label(self):
        path = engine_path(self.cfg)
        custom = self.cfg.get('stockfish_path')
        bundled = path == BUNDLED_ENGINE
        self.use_bundled.setVisible(bool(custom))
        self.use_bundled.setEnabled(BUNDLED_ENGINE.is_file())
        text = path.name
        tip = str(path)
        if not path.is_file():
            text = 'Engine missing — use Browse'
        elif bundled:
            text = 'Stockfish 19 (bundled)'
            if custom and Path(custom) != BUNDLED_ENGINE:
                text = 'Bundled (custom missing)'
                tip = f'Could not find {custom}\nUsing {path}'
        self.engine_label.setText(text)
        self.engine_label.setToolTip(tip)

    def choose_engine(self):
        path,_=QFileDialog.getOpenFileName(self,"Select UCI chess engine",str(Path.home()),"Executable (*.exe)")
        if path:
            self.set_engine(path)

    def set_engine(self, path):
        override = '' if not path or Path(path).resolve() == BUNDLED_ENGINE else str(Path(path).resolve())
        if self.cfg.get('stockfish_path') == override:
            return
        restart = self.running
        if restart:
            self.toggle_analysis()
        self.cfg['stockfish_path'] = override
        save_config(self.cfg)
        self.refresh_engine_label()
        if restart:
            self.toggle_analysis()

    def toggle_analysis(self):
        if self.running:
            self.analysis_board.mark_uncertain()
            self.running=False; self.timer.stop(); self.worker.stop(); self.worker.wait(3000); self.last_fen=None; self.recognizer.last_fingerprint=None; self.update_analysis_lines([])
            self.status.setText("Analysis stopped")
        else:
            self.refresh_engine_label()
            if not engine_path(self.cfg).is_file():
                self.status.setText("Engine missing. Restore the engines folder or use Browse.")
                self.toggle.setChecked(False)
                return
            self.save_settings(); self.worker=self.create_worker()
            self.running=True; self.timer.start(int(self.cfg["poll_ms"])); self.poll()
        self.toggle.setText('Stop analysis' if self.running else 'Start analysis')
        self.toggle.setChecked(self.running)
        if self.tray_toggle is not None:
            self.tray_toggle.setText('Stop analysis' if self.running else 'Start analysis')
    def recalibrate(self):
        # Retain the tracked position and history. Detection can be restarted
        # without destroying castling/en-passant rights already known to us.
        self.save_settings()
        self.cfg["board_region"]=None
        self.recognizer._board_rect=None
        self.recognizer.resync_requested=True
        self.recognizer.tracker.key=None
        self.recognizer.last_fingerprint=None
        self.analysis_board.mark_uncertain()
        self.last_fen=None; self.worker.invalidate(); self.update_analysis_lines([])
        self.status.setText("Recovering current board; choose Side to move if highlights are unclear")

    def poll(self):
        if not self.running:return
        try:
            obs=self.recognizer.observe()
            if obs.rect:self.overlay.set_rect(obs.rect)
            self.overlay.orientation=self.recognizer.effective_orientation
            if obs.board:
                self.analysis_board.set_position(obs.board,self.recognizer.effective_orientation)
                fen=obs.board.fen()
                if fen!=self.last_fen:
                    self.position_note="castling disabled (history unavailable)" if self.recognizer.tracker.history_unknown else ""
                    self.last_fen=fen; self.update_analysis_lines([]); self.status.setText("Analyzing…")
                    self.worker.cfg=self.cfg.copy(); self.worker.submit(obs.board)
            elif obs.message!="Position unchanged":
                self.analysis_board.mark_uncertain()
                self.last_fen=None; self.recognizer.last_fingerprint=None; self.worker.invalidate()
                self.update_analysis_lines([]); self.status.setText(obs.message)
        except Exception as e:
            logging.exception("Recognition failure"); self.analysis_board.mark_uncertain(); self.last_fen=None; self.recognizer.last_fingerprint=None; self.worker.invalidate(); self.update_analysis_lines([]); self.status.setText(f"Detection error: {e}")
    def on_result(self,lines,fen):
        if fen==self.last_fen:self.update_analysis_lines(lines)
    def on_rating(self,rating,fen):
        board=self.analysis_board.board
        if (self.running and self.analysis_board.verified and fen==self.last_fen
                and board and board.move_stack and board.peek()==rating.move):
            self.overlay.rating=self.analysis_board.rating=rating
            self.overlay.update()
            self.analysis_board.update()
    def on_engine_status(self,message):
        if not self.running or self.last_fen is None:return
        if message=="Ready":
            target=min(self.mpv.value(),chess.Board(self.last_fen).legal_moves.count())
            note=(" — "+self.position_note) if self.position_note else ""
            self.status.setText(f"Ready — {len(self.overlay.lines)}/{target} suggestions"+note)
        else:self.status.setText(message)
    def closeEvent(self,event):
        if self.tray is not None:self.tray.hide()
        if self.hotkey is not None:
            self.hotkey.stop(); self.hotkey.wait(1000)
        self.running=False; self.timer.stop(); self.worker.stop(); self.worker.wait(3000); self.overlay.close(); self.analysis_board.close(); event.accept()

def main():
    app=QApplication(sys.argv); app.setApplicationName("Chess Stockfish Analyzer")
    if '--check-engine' in sys.argv:
        # Exercise the installed files without opening a window or capturing a screen.
        try:
            path = engine_path(load_config())
            with launch_engine(path) as engine:
                board = chess.Board()
                result = engine.analyse(board, chess.engine.Limit(depth=4))
                move = result['pv'][0]
                if not board.is_legal(move):
                    raise ValueError('Engine returned an illegal move')
                logging.info("Engine check passed: %s (%s), %s", engine.id.get('name'), path, move)
                engine.quit()
            return 0
        except Exception:
            logging.exception("Engine check failed")
            return 1
    w=ControlPanel(); w.show(); return app.exec()

if __name__=="__main__": raise SystemExit(main())
