import tkinter as tk
from tkinter import simpledialog, messagebox
import threading
import json
import os
import logging
import chess

from engine import Engine

logger = logging.getLogger(__name__)

UNICODE = {
    'P': '♙', 'N': '♘', 'B': '♗', 'R': '♖', 'Q': '♕', 'K': '♔',
    'p': '♟', 'n': '♞', 'b': '♝', 'r': '♜', 'q': '♛', 'k': '♚'
}

OPENINGS_FILE = os.path.join(os.path.dirname(__file__), 'openings.json')


def load_openings():
    try:
        with open(OPENINGS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return [line for line in data if isinstance(line, list)]
    except Exception:
        return []


class ChessGUI:
    def __init__(self, root, engine: Engine = None, opening_book=None):
        self.root = root
        self.root.title("Chess Bot – Stockfish")
        self.square_size = 64
        self.margin = 8
        self.canvas_size = self.square_size * 8 + 2 * self.margin

        # Eval bar settings
        self.eval_bar_width = 30
        self.show_eval_bar = True

        # Main container
        container = tk.Frame(root)
        container.pack()

        # Left side: Eval bar + Canvas
        left_frame = tk.Frame(container)
        left_frame.pack(side='left', padx=6, pady=6)

        # Eval bar canvas
        self.eval_canvas = tk.Canvas(left_frame, width=self.eval_bar_width, height=self.canvas_size, bg='#e0e0e0')
        self.eval_canvas.pack(side='left')

        # Chess board canvas
        self.canvas = tk.Canvas(left_frame, width=self.canvas_size, height=self.canvas_size)
        self.canvas.pack(side='left', padx=(4, 0))

        # Control panel
        panel = tk.Frame(container)
        panel.pack(side='right', fill='y', padx=6, pady=6)

        self.btn_new = tk.Button(panel, text="New Game", command=self.new_game)
        self.btn_new.pack(fill='x', pady=6)

        self.btn_undo = tk.Button(panel, text="Undo", command=self.undo)
        self.btn_undo.pack(fill='x', pady=6)

        self.engine_on = True
        self.btn_engine = tk.Button(panel, text=f"Engine: {'ON' if self.engine_on else 'OFF'}",
                                    command=self.toggle_engine)
        self.btn_engine.pack(fill='x', pady=6)

        # Eval bar toggle
        self.btn_eval = tk.Button(panel, text=f"Eval Bar: {'ON' if self.show_eval_bar else 'OFF'}",
                                  command=self.toggle_eval_bar)
        self.btn_eval.pack(fill='x', pady=6)

        # Color selection
        self.color_frame = tk.Frame(panel)
        self.color_frame.pack(pady=6)
        tk.Label(self.color_frame, text="Choose Color:").pack()
        self.btn_white = tk.Button(self.color_frame, text="White", command=lambda: self.set_color(True))
        self.btn_white.pack(side="left", padx=2)
        self.btn_black = tk.Button(self.color_frame, text="Black", command=lambda: self.set_color(False))
        self.btn_black.pack(side="left", padx=2)
        self.color_selected = False

        # Status label
        self.status = tk.Label(panel, text="Ready")
        self.status.pack(pady=8)

        # Eval score label
        self.eval_label = tk.Label(panel, text="Eval: 0.0", font=("Arial", 10))
        self.eval_label.pack(pady=4)

        # Game state
        self.board = chess.Board()
        self.engine = engine
        self.opening_book = opening_book or load_openings()
        self.side_human_white = True

        # UI state
        self.selected_square = None
        self.legal_moves_cache = []
        self.last_move = None
        self.busy = False
        self.engine_thread = None
        self.current_eval = {'score': 0, 'mate': None}

        # Bind
        self.canvas.bind("<Button-1>", self.on_click)

        # Initial draw
        self.draw_board()
        self.update_eval_bar()

    def toggle_eval_bar(self):
        """Toggle evaluation bar visibility"""
        self.show_eval_bar = not self.show_eval_bar
        self.btn_eval.config(text=f"Eval Bar: {'ON' if self.show_eval_bar else 'OFF'}")
        if self.show_eval_bar:
            self.eval_canvas.pack(side='left')
            self.update_eval_bar()
        else:
            self.eval_canvas.pack_forget()

    def update_eval_bar(self):
        """Update the evaluation bar display"""
        if not self.show_eval_bar:
            return

        self.eval_canvas.delete("all")

        # Get evaluation
        if self.engine:
            try:
                self.current_eval = self.engine.get_evaluation(self.board)
            except:
                self.current_eval = {'score': 0, 'mate': None}

        # Calculate bar position
        if self.current_eval['mate'] is not None:
            # Mate situation
            mate_in = self.current_eval['mate']
            if mate_in > 0:
                white_ratio = 1.0  # White is winning
                eval_text = f"M{mate_in}"
            else:
                white_ratio = 0.0  # Black is winning
                eval_text = f"M{abs(mate_in)}"
        else:
            # Regular evaluation (centipawns)
            score = self.current_eval['score'] if self.current_eval['score'] is not None else 0
            eval_text = f"{score / 100:.1f}"

            # Clamp score for display (-1000 to +1000 centipawns)
            clamped_score = max(-1000, min(1000, score))
            # Convert to ratio (0 = black winning, 1 = white winning)
            white_ratio = (clamped_score + 1000) / 2000

        # Draw bar (white at bottom if human is white, else white at top)
        bar_height = self.canvas_size
        if self.side_human_white:
            white_height = int(bar_height * white_ratio)
            black_height = bar_height - white_height
            # Black at top
            self.eval_canvas.create_rectangle(0, 0, self.eval_bar_width, black_height, fill='#333333', outline='')
            # White at bottom
            self.eval_canvas.create_rectangle(0, black_height, self.eval_bar_width, bar_height, fill='#ffffff',
                                              outline='')
        else:
            # Player is Black, so Black's bar is at the bottom
            black_ratio = 1 - white_ratio
            black_height = int(bar_height * black_ratio)
            white_height = bar_height - black_height

            # White bar at the top
            self.eval_canvas.create_rectangle(0, 0, self.eval_bar_width, white_height, fill='#ffffff', outline='')
            # Black bar at the bottom
            self.eval_canvas.create_rectangle(0, white_height, self.eval_bar_width, bar_height, fill='#333333',
                                              outline='')

        # Update eval label
        self.eval_label.config(text=f"Eval: {eval_text}")

    def square_to_canvas_rect(self, sq):
        file = chess.square_file(sq)
        rank = chess.square_rank(sq)
        if not self.side_human_white:
            file = 7 - file
            rank = 7 - rank
        x0 = self.margin + file * self.square_size
        y0 = self.margin + (7 - rank) * self.square_size
        x1 = x0 + self.square_size
        y1 = y0 + self.square_size
        return x0, y0, x1, y1

    def coord_to_square(self, x, y):
        c = (x - self.margin) // self.square_size
        r = (y - self.margin) // self.square_size
        if 0 <= c < 8 and 0 <= r < 8:
            if not self.side_human_white:
                c = 7 - c
                r = 7 - r
            return chess.square(c, 7 - r)
        return None

    def draw_board(self):
        self.canvas.delete("all")
        light = "#EEEED2"
        dark = "#769656"

        for r in range(8):
            for f in range(8):
                x0 = self.margin + f * self.square_size
                y0 = self.margin + r * self.square_size
                x1 = x0 + self.square_size
                y1 = y0 + self.square_size
                color = light if (f + r) % 2 == 0 else dark
                self.canvas.create_rectangle(x0, y0, x1, y1, fill=color, width=0)

        if self.last_move:
            for sq in (self.last_move.from_square, self.last_move.to_square):
                x0, y0, x1, y1 = self.square_to_canvas_rect(sq)
                self.canvas.create_rectangle(x0, y0, x1, y1, fill="#f6f58a", outline="")

        if self.selected_square is not None:
            sx0, sy0, sx1, sy1 = self.square_to_canvas_rect(self.selected_square)
            self.canvas.create_rectangle(sx0, sy0, sx1, sy1, outline="#FFD700", width=3)

        if not self.board.is_game_over():
            for m in self.legal_moves_cache:
                tx0, ty0, tx1, ty1 = self.square_to_canvas_rect(m.to_square)
                cx = (tx0 + tx1) // 2
                cy = (ty0 + ty1) // 2
                radius = self.square_size // 7
                self.canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                        fill="#FFD700", outline="")

        for sq in chess.SQUARES:
            piece = self.board.piece_at(sq)
            if piece:
                x0, y0, x1, y1 = self.square_to_canvas_rect(sq)
                cx = (x0 + x1) // 2
                cy = (y0 + y1) // 2
                glyph = UNICODE.get(piece.symbol(), piece.symbol())
                self.canvas.create_text(cx, cy, text=glyph, font=("Arial", 32))

        turn = "White" if self.board.turn == chess.WHITE else "Black"
        self.status.config(text=f"{turn} to move")
        self.btn_engine.config(text=f"Engine: {'ON' if self.engine_on else 'OFF'}")

    def set_color(self, human_white: bool):
        if self.color_selected:
            return
        self.side_human_white = human_white
        self.color_selected = True
        self.btn_white.config(state="disabled")
        self.btn_black.config(state="disabled")
        self.draw_board()
        self.update_eval_bar()
        if not human_white:
            self.maybe_engine_move()

    def on_click(self, event):
        if self.busy or self.board.is_game_over():
            return

        sq = self.coord_to_square(event.x, event.y)
        if sq is None:
            return

        piece = self.board.piece_at(sq)
        if self.selected_square is None:
            if piece and ((piece.color == chess.WHITE and self.board.turn == chess.WHITE) or
                          (piece.color == chess.BLACK and self.board.turn == chess.BLACK)):
                self.selected_square = sq
                self.legal_moves_cache = [m for m in self.board.legal_moves if m.from_square == sq]
                self.draw_board()
            return

        chosen_move = None
        for m in self.legal_moves_cache:
            if m.to_square == sq:
                chosen_move = m
                break

        if chosen_move is None:
            if piece and ((piece.color == chess.WHITE and self.board.turn == chess.WHITE) or
                          (piece.color == chess.BLACK and self.board.turn == chess.BLACK)):
                self.selected_square = sq
                self.legal_moves_cache = [m for m in self.board.legal_moves if m.from_square == sq]
                self.draw_board()
                return
            self.selected_square = None
            self.legal_moves_cache = []
            self.draw_board()
            return

        if (self.board.piece_at(chosen_move.from_square).piece_type == chess.PAWN
                and chess.square_rank(chosen_move.to_square) in (0, 7)):
            promo = self.ask_promotion()
            chosen_move = chess.Move(chosen_move.from_square, chosen_move.to_square, promotion=promo)

        self.push_move(chosen_move)
        self.selected_square = None
        self.legal_moves_cache = []

    def ask_promotion(self):
        try:
            choice = simpledialog.askstring("Promotion", "Promote to (q/r/b/n)", parent=self.root)
            if not choice:
                return chess.QUEEN
            ch = choice.lower().strip()
            if ch.startswith("q"): return chess.QUEEN
            if ch.startswith("r"): return chess.ROOK
            if ch.startswith("b"): return chess.BISHOP
            if ch.startswith("n"): return chess.KNIGHT
        except Exception:
            logger.exception("Promotion dialog error")
        return chess.QUEEN

    def push_move(self, mv: chess.Move):
        try:
            self.board.push(mv)
        except Exception as e:
            logger.exception("Invalid move push: %s", e)
            return

        self.last_move = mv
        if not self.color_selected:
            self.color_selected = True
            self.btn_white.config(state="disabled")
            self.btn_black.config(state="disabled")

        self.selected_square = None
        self.legal_moves_cache = []

        self.draw_board()
        self.update_eval_bar()

        if self.check_game_over():
            return

        if self.engine_on:
            engine_to_move = (self.board.turn != (chess.WHITE if self.side_human_white else chess.BLACK))
            if engine_to_move:
                self.root.after(80, self.maybe_engine_move)

    def maybe_engine_move(self):
        if self.busy or not self.engine_on or self.board.is_game_over():
            return

        if len(self.board.move_stack) < 12:
            book_mv = self.engine.get_opening_move(self.board, self.opening_book)
            if book_mv:
                self.busy = True
                self.root.after(10, lambda: (self.push_move(book_mv), setattr(self, "busy", False)))
                return

        self.busy = True
        self.draw_board()
        board_copy = self.board.copy()

        def worker():
            try:
                mv = self.engine.think(board_copy, opening_book=self.opening_book)
            except Exception as e:
                logger.exception("Engine error: %s", e)
                mv = None

            def apply():
                try:
                    if mv and mv in self.board.legal_moves:
                        self.push_move(mv)
                    else:
                        moves = list(self.board.legal_moves)
                        if moves:
                            self.push_move(moves[0])
                finally:
                    self.busy = False

            self.root.after(10, apply)

        self.engine_thread = threading.Thread(target=worker, daemon=True)
        self.engine_thread.start()

    def new_game(self):
        if not messagebox.askyesno("New game", "Start a new game?"):
            return
        self.board.reset()
        self.last_move = None
        self.selected_square = None
        self.legal_moves_cache = []
        self.busy = False
        self.color_selected = False
        self.btn_white.config(state="normal")
        self.btn_black.config(state="normal")
        self.current_eval = {'score': 0, 'mate': None}
        self.draw_board()
        self.update_eval_bar()

    def undo(self):
        try:
            if len(self.board.move_stack) >= 1:
                self.board.pop()
            if self.engine_on and len(self.board.move_stack) >= 1 and (
                    self.board.turn != (chess.WHITE if self.side_human_white else chess.BLACK)):
                self.board.pop()
        except Exception as e:
            logger.exception("Undo error: %s", e)
        self.last_move = self.board.move_stack[-1] if len(self.board.move_stack) >= 1 else None
        self.draw_board()
        self.update_eval_bar()

    def toggle_engine(self):
        self.engine_on = not self.engine_on
        self.btn_engine.config(text=f"Engine: {'ON' if self.engine_on else 'OFF'}")
        if self.engine_on and (self.board.turn != (chess.WHITE if self.side_human_white else chess.BLACK)):
            self.maybe_engine_move()

    def check_game_over(self):
        if not self.board.is_game_over():
            return False

        result_msg = "Game over: "
        if self.board.is_checkmate():
            winner_is_white = not self.board.turn
            human_is_white = self.side_human_white
            if winner_is_white == human_is_white:
                messagebox.showinfo("Game Over", "Checkmate – You won!")
            else:
                messagebox.showinfo("Game Over", "Checkmate – You lost!")
        else:
            if self.board.is_stalemate():
                result_msg += "Draw by stalemate!"
            elif self.board.is_insufficient_material():
                result_msg += "Draw by insufficient material!"
            elif self.board.can_claim_fifty_moves():
                result_msg += "Draw by 50-move rule!"
            elif self.board.can_claim_threefold_repetition():
                result_msg += "Draw by threefold repetition!"
            else:
                result_msg += "Draw!"
            messagebox.showinfo("Game Over", result_msg)

        self.busy = False
        self.draw_board()
        return True