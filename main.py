import tkinter as tk
from gui import ChessGUI
import logging, sys

logging.basicConfig(stream=sys.stdout, level=logging.WARNING,
                    format='%(asctime)s %(levelname)s: %(message)s')

def main():
    root = tk.Tk()
    app = ChessGUI(root)  # uses default opening book file in folder
    root.mainloop()

if __name__ == '__main__':
    main()
