from dataclasses import dataclass
from typing import Optional
import chess

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}

@dataclass
class TTEntry:
    depth: int
    score: int
    flag: str
    move: Optional[chess.Move]

def mvv_lva(move: chess.Move, board: chess.Board) -> int:
    """Most Valuable Victim - Least Valuable Attacker heuristic for ordering captures."""
    if board.is_capture(move):
        victim = board.piece_type_at(move.to_square)
        attacker = board.piece_type_at(move.from_square)
        if victim and attacker:
            return PIECE_VALUES.get(victim, 0) - PIECE_VALUES.get(attacker, 0)
    return 0
