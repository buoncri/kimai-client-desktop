# Design: Revisione B Priorità 3 — Naming composizione (app.py, tray.py, exit_handler.py, config.py)

**Data:** 2026-12-01
**Obiettivo:** Rinominare nomi generici nella composizione per coerenza.

## Rinomine

| File | Vecchio | Nuovo |
|---|---|---|
| tray.py | `close_behaviour` | `close_behavior` |
| tray.py | `toggle_label` | `toggle_menu_label` |
| app.py | `make_close_handler` | `create_close_handler` |
| config.py | `default_path` | `get_default_path` |

Aggiornare tutte le chiamate e i test.

## Non-obiettivi
- Non rinominare attributi privati (`controller`, `root`, `tray`).
- Non cambiare logica.

## Verifica
- Tutti i test passano.
- Nessun riferimento ai vecchi nomi.