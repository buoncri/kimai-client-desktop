# Design: Fix _overlaps_15min e test deterministici (Intervento 3/3)

**Data:** 2026-11-30
**Obiettivo:** Correggere il roll-over di giorno in `_overlaps_15min` e rendere i test deterministici.

## Problema

`_overlaps_15min` usa `begin.replace(hour=begin.hour + 1, ...)` quando `next_minute >= 60`. Se `begin` è vicino a mezzanotte (es. 23:55), `hour + 1 = 24` produce un `ValueError` (o un datetime non valido), e il test `test_start_fails_when_active_session_overlaps` è flaky perché dipende dall'orologio reale.

## Soluzione

1. **Fix roll-over:** usare `begin + datetime.timedelta(minutes=next_minute - begin.minute)` invece di `replace()`. Il timedelta gestisce correttamente il passaggio di ora e di giorno.

2. **Orologio iniettabile:** aggiungere al controller un parametro `wall_clock: Callable[[], datetime.datetime]` (default `datetime.datetime.now`), analogo a `clock` (monotonic). `_overlaps_15min(begin, now=None)` usa `self._wall_clock()` se `now` è None. `start()` e `check_active_session()` usano `self._wall_clock()`.

3. **Test deterministici:** riscrivere `TestOverlap` iniettando un `wall_clock` fisso e passando tempi espliciti, eliminando la dipendenza da `datetime.datetime.now()`.

## Non-obiettivi

- Non cambiare la logica di business (arrotondamento a 15 min).
- Non toccare altri metodi del controller oltre a quelli necessari per l'iniezione.

## Verifica

- `.\.venv\Scripts\python.exe -m pytest -q` → tutti i test passano (nessun fallimento).
- Test `TestOverlap` deterministici (nessuna flakiness su run ripetuti).
- Nessun regresso negli altri test.