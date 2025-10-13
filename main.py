import tkinter as tk
from gui import ChessGUI
from engine import Engine
import logging, sys
import os

logging.basicConfig(stream=sys.stdout, level=logging.WARNING,
                    format='%(asctime)s %(levelname)s: %(message)s')

def main():
    stockfish_paths = ['stockfish']

    stockfish_path = None
    for path in stockfish_paths:
        if os.path.exists(path) or path == 'stockfish':
            stockfish_path = path
            break
    # Create engine with Stockfish if available
    engine = Engine(max_time=2.0, stockfish_path=stockfish_path)
    root = tk.Tk()
    app = ChessGUI(root, engine=engine)
    root.mainloop()

if __name__ == '__main__':
    main()