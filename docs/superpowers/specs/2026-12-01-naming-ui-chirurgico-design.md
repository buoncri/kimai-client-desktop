# Design: Revisione B Priorità 2 — Naming UI chirurgico

**Data:** 2026-12-01
**Obiettivo:** Rinominare solo i nomi chiaramente incoerenti nell'UI, basso rischio.

## Rinomine

| File | Vecchio | Nuovo |
|---|---|---|
| main_window.py | `_select_by_id` | `_select_item_by_id` |
| widgets.py | `StopButton._on_press` | `StopButton._handle_click` |
| project_dialog.py | `_name_empty` | `_is_name_empty` |
| settings_window.py | `_chk_tls_ignore` | `_chk_ignore_tls` |

Nessun cambio a metodi pubblici o attributi widget principali.

## Verifica
- Tutti i test passano.
- Nessun riferimento ai vecchi nomi.