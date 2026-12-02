# Design: Revisione B Priorità 4 — Naming helper

**Data:** 2026-12-02
**Obiettivo:** Chiudere le ultime incoerenze di naming nei moduli helper, senza cambiare API pubblica usata da UI e tools.

## Rinomine

| File | Vecchio | Nuovo | Motivo |
|---|---|---|---|
| logging_setup.py | `default_log_path()` | `get_default_log_path()` | Coerenza con `config.get_default_path()` (stesso pattern: getter che calcola un percorso) |
| i18n.py | chiave `chk_verify_tls` | chiave `chk_ignore_tls` | Il testo dice "Ignora la verifica", il widget si chiama `_chk_ignore_tls`: la chiave attuale descrive l'opposto |

Aggiornare tutte le chiamate e i test.

## Non-obiettivi

- `models.display` non si tocca: è API pubblica usata da UI, test e `tools/`; il nome è accettabile come "testo da mostrare".
- `geometry.py`, `i18n.py` (altre chiavi), `logging_setup.py` (altre funzioni): nessun altro problema di naming.
- Nessun cambio di comportamento o di stringhe visibili all'utente.

## Verifica

- Tutti i test passano (baseline 268).
- Nessun riferimento ai vecchi nomi.
