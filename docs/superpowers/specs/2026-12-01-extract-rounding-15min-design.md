# Design: Estrarre arrotondamento 15 min in funzione pura (Micro-intervento test)

**Data:** 2026-12-01
**Obiettivo:** Refactor minimo per testare il workflow Pi (oracle → worker → reviewer).

## Scopo

Estrarre la logica di arrotondamento a 15 minuti da `_overlaps_15min` in una funzione pura:

```python
def round_up_to_15min(begin: datetime.datetime) -> datetime.datetime:
    """Arrotonda `begin` per eccesso al prossimo blocco di 15 minuti."""
```

`_overlaps_15min` chiama questa funzione. Nessun cambio di comportamento.

## Non-obiettivi
- Non cambiare la logica di business.
- Non toccare i test esistenti (solo aggiungere un test per la nuova funzione).

## Verifica
- Tutti i test passano.
- Nuovo test per `round_up_to_15min`.