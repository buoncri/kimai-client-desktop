# Robustezza errori del controller — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Impedire che una `KimaiError` sfugga dai metodi del controller chiamati dai callback Tk; in caso di errore la UI mostra un messaggio leggibile e lo stato del timesheet resta coerente.

**Architecture:** Il controller continua a essere l'unico orchestratore: ogni errore API passa da `_handle_kimai_error()` (log tecnico + `last_error` + `notify()`). `start()` e `stop()` non propagano più eccezioni API; `create_project()` restituisce `Project | None`; la UI legge `last_error` invece di lasciar esplodere il callback. Un helper `_parse_begin()` centralizza la lettura del campo `begin`.

**Tech Stack:** Python 3.11+, Tkinter, pytest 8+, `unittest.mock`.

**Spec:** `docs/superpowers/specs/2026-12-09-error-handling-robustness-design.md`

---

## Global Constraints

- Non modificare `kemai_client/api/client.py`, `endpoints.py`, `i18n.py`, `config.py`, `exit_handler.py`.
- Nessuna nuova chiave i18n: usare `err_response` e i messaggi già prodotti dal client.
- Non spostare chiamate di rete fuori dal thread Tk (intervento separato).
- Ogni errore gestito passa da `_handle_kimai_error()`, che già logga e notifica.
- Messaggi utente in italiano; nessun token nei log.
- Test: `.venv\Scripts\python.exe -m pytest -q` deve restare verde a ogni commit.
- TDD: prima il test che fallisce, poi l'implementazione minima, poi il commit.

## Pre-flight (una volta, prima del Task 1)

- [x] **Step 1: Isolare il lavoro**

Se non sei già in un worktree dedicato, usa `superpowers:using-git-worktrees`; in alternativa crea un branch:

```bash
git switch -c fix/error-handling-robustness
```

- [x] **Step 2: Confermare la baseline**

Run: `.venv\Scripts\python.exe -m pytest -q`
Expected: `268 passed`

---

### Task 1: Estrarre `_parse_begin` e usarlo in `check_active_session`

**Files:**
- Modify: `kemai_client/controller.py` (funzione di modulo dopo `round_up_to_15min`; `check_active_session`)
- Test: `tests/test_controller.py` (append in fondo al file)

- [x] **Step 1: Scrivere i test che falliscono**

Aggiungi in cima a `tests/test_controller.py`, modificando l'import esistente:

```python
from kemai_client.controller import AppController, _parse_begin
```

Appendi in fondo al file:

```python
class TestParseBegin:
    """Conversione del campo `begin` di Kimai in datetime naive locale."""

    def test_parses_kimai_format(self):
        assert _parse_begin("2026-10-16 08:30:00") == datetime.datetime(
            2026, 10, 16, 8, 30
        )

    def test_parses_iso_format(self):
        assert _parse_begin("2026-10-16T08:30:00") == datetime.datetime(
            2026, 10, 16, 8, 30
        )

    def test_normalizes_aware_datetime(self):
        parsed = _parse_begin("2026-10-16T08:30:00+02:00")
        assert parsed is not None
        assert parsed.tzinfo is None

    @pytest.mark.parametrize("value", [None, "", "non-una-data", 123])
    def test_returns_none_for_invalid_values(self, value):
        assert _parse_begin(value) is None
```

- [x] **Step 2: Eseguire i test e verificare il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py::TestParseBegin -q`
Expected: FAIL con `ImportError: cannot import name '_parse_begin'`

- [x] **Step 3: Implementare `_parse_begin`**

In `kemai_client/controller.py`, subito dopo `round_up_to_15min`, aggiungi:

```python
def _parse_begin(value: object) -> datetime.datetime | None:
    """Converte il campo `begin` di Kimai in un datetime naive locale.

    Kimai restituisce `%Y-%m-%d %H:%M:%S` oppure ISO 8601. Un valore
    aware viene convertito nell'ora locale e reso naive, cosi' i
    confronti con `_wall_clock()` restano omogenei. Restituisce None
    per valori mancanti, non stringa o non parsabili.
    """
    if not isinstance(value, str):
        return None
    try:
        begin = datetime.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            begin = datetime.datetime.fromisoformat(value)
        except ValueError:
            return None
    if begin.tzinfo is not None:
        begin = begin.astimezone().replace(tzinfo=None)
    return begin
```

- [x] **Step 4: Usare l'helper in `check_active_session`**

In `check_active_session` sostituisci il blocco:

```python
        begin_str = payload.get("begin")
        if begin_str is None:
            return False

        try:
            begin = datetime.datetime.strptime(begin_str, "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            try:
                begin = datetime.datetime.fromisoformat(begin_str)
            except (TypeError, ValueError):
                return False
```

con:

```python
        begin = _parse_begin(payload.get("begin"))
        if begin is None:
            return False
```

- [x] **Step 5: Eseguire i test**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py -q`
Expected: PASS (tutti i test del file, inclusi i 7 nuovi)

- [x] **Step 6: Commit**

```bash
git add kemai_client/controller.py tests/test_controller.py
git commit -m "refactor(controller): estrai _parse_begin per il campo begin"
```

---

### Task 2: `start()` gestisce gli errori del controllo sessione attiva

**Files:**
- Modify: `kemai_client/controller.py` (`start`)
- Test: `tests/test_controller.py` (append in fondo al file)

- [x] **Step 1: Scrivere i test che falliscono**

Appendi in fondo a `tests/test_controller.py`:

```python
class TestStartActiveSessionErrors:
    """start() non deve propagare errori del controllo sessione attiva."""

    def _ready(self, client):
        ctrl, _ = _ready_controller(client)
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        return ctrl

    def test_lookup_error_does_not_start(self):
        client = FakeClient()
        client.get_active_timesheet = MagicMock(
            side_effect=KimaiNetworkError("Rete caduta")
        )
        ctrl = self._ready(client)

        ctrl.start()

        assert ctrl.is_running() is False
        assert ctrl.last_error
        assert not any(c[0] == "start_timesheet" for c in client.calls)

    def test_missing_begin_does_not_start(self):
        client = FakeClient()
        client.set_active_timesheet({"id": 1})
        ctrl = self._ready(client)

        ctrl.start()

        assert ctrl.is_running() is False
        assert ctrl.last_error == t("err_response")
        assert not any(c[0] == "start_timesheet" for c in client.calls)

    def test_non_dict_payload_does_not_start(self):
        client = FakeClient()
        client.set_active_timesheet("risposta inattesa")
        ctrl = self._ready(client)

        ctrl.start()

        assert ctrl.is_running() is False
        assert ctrl.last_error == t("err_response")
        assert not any(c[0] == "start_timesheet" for c in client.calls)
```

- [x] **Step 2: Eseguire i test e verificare il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py::TestStartActiveSessionErrors -q`
Expected: `test_lookup_error_does_not_start` FAIL con `KimaiNetworkError` propagata; gli altri due FAIL con `AttributeError`/`KeyError`

- [x] **Step 3: Implementare**

In `start()`, sostituisci il blocco:

```python
        # Verifica sovrapposizione con il blocco di 15 minuti (RF-06):
        # se esiste un timesheet attivo il cui begin arrotondato a 15 min
        # e' <= ora corrente, l'utente deve prima fermare l'attivita'.
        payload = self._client.get_active_timesheet()
        if payload is not None:
            begin = datetime.datetime.strptime(payload["begin"], "%Y-%m-%d %H:%M:%S")
            if self._overlaps_15min(begin):
                raise RuntimeError(t("err_overlap"))
```

con:

```python
        # Verifica sovrapposizione con il blocco di 15 minuti (RF-06):
        # se esiste un timesheet attivo il cui begin arrotondato a 15 min
        # e' <= ora corrente, l'utente deve prima fermare l'attivita'.
        # Se non possiamo leggere la sessione attiva, non avviamo: senza
        # quel dato non sappiamo se ci sarebbe una sovrapposizione.
        try:
            payload = self._client.get_active_timesheet()
        except KimaiError as exc:
            self._handle_kimai_error(exc, "start_timesheet")
            return

        if payload is not None:
            raw_begin = payload.get("begin") if isinstance(payload, dict) else None
            begin = _parse_begin(raw_begin)
            if begin is None:
                self._handle_kimai_error(
                    KimaiError(t("err_response")), "start_timesheet"
                )
                return
            if self._overlaps_15min(begin):
                raise RuntimeError(t("err_overlap"))
```

Aggiorna la docstring di `start()`: `Solleva RuntimeError solo se un timesheet e' gia' in corso (locale) o se quello attivo sul server si sovrappone; gli errori API finiscono in last_error e non vengono propagati.`

- [x] **Step 4: Eseguire i test**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py -q`
Expected: PASS (inclusi i test esistenti di `TestOverlap`)

- [x] **Step 5: Commit**

```bash
git add kemai_client/controller.py tests/test_controller.py
git commit -m "fix(controller): start non propaga errori del controllo sessione attiva"
```

---

### Task 3: `stop()` gestisce ogni `KimaiError`

**Files:**
- Modify: `kemai_client/controller.py` (`stop`, import degli errori)
- Test: `tests/test_controller.py` (append in fondo al file)

- [x] **Step 1: Scrivere i test che falliscono**

Appendi in fondo a `tests/test_controller.py`:

```python
class TestStopAnyKimaiError:
    """stop() non deve propagare errori API: il timer resta in corso."""

    @pytest.mark.parametrize(
        "error",
        [KimaiAuthError("Token scaduto"), KimaiError("Errore del server")],
    )
    def test_stop_keeps_timer_on_any_kimai_error(self, error):
        client = FakeClient()
        ctrl, _ = _ready_controller(client)
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        started_label = ctrl.started_at_label()
        client.stop_timesheet = MagicMock(side_effect=error)

        ctrl.stop()

        assert ctrl.is_running() is True
        assert ctrl.started_at_label() == started_label
        assert ctrl.last_error
```

- [x] **Step 2: Eseguire i test e verificare il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py::TestStopAnyKimaiError -q`
Expected: FAIL, l'eccezione `KimaiAuthError`/`KimaiError` esce da `stop()`

- [x] **Step 3: Implementare**

In `stop()`, sostituisci:

```python
        except KimaiNetworkError:
            # Rete caduta: il timer continua a girare, e cosi' deve
            # restare l'attivita'. Azzerare qui mostrerebbe 00:00:00 per
            # un lavoro che sul server e' ancora aperto.
            self._last_error_msg = t("err_network")
            # Non chiamiamo log_exception qui per il test di network loss.
            self.notify()
```

con:

```python
        except KimaiError as exc:
            # Il server non ha confermato la chiusura (rete, auth, 4xx/5xx):
            # il timer continua a girare, e cosi' deve restare l'attivita'.
            # Azzerare qui mostrerebbe 00:00:00 per un lavoro che sul
            # server e' ancora aperto.
            self._handle_kimai_error(exc, "stop_timesheet")
```

Aggiorna la docstring: `Ferma un timesheet. Se il server non conferma la chiusura, lo stato resta invariato e il timer continua.`

- [x] **Step 4: Pulire l'import inutilizzato**

In `controller.py` sostituisci:

```python
from kemai_client.api.errors import KimaiAuthError, KimaiError, KimaiNetworkError
```

con:

```python
from kemai_client.api.errors import KimaiError
```

`KimaiAuthError` e `KimaiNetworkError` non sono più usati nel modulo (verifica con `grep` prima del commit).

- [x] **Step 5: Eseguire i test**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py -q`
Expected: PASS (incluso `TestNetworkLoss` esistente)

- [x] **Step 6: Commit**

```bash
git add kemai_client/controller.py tests/test_controller.py
git commit -m "fix(controller): stop gestisce ogni KimaiError senza azzerare il timer"
```

---

### Task 4: `create_project()` restituisce `None` se la creazione fallisce

**Files:**
- Modify: `kemai_client/controller.py` (`create_project`)
- Test: `tests/test_controller.py` (append in fondo al file)

- [x] **Step 1: Scrivere i test che falliscono**

Appendi in fondo a `tests/test_controller.py`:

```python
class TestCreateProjectErrors:
    def test_create_project_returns_none_on_kimai_error(self):
        client = FakeClient()
        client.create_project = MagicMock(side_effect=KimaiError("Errore server"))
        ctrl, _ = _ready_controller(client)

        result = ctrl.create_project("Nuovo", 1)

        assert result is None
        assert ctrl.last_error

    def test_create_project_returns_project_when_reload_fails(self):
        client = FakeClient()

        def failing_list(customer_id):
            raise KimaiError("reload fallito")

        client.list_projects = failing_list
        ctrl, _ = _ready_controller(client)

        result = ctrl.create_project("Nuovo", 1)

        assert isinstance(result, Project)
        assert result.name == "Nuovo"
        assert ctrl.last_error
```

- [x] **Step 2: Eseguire i test e verificare il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py::TestCreateProjectErrors -q`
Expected: FAIL, `KimaiError` propagata da `create_project()`

- [x] **Step 3: Implementare**

Sostituisci `create_project` con:

```python
    def create_project(self, name: str, customer_id: int) -> Project | None:
        """Crea un progetto e ricarica l'elenco del cliente.

        Restituisce None se la creazione fallisce. Se la creazione riesce
        ma il reload fallisce, restituisce comunque il progetto creato:
        e' gia' sul server e un retry ne creerebbe un duplicato.
        """
        try:
            project = self._client.create_project(name, customer_id)
        except KimaiError as exc:
            self._handle_kimai_error(exc, "create_project")
            return None

        try:
            self._projects = self._client.list_projects(customer_id)
            self._truncated = self._client.last_list_truncated
        except KimaiError as exc:
            self._handle_kimai_error(exc, "list_projects")
            return project

        self.notify()
        return project
```

- [x] **Step 4: Eseguire i test**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py -q`
Expected: PASS (incluso `TestCreateProject` esistente)

- [x] **Step 5: Commit**

```bash
git add kemai_client/controller.py tests/test_controller.py
git commit -m "fix(controller): create_project gestisce gli errori e restituisce None"
```

---

### Task 5: `notify()` logga i subscriber che falliscono

**Files:**
- Modify: `kemai_client/controller.py` (`notify`)
- Test: `tests/test_controller.py` (import `logging` + append in fondo)

- [x] **Step 1: Scrivere il test che fallisce**

In cima a `tests/test_controller.py`, aggiungi `import logging` accanto agli altri import standard:

```python
import datetime
import logging
import time
```

Appendi in fondo al file:

```python
class TestNotifySubscriberErrors:
    def test_failing_subscriber_does_not_stop_the_others(self, caplog):
        ctrl, _ = _ready_controller()
        calls = []

        def boom():
            calls.append("boom")
            raise RuntimeError("subscriber rotto")

        def second():
            calls.append("second")

        ctrl.subscribe(boom)
        ctrl.subscribe(second)

        with caplog.at_level(logging.ERROR, logger="kimai"):
            ctrl.notify()

        assert calls == ["boom", "second"]
        assert "subscriber" in caplog.text
```

- [x] **Step 2: Eseguire il test e verificare il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py::TestNotifySubscriberErrors -q`
Expected: FAIL su `assert "subscriber" in caplog.text`

- [x] **Step 3: Implementare**

Sostituisci `notify` con:

```python
    def notify(self) -> None:
        """Chiama tutti i subscriber. Se uno fallisce non interrompe gli altri."""
        for fn in self._subscribers:
            try:
                fn()
            except Exception as exc:
                # Un subscriber che crasha non deve fermare gli altri,
                # ma il bug deve restare visibile nel log.
                log_exception(self._logger, exc, "subscriber")
```

- [x] **Step 4: Eseguire i test**

Run: `.venv\Scripts\python.exe -m pytest tests/test_controller.py -q`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add kemai_client/controller.py tests/test_controller.py
git commit -m "fix(controller): logga gli errori dei subscriber in notify"
```

---

### Task 6: `MainWindow` mostra gli errori gestiti dal controller

**Files:**
- Modify: `kemai_client/ui/main_window.py` (`_on_toggle`)
- Test: `tests/test_main_window.py` (append in fondo al file)

- [x] **Step 1: Scrivere i test che falliscono**

Appendi in fondo a `tests/test_main_window.py`:

```python
class TestToggleShowsControllerErrors:
    def _window(self, controller):
        win = MainWindow.__new__(MainWindow)
        win._controller = controller
        win._entry_description = Mock()
        win._entry_description.get.return_value = "descrizione"
        return win

    def test_toggle_error_is_shown_in_description(self):
        ctrl = Mock()
        ctrl.last_error = "Rete non disponibile"
        win = self._window(ctrl)

        win._on_toggle()

        win._entry_description.delete.assert_called_once()
        win._entry_description.insert.assert_called_once_with(
            0, "Rete non disponibile"
        )

    def test_overlap_message_is_shown_even_without_last_error(self):
        ctrl = Mock()
        ctrl.last_error = ""
        ctrl.toggle.side_effect = RuntimeError(t("err_overlap"))
        win = self._window(ctrl)

        win._on_toggle()

        win._entry_description.insert.assert_called_once_with(
            0, t("err_overlap")
        )
```

- [x] **Step 2: Eseguire i test e verificare il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_main_window.py::TestToggleShowsControllerErrors -q`
Expected: FAIL (`insert` non chiamato quando `toggle()` non solleva; messaggio vuoto nel caso `RuntimeError`)

- [x] **Step 3: Implementare**

Sostituisci `_on_toggle` con:

```python
    def _on_toggle(self) -> None:
        description = self._entry_description.get()
        try:
            self._controller.toggle(description)
        except RuntimeError as exc:
            # err_active / err_overlap: il controller non li mette in
            # last_error, quindi usiamo il testo dell'eccezione.
            message = self._controller.last_error or str(exc)
        else:
            # Errori API (rete, auth, 4xx/5xx) gia' gestiti dal controller.
            message = self._controller.last_error

        if message:
            self._entry_description.delete(0, tk.END)
            self._entry_description.insert(0, message)
```

- [x] **Step 4: Eseguire i test**

Run: `.venv\Scripts\python.exe -m pytest tests/test_main_window.py -q`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add kemai_client/ui/main_window.py tests/test_main_window.py
git commit -m "fix(ui): mostra in descrizione gli errori gestiti dal controller"
```

---

### Task 7: `ProjectDialog` resta aperto se la creazione fallisce

**Files:**
- Modify: `kemai_client/ui/project_dialog.py` (`_on_save`)
- Test: `tests/test_settings_dialog.py` (append in fondo al file)

- [x] **Step 1: Scrivere il test che fallisce**

Appendi in fondo a `tests/test_settings_dialog.py`:

```python
class TestProjectDialogError:
    def test_create_project_error_keeps_dialog_open_and_shows_message(self, tk_root):
        from kemai_client.models import Customer

        ctrl = _controller()
        ctrl.customers = [Customer(1, "Acme")]
        ctrl.create_project.return_value = None
        ctrl.last_error = "Errore di rete"

        dlg = ProjectDialog(tk_root, ctrl, preselected_customer=1)
        try:
            dlg._entry_name.insert(0, "Nuovo")
            dlg.save()

            assert dlg.result is None
            assert dlg._window.winfo_exists()
            assert dlg._lbl_error.cget("text") == "Errore di rete"
        finally:
            dlg._window.destroy()
```

- [x] **Step 2: Eseguire il test e verificare il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_settings_dialog.py::TestProjectDialogError -q`
Expected: FAIL, la finestra viene distrutta e il label resta vuoto

- [x] **Step 3: Implementare**

In `_on_save`, sostituisci:

```python
        customer_id = self._controller.customers[customer_idx].id
        self._result = self._controller.create_project(name, customer_id)
        self._window.destroy()
```

con:

```python
        customer_id = self._controller.customers[customer_idx].id
        project = self._controller.create_project(name, customer_id)
        if project is None:
            # Errore gia' gestito dal controller: il dialog resta aperto
            # cosi' l'utente puo' correggere o riprovare.
            self._lbl_error.configure(text=self._controller.last_error)
            return

        self._result = project
        self._window.destroy()
```

- [x] **Step 4: Eseguire i test**

Run: `.venv\Scripts\python.exe -m pytest tests/test_settings_dialog.py -q`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add kemai_client/ui/project_dialog.py tests/test_settings_dialog.py
git commit -m "fix(ui): il dialog progetto mostra l'errore e resta aperto"
```

---

### Task 8: Verifica finale

**Files:** nessuna modifica attesa.

- [x] **Step 1: Suite completa**

Run: `.venv\Scripts\python.exe -m pytest -q`
Expected: `286 passed` (268 esistenti + 18 nuovi), 0 failed

- [x] **Step 2: Controlli statici rapidi**

Run:

```bash
rg -n "except KimaiNetworkError" kemai_client
rg -n "print\(" kemai_client
git diff --check
```

Expected:
- nessun match per `except KimaiNetworkError`
- nessun match per `print(` nel pacchetto
- `git diff --check` senza output

- [x] **Step 3: Rileggere i criteri di accettazione**

Apri `docs/superpowers/specs/2026-12-09-error-handling-robustness-design.md` e verifica AC1-AC9 riga per riga. Se un criterio non ha un test, aggiungilo prima di chiudere.

- [x] **Step 4: Commit finale**

```bash
git add -A
git commit -m "test: copri i criteri di accettazione della robustezza errori"
```

- [x] **Step 5: Riepilogo per il reviewer**

Prepara per il reviewer: elenco dei commit (`git log --oneline main..HEAD`), output di `pytest -q`, e diff completo (`git diff main...HEAD`). Nessun merge: attende la review.

---

**Piano completato il 2026-12-11.** Tutti i 8 task implementati e mergeati su `main`. Test suite: 286 passed, 0 failed.
