"""
Ponto de entrada do PriceHunter.
Rode com: python main.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.telegram_bot import main

if __name__ == "__main__":
    main()
