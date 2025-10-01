import tkinter as tk
from tkinter import simpledialog, messagebox
import threading
import json
import os
import logging
import chess

from engine import Engine  # engine must expose class Engine with think(board, opening_book=None)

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
        self.root.title("Chess Bot — Final")
        self.square_size = 64
        self.margin = 8
        self.canvas_size = self.square_size * 8 + 2 * self.margin

        # Canvas
        self.canvas = tk.Canvas(root, width=self.canvas_size, height=self.canvas_size)
        self.canvas.pack(side='left', padx=6, pady=6)

        # Control panel
        panel = tk.Frame(root)
        panel.pack(side='right', fill='y', padx=6, pady=6)
        self.btn_new = tk.Button(panel, text="New Game", command=self.new_game)
        self.btn_new.pack(fill='x', pady=6)
        self.btn_undo = tk.Button(panel, text="Undo", command=self.undo)
        self.btn_undo.pack(fill='x', pady=6)
        self.engine_on = True
        self.btn_engine = tk.Button(panel, text=f"Engine: {'ON' if self.engine_on else 'OFF'}", command=self.toggle_engine)
        self.btn_engine.pack(fill='x', pady=6)

        # Color selection
        self.color_frame = tk.Frame(panel)
        self.color_frame.pack(pady=6)
        tk.Label(self.color_frame, text="Choose Color:").pack()
        self.btn_white = tk.Button(self.color_frame, text="White", command=lambda: self.set_color(True))
        self.btn_white.pack(side="left", padx=2)
        self.btn_black = tk.Button(self.color_frame, text="Black", command=lambda: self.set_color(False))
        self.btn_black.pack(side="left", padx=2)
        self.color_selected = False  # Track if color chosen / game started

        # status label
        self.status = tk.Label(panel, text="Ready")
        self.status.pack(pady=8)

        # Game state
        self.board = chess.Board()
        self.engine = engine or Engine(max_time=2.0, max_depth=4)
        self.opening_book = opening_book or load_openings()
        self.side_human_white = True  # default, overridden by color selection

        # UI state
        self.selected_square = None
        self.legal_moves_cache = []
        self.last_move = None
        self.busy = False
        self.engine_thread = None

        # Bind
        self.canvas.bind("<Button-1>", self.on_click)

        # Initial draw
        self.draw_board()

    # ----------------------
    # Board coordinate helpers
    # ----------------------
    def square_to_canvas_rect(self, sq):
        file = chess.square_file(sq)
        rank = chess.square_rank(sq)
        # Flip board if human plays black
        if not self.side_human_white:
            file = 7 - file
            rank = 7 - rank
        # Convert rank/file to canvas coords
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

    # ----------------------
    # Drawing
    # ----------------------
    def draw_board(self):
        self.canvas.delete("all")
        light = "#EEEED2"
        dark = "#769656"

        # base squares
        for r in range(8):
            for f in range(8):
                x0 = self.margin + f * self.square_size
                y0 = self.margin + r * self.square_size
                x1 = x0 + self.square_size
                y1 = y0 + self.square_size
                color = light if (f + r) % 2 == 0 else dark
                self.canvas.create_rectangle(x0, y0, x1, y1, fill=color, width=0)

        # last move highlight
        if self.last_move:
            for sq in (self.last_move.from_square, self.last_move.to_square):
                x0, y0, x1, y1 = self.square_to_canvas_rect(sq)
                self.canvas.create_rectangle(x0, y0, x1, y1, fill="#f6f58a", outline="")

        # selected square highlight
        if self.selected_square is not None:
            sx0, sy0, sx1, sy1 = self.square_to_canvas_rect(self.selected_square)
            self.canvas.create_rectangle(sx0, sy0, sx1, sy1, outline="#FFD700", width=3)

        # legal move dots
        if not self.board.is_game_over():
            for m in self.legal_moves_cache:
                tx0, ty0, tx1, ty1 = self.square_to_canvas_rect(m.to_square)
                cx = (tx0 + tx1) // 2
                cy = (ty0 + ty1) // 2
                radius = self.square_size // 7
                self.canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                        fill="#FFD700", outline="")

        # pieces
        for sq in chess.SQUARES:
            piece = self.board.piece_at(sq)
            if piece:
                x0, y0, x1, y1 = self.square_to_canvas_rect(sq)
                cx = (x0 + x1) // 2
                cy = (y0 + y1) // 2
                glyph = UNICODE.get(piece.symbol(), piece.symbol())
                self.canvas.create_text(cx, cy, text=glyph, font=("Arial", 32))

        # status text
        turn = "White" if self.board.turn == chess.WHITE else "Black"
        self.status.config(text=f"{turn} to move")
        self.btn_engine.config(text=f"Engine: {'ON' if self.engine_on else 'OFF'}")

    # ----------------------
    # Color selection
    # ----------------------
    def set_color(self, human_white: bool):
        if self.color_selected:
            return
        self.side_human_white = human_white
        self.color_selected = True
        self.btn_white.config(state="disabled")
        self.btn_black.config(state="disabled")
        # If human picked Black, engine plays first
        if not human_white:
            self.maybe_engine_move()

    # ----------------------
    # Input handling
    # ----------------------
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

        # see if move is legal
        chosen_move = None
        for m in self.legal_moves_cache:
            if m.to_square == sq:
                chosen_move = m
                break

        if chosen_move is None:
            # reselect a different piece
            if piece and ((piece.color == chess.WHITE and self.board.turn == chess.WHITE) or
                          (piece.color == chess.BLACK and self.board.turn == chess.BLACK)):
                self.selected_square = sq
                self.legal_moves_cache = [m for m in self.board.legal_moves if m.from_square == sq]
                self.draw_board()
                return
            # else cancel selection
            self.selected_square = None
            self.legal_moves_cache = []
            self.draw_board()
            return

        # promotion handling
        if (self.board.piece_at(chosen_move.from_square).piece_type == chess.PAWN
                and chess.square_rank(chosen_move.to_square) in (0, 7)):
            promo = self.ask_promotion()
            chosen_move = chess.Move(chosen_move.from_square, chosen_move.to_square, promotion=promo)

        # push move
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

    # ----------------------
    # Move & engine
    # ----------------------
    def push_move(self, mv: chess.Move):
        try:
            self.board.push(mv)
        except Exception as e:
            logger.exception("Invalid move push: %s", e)
            return

        self.last_move = mv
        # disable color selection on first move
        if not self.color_selected:
            self.color_selected = True
            self.btn_white.config(state="disabled")
            self.btn_black.config(state="disabled")

        # clear selections
        self.selected_square = None
        self.legal_moves_cache = []

        self.draw_board()

        if self.check_game_over():
            return

        # engine move
        if self.engine_on:
            engine_to_move = (self.board.turn != (chess.WHITE if self.side_human_white else chess.BLACK))
            if engine_to_move:
                self.root.after(80, self.maybe_engine_move)

    def maybe_engine_move(self):
        if self.busy or not self.engine_on or self.board.is_game_over():
            return

        # opening book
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

    # ----------------------
    # Undo / New / Toggle
    # ----------------------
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
        self.draw_board()

    def undo(self):
        try:
            if len(self.board.move_stack) >= 1:
                self.board.pop()
            if self.engine_on and len(self.board.move_stack) >= 1 and (self.board.turn != (chess.WHITE if self.side_human_white else chess.BLACK)):
                self.board.pop()
        except Exception as e:
            logger.exception("Undo error: %s", e)
        self.last_move = self.board.move_stack[-1] if len(self.board.move_stack) >= 1 else None
        self.draw_board()

    def toggle_engine(self):
        self.engine_on = not self.engine_on
        self.btn_engine.config(text=f"Engine: {'ON' if self.engine_on else 'OFF'}")
        if self.engine_on and (self.board.turn != (chess.WHITE if self.side_human_white else chess.BLACK)):
            self.maybe_engine_move()

    # ----------------------
    # Game over
    # ----------------------
    def check_game_over(self):
        if not self.board.is_game_over():
            return False

        result_msg = "Game over: "
        if self.board.is_checkmate():
            winner_is_white = not self.board.turn
            human_is_white = self.side_human_white
            if winner_is_white == human_is_white:
                messagebox.showinfo("Game Over", "Checkmate — You won!")
            else:
                messagebox.showinfo("Game Over", "Checkmate — You lost!")
        else:
            # Draw reasons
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
