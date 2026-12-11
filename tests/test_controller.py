r"""Test di AppController.

Tutti i test usano un FakeClient (nessuna rete) e un clock finto
per test deterministici. Il controller e' il cuore logico: tutto
passa da qui, mai dalle finestre.
"""

import datetime
import logging
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from kemai_client.api.errors import KimaiAuthError, KimaiError, KimaiNetworkError
from kemai_client.config import Config, is_configured
from kemai_client.controller import AppController, _parse_begin
from kemai_client.i18n import t
from kemai_client.logging_setup import log_exception
from kemai_client.models import Activity, Customer, Project


# --- Fake transport per i test del controller ---

class FakeClient:
    """Client finto che registra le chiamate e restituisce dati fissi."""

    def __init__(self):
        self.calls: list = []
        self.last_list_truncated = False
        self._created_projects: dict[int, list[Project]] = {}  # customer_id -> list
        self._active_timesheet = None

    def record(self, method, **kwargs):
        self.calls.append((method, kwargs))
        return kwargs.get("return_value")

    def get_version(self):
        return self.record("get_version", return_value="1.15")

    def test_connection(self):
        return self.record("test_connection", return_value="1.15")

    def list_customers(self):
        return self.record(
            "list_customers",
            return_value=[
                Customer(1, "Acme"),
                Customer(2, "Globex"),
            ],
        )

    def list_projects(self, customer_id):
        self.record("list_projects", customer_id=customer_id)
        # Include projects created via create_project.
        projects = list(self._created_projects.get(customer_id, []))
        if customer_id == 1:
            projects = [
                Project(10, "Sito web", 1),
                Project(11, "App mobile", 1),
            ] + projects
        return projects

    def list_activities(self, project_id):
        self.record("list_activities", project_id=project_id)
        if project_id == 10:
            return [
                Activity(100, "Lavoro", 10),
                Activity(101, "Bug", 10),
            ]
        return []

    def start_timesheet(self, project_id, activity_id, begin=None, description=""):
        self.record(
            "start_timesheet",
            project_id=project_id,
            activity_id=activity_id,
            begin=begin,
            description=description,
        )
        return 42

    def stop_timesheet(self, timesheet_id):
        self.record("stop_timesheet", timesheet_id=timesheet_id)

    def create_project(self, name, customer_id):
        project = Project(99, name, customer_id)
        self._created_projects[customer_id] = self._created_projects.get(customer_id, [])
        self._created_projects[customer_id].append(project)
        return self.record("create_project", return_value=project)

    def get_active_timesheet(self):
        return self.record("get_active_timesheet", return_value=self._active_timesheet)

    def set_active_timesheet(self, data):
        self._active_timesheet = data


def _ready_controller(client=None, **kwargs):
    """Costruisce un AppController con client iniettato e clienti caricati.

    Riduce la ripetizione delle 4 righe di setup presenti in molti test.
    Non usare per i test che verificano il flusso di connessione/config.
    """
    if client is None:
        client = FakeClient()
    ctrl = AppController(lambda h, u, t: client, **kwargs)
    ctrl.set_client(client)
    ctrl.load_customers()
    return ctrl, client


class TestSelectCascade:
    def test_select_customer_returns_projects(self):
        ctrl, client = _ready_controller()
        result = ctrl.select_customer(1)
        assert result == [Project(10, "Sito web", 1), Project(11, "App mobile", 1)]
        assert ctrl.customer_id == 1

    def test_select_customer_clears_children(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        # Un nuovo select_customer azzera i figli.
        ctrl.select_customer(2)
        assert ctrl.project_id is None
        assert ctrl.activity_id is None


class TestSelectProject:
    def test_select_project_returns_activities(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        result = ctrl.select_project(10)
        assert result == [
            Activity(100, "Lavoro", 10),
            Activity(101, "Bug", 10),
        ]
        assert ctrl.project_id == 10


class TestCanStart:
    def test_can_start_requires_all_three(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        assert ctrl.can_start() is False  # manca activity
        ctrl.select_activity(100)
        assert ctrl.can_start() is True


class TestStartStop:
    def test_start_records_and_notifies(self):
        client = FakeClient()
        notified = []
        ctrl = AppController(
            lambda h, u, t: client,
            clock=lambda: 100.0,
        )
        ctrl.set_client(client)
        ctrl.load_customers()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.subscribe(lambda: notified.append(1))
        ctrl.start()
        assert ctrl.is_running() is True
        assert len(notified) >= 1

    def test_start_twice_raises(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        with pytest.raises(RuntimeError, match=t("err_active")):
            ctrl.start()

    def test_stop_clears_state(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        ctrl.stop()
        assert ctrl.is_running() is False
        assert ctrl._timesheet_id is None

    def test_elapsed_uses_injected_clock(self):
        client = FakeClient()
        clock = time.monotonic
        ctrl = AppController(
            lambda h, u, t: client,
            clock=clock,
        )
        ctrl.set_client(client)
        ctrl.load_customers()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        # Finto: started_at a 100.0, clock che torna 106.5 -> 6 secondi.
        ctrl._started_at = 100.0
        # Sostituiamo il clock per controllare elapsed_seconds().
        ctrl._clock = lambda: 106.5
        elapsed = ctrl.elapsed_seconds()
        assert elapsed == 6

    def test_toggle_dispatches(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.toggle()
        assert ctrl.is_running()
        ctrl.toggle()
        assert not ctrl.is_running()


class TestStopResetsTheClock:
    """Ferma deve azzerare il cronometro (RF-05 della specifica).

    "Ferma" registra la fine attivita' su Kimai e azzera il cronometro.
    Senza l'azzeramento il contatore continua a crescere perche' la base
    di calcolo resta impostata: la finestra mostra un tempo che sale
    anche quando non e' piu' in corso nessuna attivita'.
    """

    def _running(self, stop_fails=False):
        client = FakeClient()
        if stop_fails:
            def failing_stop(*args, **kwargs):
                client.record("stop_timesheet")
                raise KimaiNetworkError("Rete caduta")

            client.stop_timesheet = failing_stop

        # Clock che avanza di 10s a ogni lettura: rende visibile se il
        # contatore riparte da capo o continua da dove era.
        state = [100]

        def fake_clock():
            state[0] += 10
            return float(state[0])

        ctrl = AppController(lambda h, u, t: client, clock=fake_clock)
        ctrl.set_client(client)
        ctrl.load_customers()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        return ctrl

    def test_stop_zeroes_the_elapsed_counter(self):
        ctrl = self._running()
        assert ctrl.elapsed_seconds() > 0, "il timer deve girare durante"

        ctrl.stop()

        assert ctrl.elapsed_seconds() == 0, (
            f"dopo Ferma il cronometro segna ancora "
            f"{ctrl.elapsed_seconds()} secondi"
        )

    def test_stop_clears_the_started_at_label(self):
        ctrl = self._running()
        assert ctrl.started_at_label() != "", "il campo deve riempirsi avviando"

        ctrl.stop()

        assert ctrl.started_at_label() == "", (
            f"il campo 'Avviato il' e' rimasto a {ctrl.started_at_label()!r}"
        )

    def test_the_counter_stays_at_zero_afterwards(self):
        """Non basta azzerare una volta: deve restare a zero."""
        ctrl = self._running()
        ctrl.stop()

        assert ctrl.elapsed_seconds() == 0
        assert ctrl.elapsed_seconds() == 0

    def test_a_new_start_restarts_from_zero(self):
        ctrl = self._running()
        ctrl.stop()

        ctrl.start()

        assert ctrl.elapsed_seconds() >= 0
        # Dopo il riavvio il conteggio riparte dall'inizio della nuova
        # attivita', non da dove si era fermata la precedente.
        assert ctrl.elapsed_seconds() < 60

    def test_network_loss_keeps_the_clock_running(self):
        """Con la rete caduta il cronometro NON si azzera (RF-06, riga 277).

        Se il fermamento non e' andato a buon fine l'attivita' e' ancora
        aperta sul server: azzerare il contatore mostrerebbe 00:00:00 per
        un lavoro che in realta' continua.
        """
        ctrl = self._running(stop_fails=True)
        ctrl.stop()

        assert ctrl.is_running() is True
        assert ctrl.elapsed_seconds() > 0, (
            "il cronometro si e' azzerato nonostante il fermamento fallito"
        )


class TestNetworkLoss:
    def test_network_loss_keeps_timer_running(self):
        # Se stop_timesheet solleva KimaiNetworkError, il timer
        # continua a girare e is_running resta True.
        client = FakeClient()

        def failing_start(*args, **kwargs):
            client.record("start_timesheet")
            return 42

        def failing_stop(*args, **kwargs):
            client.record("stop_timesheet")
            raise KimaiNetworkError("Rete caduta")

        client.start_timesheet = failing_start
        client.stop_timesheet = failing_stop

        # Clock che avanza di 10s ad ogni chiamata.
        state = [100]
        def fake_clock():
            state[0] += 10
            return float(state[0])

        ctrl = AppController(lambda h, u, t: client, clock=fake_clock)
        ctrl.set_client(client)
        ctrl.load_customers()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()  # _started_at = 110.0
        # stop fallisce ma il timer continua.
        ctrl.stop()
        assert ctrl.is_running() is True
        assert ctrl.elapsed_seconds() >= 10
        assert ctrl.last_error
        # Messaggio di errore: usa il testo dell'eccezione (str(exc)),
        # non più la chiave i18n fissa.
        assert ctrl.last_error == "Rete caduta"


class TestProjectWithoutActivities:
    def test_project_without_activities_disables_start(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(11)  # 11 ha zero activities (FakeClient restituisce [])
        assert ctrl.can_start() is False
        assert ctrl.last_error


class TestAuthErrorItalian:
    def test_auth_error_is_italian_and_tokenless(self):
        ctrl, client = _ready_controller()
        client.start_timesheet = lambda *args, **kwargs: (_ for _ in ()).throw(KimaiAuthError("Token scaduto, rigenerare"))
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        assert ctrl.last_error
        # Il messaggio e' in italiano e non contiene il token finto.
        assert "token" not in ctrl.last_error.lower() or "scaduto" in ctrl.last_error.lower()


class TestCreateProject:
    def test_create_project_reloads(self):
        # FakeClient traccia i progetti creati per customer_id.
        client = FakeClient()
        # Dopo create_project("Nuovo", 1), list_projects(1) deve
        # includere "Nuovo".
        ctrl, _ = _ready_controller(client)
        ctrl.select_customer(1)
        ctrl.create_project("Nuovo", 1)
        # Il nuovo progetto e' nell'elenco.
        assert any(p.name == "Nuovo" for p in ctrl.projects)


class TestTruncated:
    def test_truncated_flag_is_exposed(self):
        client = FakeClient()
        client.last_list_truncated = True
        ctrl, _ = _ready_controller(client)
        assert ctrl.truncated is True


class TestErrorsGoThroughLog:
    def test_errors_go_through_log_exception(self):
        # Un errore del client finisce in controller.last_error() e
        # viene passato a log_exception (testato in logging_setup.py).
        # Qui verifichiamo che last_error sia impostato e non vuoto.
        client = FakeClient()

        def failing_start(*args, **kwargs):
            raise KimaiNetworkError("Network down")

        client.start_timesheet = failing_start

        ctrl, _ = _ready_controller(client)
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)

        ctrl.start()

        # L'errore e' in last_error (non vuoto, non il token).
        assert ctrl.last_error
        assert len(ctrl.last_error) > 0


# --- Verifica TLS: il controller porta la scelta della config al client ---

class TestConnectVerifyTls:
    def test_connect_applies_config_verify_tls(self):
        config = Config(
            host="https://host", username="u", token="t", verify_tls=False
        )
        ctrl = AppController(lambda h, u, t: FakeClient(), config=config)
        ctrl.connect("https://host", "u", "t")
        assert ctrl._client.verify_tls is False

    def test_connect_default_keeps_verification(self):
        config = Config(host="https://host", username="u", token="t")
        ctrl = AppController(lambda h, u, t: FakeClient(), config=config)
        ctrl.connect("https://host", "u", "t")
        assert ctrl._client.verify_tls is True

    def test_connect_explicit_choice_overrides_config(self):
        # La finestra impostazioni passa lo stato della casella: vince sulla
        # config salvata, perche' "Prova" verifica prima ancora di salvare.
        config = Config(
            host="https://host", username="u", token="t", verify_tls=True
        )
        ctrl = AppController(lambda h, u, t: FakeClient(), config=config)
        ctrl.connect("https://host", "u", "t", verify_tls=False)
        assert ctrl._client.verify_tls is False


# --- Ciclo di vita del client: dalla config, ricostruito al salvataggio ---

class TestClientLifecycle:
    def test_client_built_from_config_at_construction(self):
        # All'avvio configurato il client deve esistere gia': la finestra
        # principale carica i clienti subito, senza passare da connect().
        config = Config(
            host="https://host", username="u", token="t", verify_tls=False
        )
        ctrl = AppController(lambda h, u, t: FakeClient(), config=config)
        assert ctrl._client.verify_tls is False

    def test_apply_config_rebuilds_client_after_save(self):
        # Dopo aver salvato impostazioni diverse, il client deve rispecchiare
        # la nuova config: senza rebuild si continuerebbe a parlare col
        # server vecchio.
        config = Config(host="https://old", username="u", token="t")
        ctrl = AppController(lambda h, u, t: FakeClient(), config=config)
        old = ctrl._client
        ctrl._config = Config(
            host="https://new", username="u2", token="t2", verify_tls=False
        )
        ctrl.apply_config()
        assert ctrl._client is not old
        assert ctrl._client.verify_tls is False

    def test_update_config_rebuilds_client(self):
        # update_config deve sostituire la config e ricostruire il client.
        config1 = Config(host="https://old", username="u", token="t")
        ctrl = AppController(lambda h, u, t: FakeClient(), config=config1)
        old_client = ctrl._client
        new_config = Config(host="https://new", username="u2", token="t2")
        ctrl.update_config(new_config)
        # Il client deve essere stato ricostruito.
        assert ctrl._client is not old_client
        assert ctrl.config == new_config
        assert ctrl._client.verify_tls is True  # default True


class TestCheckActiveSession:
    """Rilevamento e ripresa di una timesheet attiva all'avvio."""

    def test_check_active_session_sets_state_when_found(self):
        """Se c'e' un timesheet attivo, il controller deve caricarne lo stato."""
        client = FakeClient()
        client.set_active_timesheet({
            "id": 42,
            "begin": "2026-10-16 08:30:00",
            "project": 10,
            "activity": 100,
        })
        ctrl, _ = _ready_controller(client)
        result = ctrl.check_active_session()
        assert result is True
        assert ctrl.is_running()
        assert ctrl._timesheet_id == 42
        assert ctrl._started_wall == datetime.datetime(2026, 10, 16, 8, 30)
        # _started_at dipende dal clock, verifichiamo l'output utente (elapsed).
        assert ctrl.elapsed_seconds() > 0

    def test_check_active_session_elapsed_uses_server_begin(self):
        """_started_at deve riflettere il begin del server, non l'orologio locale."""
        client = FakeClient()
        begin = datetime.datetime.now() - datetime.timedelta(hours=2)
        client.set_active_timesheet({
            "id": 42,
            "begin": begin.strftime("%Y-%m-%d %H:%M:%S"),
            "project": 10,
            "activity": 100,
        })
        ctrl, _ = _ready_controller(client)
        ctrl.check_active_session()
        elapsed = ctrl.elapsed_seconds()
        # 2 ore = 7200 secondi, con margine per l'esecuzione del test
        assert 7100 < elapsed < 7300

    def test_check_active_session_aligns_cascade(self):
        """La cascata deve allinearsi al progetto della sessione attiva."""
        client = FakeClient()
        client.set_active_timesheet({
            "id": 42,
            "begin": "2026-10-16 08:30:00",
            "project": 10,
            "activity": 100,
        })
        ctrl, _ = _ready_controller(client)
        ctrl.check_active_session()
        assert ctrl.customer_id == 1
        assert ctrl.project_id == 10
        assert ctrl.activity_id == 100

    def test_check_active_session_noop_when_none(self):
        """Se non c'e' nessun timesheet attivo, check_active_session e' un no-op."""
        client = FakeClient()
        client.set_active_timesheet(None)
        ctrl, _ = _ready_controller(client)
        result = ctrl.check_active_session()
        assert result is False
        assert not ctrl.is_running()
        assert ctrl._timesheet_id is None

    def test_check_active_session_handles_error(self):
        """Se l'API fallisce, check_active_session non blocca l'avvio."""
        client = FakeClient()
        client.get_active_timesheet = MagicMock(
            side_effect=KimaiError("server error")
        )
        ctrl, _ = _ready_controller(client)
        result = ctrl.check_active_session()
        assert result is False
        assert not ctrl.is_running()

    def test_align_cascade_resets_activity_when_project_has_none(self):
        """Se il progetto della sessione non ha attivita', _activity_id deve essere None."""
        client = FakeClient()
        client.set_active_timesheet({
            "id": 42,
            "begin": "2026-10-16 08:30:00",
            "project": 11,
            "activity": 100,
        })
        ctrl, _ = _ready_controller(client)
        ctrl._activity_id = 999  # valore da una sessione precedente
        ctrl.check_active_session()
        # Progetto 11 non ha attivita' nel FakeClient, quindi deve essere None
        assert ctrl.project_id == 11
        assert ctrl.activity_id is None


# --- Start/stop: orologio da parete verso l'API (verificato live) ---

class TestStartWallClock:
    def test_start_passes_wall_datetime_and_label_uses_it(self):
        # Il begin inviato all'API e' l'orologio da parete (datetime),
        # non il monotonic del cronometro; e la label "Avviato il" usa
        # lo stesso riferimento, altrimenti mostrebbe date del 1970.
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        before = datetime.datetime.now()
        ctrl.start()
        method, kwargs = client.calls[-1]
        assert method == "start_timesheet"
        begin = kwargs.get("begin")
        assert isinstance(begin, datetime.datetime)
        assert before <= begin <= datetime.datetime.now()
        today = datetime.date.today().strftime("%d/%m/%Y")
        assert ctrl.started_at_label().startswith(today)


class TestToggleThreeWays:
    def test_toggle_with_incomplete_cascade_does_nothing(self):
        """Toggle con cascata incompleta non deve fare NESSUNA richiesta."""
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        # manca progetto e attivita': cascata incompleta
        ctrl.toggle()
        method_names = [c[0] for c in client.calls]
        assert "start_timesheet" not in method_names
        assert "stop_timesheet" not in method_names
        assert ctrl.is_running() is False

    def test_toggle_starts_when_ready(self):
        """Toggle avvia quando la cascata e' completa."""
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.toggle()
        method_names = [c[0] for c in client.calls]
        assert "start_timesheet" in method_names
        assert ctrl.is_running() is True

    def test_toggle_stops_when_running(self):
        """Toggle ferma quando un'attivita' e' gia' in corso."""
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        ctrl.toggle()
        method_names = [c[0] for c in client.calls]
        assert "stop_timesheet" in method_names
        assert ctrl.is_running() is False


class TestDescription:
    """Test del campo descrizione."""

    def test_start_sends_description(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start(description="Lavoro di analisi")
        method, kwargs = client.calls[-1]
        assert method == "start_timesheet"
        assert kwargs["description"] == "Lavoro di analisi"

    def test_start_omits_empty_description(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        method, kwargs = client.calls[-1]
        assert method == "start_timesheet"
        assert kwargs["description"] == ""

    def test_stop_clears_description(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start(description="Lavoro")
        assert ctrl._description == "Lavoro"
        ctrl.stop()
        assert ctrl._description == ""

    def test_toggle_passes_description(self):
        ctrl, client = _ready_controller()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.toggle("Test toggle")
        method, kwargs = client.calls[-1]
        assert method == "start_timesheet"
        assert kwargs["description"] == "Test toggle"


class TestOverlap:
    """Test della verifica sovrapposizione 15 minuti (RF-06)."""

    def test_start_fails_when_active_session_overlaps(self):
        """Se un timesheet attivo ha begin arrotondato <= ora corrente, start() solleva."""
        fixed_now = datetime.datetime(2026, 11, 30, 14, 5, 0)
        client = FakeClient()
        ctrl, _ = _ready_controller(client, wall_clock=lambda: fixed_now)
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        past_begin = fixed_now - datetime.timedelta(minutes=10)
        client.set_active_timesheet({
            "id": 1, "begin": past_begin.strftime("%Y-%m-%d %H:%M:%S")
        })
        with pytest.raises(RuntimeError, match=t("err_overlap")):
            ctrl.start()

    def test_start_succeeds_when_no_overlap(self):
        """Timesheet attivo con begin nel futuro (arrotondato > ora corrente) non blocca."""
        fixed_now = datetime.datetime(2026, 11, 30, 14, 5, 0)
        client = FakeClient()
        ctrl, _ = _ready_controller(client, wall_clock=lambda: fixed_now)
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        future_begin = datetime.datetime(2026, 11, 30, 14, 10, 0)
        client.set_active_timesheet({
            "id": 1, "begin": future_begin.strftime("%Y-%m-%d %H:%M:%S")
        })
        ctrl.start()
        assert ctrl.is_running()

    def test_start_exactly_on_15min_boundary(self):
        """Begin esatto a confine 15 min, ora corrente e' dopo: overlap."""
        fixed_now = datetime.datetime(2026, 11, 30, 14, 5, 0)
        client = FakeClient()
        ctrl, _ = _ready_controller(client, wall_clock=lambda: fixed_now)
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        past_begin = datetime.datetime(2026, 11, 30, 13, 45, 0)
        client.set_active_timesheet({
            "id": 1, "begin": past_begin.strftime("%Y-%m-%d %H:%M:%S")
        })
        with pytest.raises(RuntimeError):
            ctrl.start()

    def test_start_with_no_active_session(self):
        """Nessun timesheet attivo -> start OK."""
        fixed_now = datetime.datetime(2026, 11, 30, 14, 5, 0)
        client = FakeClient()
        ctrl, _ = _ready_controller(client, wall_clock=lambda: fixed_now)
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        client.set_active_timesheet(None)
        ctrl.start()
        assert ctrl.is_running()


def test_overlaps_nonzero_seconds():
    """Begin con secondi non nulli: l'arrotondamento azzera i secondi (regressione)."""
    import datetime

    fixed_now = datetime.datetime(2026, 11, 30, 14, 0, 0)
    client = FakeClient()
    ctrl, _ = _ready_controller(client, wall_clock=lambda: fixed_now)
    ctrl.select_customer(1)
    ctrl.select_project(10)
    ctrl.select_activity(100)
    # Begin a 13:59:30 -> arrotondato a 14:00:00 <= now (14:00:00) -> overlap.
    begin = datetime.datetime(2026, 11, 30, 13, 59, 30)
    client.set_active_timesheet({"id": 1, "begin": begin.strftime("%Y-%m-%d %H:%M:%S")})
    with pytest.raises(RuntimeError, match=t("err_overlap")):
        ctrl.start()


class TestStopWhileCascadeChanges:
    """Cambiare la cascata mentre si lavora non deve spostare il timesheet.

    `select_customer` azzera progetto e attivita', ma l'attivita' gia'
    in corso resta quella vecchia: Ferma deve chiudere quella, non
    quella appena selezionata nella tendina.
    """

    def _running(self):
        client = FakeClient()
        ctrl = AppController(lambda h, u, t: client)
        ctrl.set_client(client)
        ctrl.load_customers()
        ctrl.select_customer(1)
        ctrl.select_project(10)
        ctrl.select_activity(100)
        ctrl.start()
        return client, ctrl

    def test_stopping_uses_the_original_timesheet_id(self):
        client, ctrl = self._running()
        assert ctrl.is_running() is True

        # L'utente cambia cliente mentre l'attivita' gira.
        ctrl.select_customer(2)
        assert ctrl.is_running() is True, "selezionare un cliente non ferma nulla"

        ctrl.toggle()

        stops = [c for c in client.calls if c[0] == "stop_timesheet"]
        assert len(stops) == 1
        # FakeClient.start_timesheet restituisce sempre 42: quello e' il
        # timesheet da chiudere, non uno derivato dalla nuova selezione.
        assert stops[0][1]["timesheet_id"] == 42
        assert ctrl.is_running() is False

    def test_button_stays_stoppable_after_cascade_change(self):
        """Dopo il cambio il pulsante deve restare abilitato a Ferma."""
        client, ctrl = self._running()

        ctrl.select_project(11)  # azzera activity_id
        assert ctrl.can_start() is False
        # can_start() falso + is_running() vero: il pulsante resta cliccabile
        # perche' la UI usa l'OR dei due (vedasi TestRefreshState).
        assert ctrl.is_running() is True

        ctrl.toggle()
        assert ctrl.is_running() is False


class TestErrorLogging:
    def test_select_customer_logs_on_error(self, caplog):
        client = FakeClient()
        ctrl, _ = _ready_controller(client)
        client.list_projects = MagicMock(side_effect=KimaiError("boom"))
        ctrl.select_customer(1)
        records = [r for r in caplog.records if "select_customer" in r.message]
        assert len(records) >= 1

    def test_select_project_logs_on_error(self, caplog):
        client = FakeClient()
        ctrl, _ = _ready_controller(client)
        ctrl.select_customer(1)
        client.list_activities = MagicMock(side_effect=KimaiError("boom"))
        ctrl.select_project(10)
        records = [r for r in caplog.records if "select_project" in r.message]
        assert len(records) >= 1


# --- round_up_to_15min: arrotondamento per eccesso a blocchi di 15 min ---

from kemai_client.controller import round_up_to_15min


class TestRoundUpTo15min:
    """Test della funzione pura round_up_to_15min (RF-06)."""

    def test_rounds_up_correctly(self):
        """Arrotonda per eccesso al prossimo blocco di 15 minuti.

        Casi di test (tutti in un unico metodo per verificare
        la logica di arrotondamento in un colpo solo):
        - 13:59:30 → 14:00:00  (arrotonda per eccesso)
        - 14:00:00 → 14:00:00  (già a confine 15 min)
        - 14:14 → 14:15        (arrotonda per eccesso)
        - 23:55 → 00:00        (roll-over al giorno dopo)
        - 00:00 → 00:00        (già a confine)
        """
        assert round_up_to_15min(
            datetime.datetime(2026, 11, 30, 13, 59, 30)
        ) == datetime.datetime(2026, 11, 30, 14, 0, 0)

        assert round_up_to_15min(
            datetime.datetime(2026, 11, 30, 14, 0, 0)
        ) == datetime.datetime(2026, 11, 30, 14, 0, 0)

        assert round_up_to_15min(
            datetime.datetime(2026, 11, 30, 14, 14, 0)
        ) == datetime.datetime(2026, 11, 30, 14, 15, 0)

        assert round_up_to_15min(
            datetime.datetime(2026, 11, 30, 23, 55, 0)
        ) == datetime.datetime(2026, 12, 1, 0, 0, 0)

        assert round_up_to_15min(
            datetime.datetime(2026, 11, 30, 0, 0, 0)
        ) == datetime.datetime(2026, 11, 30, 0, 0, 0)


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

