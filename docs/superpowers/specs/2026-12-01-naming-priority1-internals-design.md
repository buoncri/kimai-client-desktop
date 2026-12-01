# Design: Revisione B Priorità 1 — Nomi generici interni (controller.py + client.py)

**Data:** 2026-12-01
**Obiettivo:** Migliorare la leggibilità rinominando variabili interne generiche, senza cambiare l'API pubblica.

## Scopo

Rinominare solo variabili/parametri interni in `kemai_client/controller.py` e `kemai_client/api/client.py`:

- `data` → `payload` (risposte API)
- `log` → `logger` (se presente)
- `error` → `exception` dove ambiguo
- `cfg` → `config` (se presente)

Nessun cambio a metodi pubblici, test o UI.

## Non-obiettivi

- Non rinominare metodi pubblici (get_version, list_customers, ecc.).
- Non toccare attributi privati di stato (_customers, _projects).
- Non modificare test (nessun impatto).

## Verifica

- Tutti i test passano.
- Nessun riferimento a vecchi nomi interni nei due file.