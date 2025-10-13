import time
import logging
import chess
import chess.engine

logger = logging.getLogger(__name__)

class Engine:
    def __init__(self, max_time: float = 2.0, stockfish_path: str = None):
        self.max_time = max_time
        self.stockfish_engine = None

        if stockfish_path:
            try:
                self.stockfish_engine = chess.engine.SimpleEngine.popen_uci(stockfish_path)
                logger.info("Stockfish engine loaded successfully")
            except Exception as e:
                logger.error(f"Could not load Stockfish: {e}")
                raise RuntimeError("Stockfish engine is required but could not be loaded")
        else:
            raise RuntimeError("Stockfish path must be provided")

    def __del__(self):
        """Clean up Stockfish engine on deletion"""
        if self.stockfish_engine:
            try:
                self.stockfish_engine.quit()
            except:
                pass

    def get_opening_move(self, board, opening_book):
        """Check if current position is in opening book"""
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

    def get_evaluation(self, board: chess.Board) -> dict:
        """Get position evaluation from Stockfish
        Returns dict with 'score' (centipawns from white's perspective) and 'mate' (moves to mate if applicable)
        """
        if not self.stockfish_engine:
            return {'score': 0, 'mate': None}

        try:
            info = self.stockfish_engine.analyse(board, chess.engine.Limit(time=0.1))
            score = info.get('score')

            if score:
                # Convert score to white's perspective
                pov_score = score.white()

                if pov_score.is_mate():
                    mate_in = pov_score.mate()
                    return {'score': None, 'mate': mate_in}
                else:
                    centipawns = pov_score.score()
                    return {'score': centipawns, 'mate': None}

            return {'score': 0, 'mate': None}
        except Exception as e:
            logger.error(f"Evaluation error: {e}")
            return {'score': 0, 'mate': None}

    def think(self, board: chess.Board, opening_book=None):
        """Get best move from engine"""
        # Check opening book first
        if opening_book:
            book_move = self.get_opening_move(board, opening_book)
            if book_move:
                return book_move

        # Use Stockfish for best move
        if not self.stockfish_engine:
            return None

        try:
            result = self.stockfish_engine.play(
                board,
                chess.engine.Limit(time=self.max_time)
            )
            return result.move
        except Exception as e:
            logger.error(f"Stockfish error: {e}")
            return None