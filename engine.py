import time, random, logging
import chess
from utils import PIECE_VALUES, mvv_lva, TTEntry

logger = logging.getLogger(__name__)

class TimeoutSearch(Exception):
    pass

class Engine:
    def __init__(self, max_time: float = 2.0, max_depth: int = 4):
        self.max_time = max_time
        self.max_depth = max_depth
        self.start_time = 0.0
        self.tt = {}
        self.history = {}
        self.killer = {}
        self.nodes = 0
        self.stop = False

    def is_time_up(self):
        return (time.time() - self.start_time) >= self.max_time

    # ----------------------
    # Tactical helper: hanging piece
    # ----------------------
    def is_hanging(self, board: chess.Board, sq: chess.Square) -> bool:
        piece = board.piece_at(sq)
        if not piece:
            return False
        # Check if any opponent piece attacks this square
        attackers = board.attackers(not piece.color, sq)
        for attacker_sq in attackers:
            attacker = board.piece_at(attacker_sq)
            if attacker and PIECE_VALUES[piece.piece_type] >= PIECE_VALUES[attacker.piece_type]:
                return True
        return False

    # ----------------------
    # Evaluation
    # ----------------------
    def evaluate(self, board: chess.Board) -> int:
        if board.is_checkmate():
            return -999999 if board.turn == chess.WHITE else 999999
        if board.is_stalemate():
            return 0

        # Material
        material = 0
        for pt, val in PIECE_VALUES.items():
            material += len(board.pieces(pt, chess.WHITE)) * val
            material -= len(board.pieces(pt, chess.BLACK)) * val

        # Mobility
        mobility = len(list(board.legal_moves))
        score = material + int(0.1 * mobility)

        # Hanging pieces penalty
        penalty = 0
        for sq in chess.SQUARES:
            piece = board.piece_at(sq)
            if piece and self.is_hanging(board, sq):
                if piece.color == chess.WHITE:
                    penalty -= PIECE_VALUES[piece.piece_type]
                else:
                    penalty += PIECE_VALUES[piece.piece_type]
        score += penalty
        return score

    # ----------------------
    # Quiescence search
    # ----------------------
    def quiescence(self, board, alpha, beta):
        if self.stop or self.is_time_up():
            raise TimeoutSearch
        stand = self.evaluate(board)
        if stand >= beta:
            return beta
        if alpha < stand:
            alpha = stand
        captures = [m for m in board.legal_moves if board.is_capture(m) or m.promotion]
        captures.sort(key=lambda m: -mvv_lva(m, board))
        for mv in captures:
            board.push(mv)
            try:
                score = -self.quiescence(board, -beta, -alpha)
            finally:
                board.pop()
            if score >= beta:
                return beta
            if score > alpha:
                alpha = score
        return alpha

    # ----------------------
    # Negamax with Alpha-Beta
    # ----------------------
    def negamax(self, board, depth, alpha, beta, ply):
        if self.stop or self.is_time_up():
            raise TimeoutSearch
        self.nodes += 1
        key = board._transposition_key()
        if key in self.tt:
            entry = self.tt[key]
            if entry.depth >= depth:
                if entry.flag == 'exact':
                    return entry.score
                elif entry.flag == 'lower':
                    alpha = max(alpha, entry.score)
                elif entry.flag == 'upper':
                    beta = min(beta, entry.score)
                if alpha >= beta:
                    return entry.score
        if depth == 0:
            return self.quiescence(board, alpha, beta)

        moves = list(board.legal_moves)
        if not moves:
            if board.is_check():
                return -999999 + ply
            return 0

        def score_mv(m):
            s = 0
            board.push(m)
            if self.is_hanging(board, m.to_square):
                piece = board.piece_at(m.to_square)
                if piece:
                    s -= PIECE_VALUES[piece.piece_type]
            board.pop()
            if board.is_capture(m):
                s += 1000 + mvv_lva(m, board)
            if (m.from_square, m.to_square) in self.history:
                s += self.history[(m.from_square, m.to_square)]
            if ply in self.killer and (m.from_square, m.to_square) in self.killer[ply]:
                s += 3000
            return -s

        moves.sort(key=score_mv)
        best = -10**9
        best_move = None
        alpha_orig = alpha

        for m in moves:
            board.push(m)
            try:
                val = -self.negamax(board, depth-1, -beta, -alpha, ply+1)
            finally:
                board.pop()
            if val > best:
                best = val
                best_move = m
            if val > alpha:
                alpha = val
            if alpha >= beta:
                self.history[(m.from_square, m.to_square)] = self.history.get((m.from_square, m.to_square), 0) + (1 << depth)
                self.killer.setdefault(ply, [])
                kv = (m.from_square, m.to_square)
                if kv not in self.killer[ply]:
                    self.killer[ply].append(kv)
                    if len(self.killer[ply]) > 2:
                        self.killer[ply].pop(0)
                break

        flag = 'exact'
        if best <= alpha_orig:
            flag = 'upper'
        elif best >= beta:
            flag = 'lower'
        self.tt[key] = TTEntry(depth=depth, score=best, flag=flag, move=best_move)
        return best

    # ----------------------
    # Opening moves
    # ----------------------
    def get_opening_move(self, board, opening_book):
        if not opening_book:
            return None
        played = [m.uci() for m in board.move_stack]
        for line in opening_book:
            if len(played) < len(line) and line[:len(played)] == played:
                try:
                    mv = chess.Move.from_uci(line[len(played)])
                    if mv in board.legal_moves:
                        return mv
                except Exception:
                    continue
        return None

    # ----------------------
    # Think interface
    # ----------------------
    def think(self, board: chess.Board, opening_book=None):
        # opening book
        if opening_book:
            book_move = self.get_opening_move(board, opening_book)
            if book_move:
                return book_move

        self.start_time = time.time()
        self.stop = False
        self.tt.clear(); self.history.clear(); self.killer.clear()
        best = None
        try:
            for depth in range(1, self.max_depth + 1):
                if self.is_time_up():
                    break
                try:
                    _ = self.negamax(board, depth, -10**9, 10**9, 0)
                except TimeoutSearch:
                    break
                t = self.tt.get(board._transposition_key())
                if t and t.move:
                    best = t.move
        except Exception as e:
            logger.exception("Engine error: %s", e)
        if best is None:
            moves = list(board.legal_moves)
            return random.choice(moves) if moves else None
        return best