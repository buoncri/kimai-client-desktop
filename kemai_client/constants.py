"""Costanti globali dell'applicazione.

Un unico posto dove cercare i numeri "magici" del progetto. I valori
specifici di un dominio (es. DEFAULT_PAGE_SIZE) restano nel modulo
che li possiede (endpoints.py), perché dipendono dalla verifica live
contro il server Kimai.
"""

# --- API ---
DEFAULT_TIMEOUT: float = 10.0

# --- UI ---
WINDOW_WIDTH: int = 282
WINDOW_HEIGHT: int = 312
START_TICK_DELAY_MS: int = 1000

# --- Tray ---
ICON_SIZE: int = 64
