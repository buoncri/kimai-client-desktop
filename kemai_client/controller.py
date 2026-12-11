r"""AppController: stato unico dell'app, orchestrazione e notifica.

Tutta la logica delle finestre vive qui ed e' testabile senza Tkinter.
Le finestre non chiamano mai l'API: leggono solo gli attributi del
controller e lo notificano quando l'utente compie un'azione.

Flusso di dipendenze: controller -> api (KimaiClient, endpoint, errors)
Non importa Tkinter, non importa pystray.
"""

from __future__ import annotations

import datetime
import logging
import time
from typing import Callable, List, Optional

from kemai_client.api.client import KimaiClient
from kemai_client.api.errors import KimaiError
from kemai_client.config import Config, is_configured
from kemai_client.i18n import t
from kemai_client.logging_setup import log_exception
from kemai_client.models import Activity, Customer, Project



def round_up_to_15min(begin: datetime.datetime) -> datetime.datetime:
    """Arrotonda `begin` per eccesso al prossimo blocco di 15 minuti."""
    base = begin.replace(second=0, microsecond=0)
    minutes = base.minute
    remainder = minutes % 15
    next_minute = minutes if remainder == 0 else minutes - remainder + 15
    return base + datetime.timedelta(minutes=next_minute - base.minute)


def _parse_begin(value: object) -> datetime.datetime | None:
    """Converte il campo `begin` di Kimai in un datetime naive locale.

    Kimai restituisce `%Y-%m-%d %H:%M:%S` oppure ISO 8601. Un valore
    aware viene convertito nell'ora locale e reso naive, così i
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


class AppController:
    """Controlla lo stato dell'app e coordina le finestre.

    E' l'unico detentore dello stato. La UI legge i suoi attributi
    e lo notifica tramite `subscribe()`.

    Argomenti:
        client_factory: factory per creare il KimaiClient. Il default
            e' `lambda host, username, token: KimaiClient(host, username, token)`.
            Nei test si inietta un FakeClient.
        config: configurazione persistente. Se None si parte da zero.
        clock: funzione che restituisce il tempo corrente.
            Default `time.monotonic`. Iniettata per test deterministici.
        wall_clock: funzione che restituisce l'orario da parete corrente.
            Default `datetime.datetime.now`. Iniettata per test deterministici.
    """

    def __init__(
        self,
        client_factory: Callable[[str, str, str], KimaiClient] | None = None,
        config: Config | None = None,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], datetime.datetime] = datetime.datetime.now,
    ) -> None:
        self._client_factory = client_factory or (
            lambda host, username, token: KimaiClient(host, username, token)
        )
        self._config: Config = config or Config()
        self._clock = clock
        self._wall_clock = wall_clock

        # Il client esiste dal primo istante, costruito dalla config:
        # all'avvio configurato la finestra principale carica i dati
        # subito, senza passare da connect().
        self.apply_config()

        # Stato della cascata.
        self._customers: List[Customer] = []
        self._projects: List[Project] = []
        self._activities: List[Activity] = []
        self._customer_id: Optional[int] = None
        self._project_id: Optional[int] = None
        self._activity_id: Optional[int] = None
        self._timesheet_id: Optional[int] = None
        self._started_at: float = 0.0
        # L'istante di avvio in orologio da parete: e' il begin inviato
        # all'API e la fonte della label "Avviato il" (il monotonic non
        # ha un'epoca valida per fromtimestamp).
        self._started_wall: Optional[datetime.datetime] = None
        self._truncated: bool = False
        self._last_error_msg: str = ""
        self._description: str = ""

        # Subscriber.
        self._subscribers: List[Callable[[], None]] = []

        self._logger = logging.getLogger("kimai")

    # --- Attributi pubblici di sola lettura per la UI ---

    @property
    def config(self) -> Config:
        return self._config

    def update_config(self, config: Config) -> None:
        """Sostituisce la config e ricostruisci il client."""
        self._config = config
        self.apply_config()

    def check_active_session(self) -> bool:
        """Controlla se sul server c'e' gia' un timesheet attivo.

        All'avvio, se l'utente ha dimenticato di fermare una sessione,
        il server la tiene ancora aperta. Questo metodo la rileva e
        ricarica il suo stato nel controller, cosi' il cronometro riprende
        da dove era e il pulsante Ferma funziona subito.

        Restituisce:
            True se e' stata trovata e caricata una sessione attiva.
        """
        try:
            payload = self._client.get_active_timesheet()
        except KimaiError as exc:
            self._handle_kimai_error(exc, "check_active_session")
            return False

        if payload is None:
            return False

        identifier = payload.get("id", payload.get("ID"))
        if identifier is None:
            return False

        begin = _parse_begin(payload.get("begin"))
        if begin is None:
            return False

        self._timesheet_id = int(identifier)
        self._started_wall = begin
        # Calcola _started_at in modo che elapsed_seconds() restituisca
        # il tempo trascorso dal begin del server, non da ora.
        now_wall = self._wall_clock()
        elapsed_since_begin = (now_wall - begin).total_seconds()
        self._started_at = self._clock() - elapsed_since_begin
        self._last_error_msg = ""

        # Allinea la cascata: trova il cliente del progetto e carica
        # progetti/attivita' perche' i dropdown mostrino la selezione giusta.
        project_id = payload.get("project")
        if project_id is not None:
            self._align_cascade_to_project(int(project_id))

        self.notify()
        return True

    def _align_cascade_to_project(self, project_id: int) -> None:
        """Trova il cliente di un progetto e allinea la cascata.

        Il timesheet attivo referenzia un progetto, ma il server non
        diretta il cliente. Lo cerca tra i clienti noti e carica
        progetti/attivita' corrispondenti.
        """
        self._activity_id = None
        for customer in self._customers:
            try:
                projects = self._client.list_projects(customer.id)
            except KimaiError:
                continue
            for project in projects:
                if project.id == project_id:
                    self._customer_id = customer.id
                    self._project_id = project_id
                    self._projects = projects
                    self._truncated = self._client.last_list_truncated
                    activity_id = self._find_activity_in_project(project_id)
                    if activity_id is not None:
                        self._activity_id = activity_id
                        self._activities = self._client.list_activities(project_id)
                    return

    def _find_activity_in_project(self, project_id: int) -> Optional[int]:
        """Trova la prima attivita' di un progetto, se esiste."""
        try:
            activities = self._client.list_activities(project_id)
        except KimaiError:
            return None
        if activities:
            return activities[0].id
        return None

    @property
    def customers(self) -> List[Customer]:
        return self._customers

    @property
    def projects(self) -> List[Project]:
        return self._projects

    @property
    def activities(self) -> List[Activity]:
        return self._activities

    @property
    def customer_id(self) -> Optional[int]:
        return self._customer_id

    @property
    def project_id(self) -> Optional[int]:
        return self._project_id

    @property
    def activity_id(self) -> Optional[int]:
        return self._activity_id

    @property
    def truncated(self) -> bool:
        return self._truncated

    @property
    def last_error(self) -> str:
        return self._last_error_msg

    # --- Notifiche ---

    def subscribe(self, callback: Callable[[], None]) -> None:
        """Registra un callback chiamato a ogni cambio di stato."""
        self._subscribers.append(callback)

    def notify(self) -> None:
        """Chiama tutti i subscriber. Se uno fallisce non interrompe gli altri."""
        for fn in self._subscribers:
            try:
                fn()
            except Exception as exc:
                # Un subscriber che crasha non deve fermare gli altri,
                # ma il bug deve restare visibile nel log.
                log_exception(self._logger, exc, "subscriber")

    # --- Connessione ---

    def apply_config(self) -> None:
        """Ricostruisce il client dalla config corrente.

        Chiamato alla costruzione del controller e dopo ogni salvataggio
        delle impostazioni: il client deve sempre rispecchiare la
        configurazione attiva, altrimenti si continuerebbe a parlare
        col server vecchio.
        """
        self._client = self._client_factory(
            self._config.host, self._config.username, self._config.token
        )
        self._client.verify_tls = self._config.verify_tls

    def connect(
        self,
        host: str,
        username: str,
        token: str,
        *,
        verify_tls: bool | None = None,
    ) -> str:
        """Crea il client e restituisce la versione.

        Argomenti:
            host: URL dell'istanza Kimai.
            username: nome utente API.
            token: token API.
            verify_tls: verifica del certificato TLS. Se None usa il valore
                salvato nella config; la finestra impostazioni passa lo
                stato della casella per provare prima di salvare.

        Restituisce:
            Versione del server (es. "1.15").

        Solleva:
            KimaiAuthError: se le credenziali non sono valide.
        """
        self._client = self._client_factory(host, username, token)
        # Il factory resta a tre argomenti (contratto esistente): la scelta
        # TLS si applica sull'istanza, che la legge al momento della chiamata.
        self._client.verify_tls = (
            self._config.verify_tls if verify_tls is None else verify_tls
        )
        version = self._client.get_version()
        return version

    def set_client(self, client: KimaiClient) -> None:
        """Inietta un client già configurato.

        A differenza di `connect()`, non chiama l'API: assume che il client
        sia già pronto. In produzione è usato da `apply_config()`; nei test
        permette di iniettare un FakeClient senza toccare la rete.
        """
        self._client = client

    # --- Caricamento dati ---

    def load_customers(self) -> List[Customer]:
        """Carica la lista clienti dall'API.

        Imposta self.customers e self.truncated.
        """
        try:
            self._customers = self._client.list_customers()
            self._truncated = self._client.last_list_truncated
            self.notify()
        except KimaiError as exc:
            self._handle_kimai_error(exc, "load_customers")
            self._customers = []
            self._truncated = False
        return self._customers

    # --- Cascata ---

    def select_customer(self, customer_id: int) -> List[Project]:
        """Seleziona un cliente: carica i progetti e azzera figlio.

        Restituisce:
            Lista di Project per il cliente selezionato.
        """
        self._customer_id = customer_id
        self._project_id = None
        self._activity_id = None
        self._projects = []
        self._activities = []
        self._truncated = False

        try:
            self._projects = self._client.list_projects(customer_id)
            self._truncated = self._client.last_list_truncated
        except KimaiError as exc:
            self._handle_kimai_error(exc, "select_customer")

        self._last_error_msg = ""
        self.notify()
        return self._projects

    def select_project(self, project_id: int) -> List[Activity]:
        """Seleziona un progetto: carica le attivita' e azzera figlio.

        Restituisce:
            Lista di Activity per il progetto selezionato.
        """
        self._project_id = project_id
        self._activity_id = None
        self._activities = []
        self._truncated = False

        try:
            self._activities = self._client.list_activities(project_id)
            self._truncated = self._client.last_list_truncated
        except KimaiError as exc:
            self._handle_kimai_error(exc, "select_project")

        if not self._activities:
            self._last_error_msg = t("err_project_no_activities")

        self.notify()
        return self._activities

    def select_activity(self, activity_id: int) -> None:
        """Seleziona un'attivita' (nessuna chiamata API)."""
        self._activity_id = activity_id
        self._last_error_msg = ""
        self.notify()

    # --- Cronometro ---

    def can_start(self) -> bool:
        """True solo se cliente, progetto e attivita' sono scelti e
        nessun'attivita' e' in corso."""
        return (
            self._customer_id is not None
            and self._project_id is not None
            and self._activity_id is not None
            and not self._timesheet_id
        )

    def start(self, description: str = "") -> None:
        """Avvia un timesheet. Solleva RuntimeError se gia' in corso o se
        esiste un timesheet attivo il cui begin arrotondato a 15 min
        e' <= ora corrente; gli errori API finiscono in last_error e
        non vengono propagati.

        Argomenti:
            description: testo libero dell'attivit\u00e0. Vuoto = non inviato.
        """
        if self._timesheet_id:
            raise RuntimeError(t("err_active"))

        # Verifica sovrapposizione con il blocco di 15 minuti (RF-06):
        # se esiste un timesheet attivo il cui begin arrotondato a 15 min
        # e' <= ora corrente, l'utente deve prima fermare l'attivit\u00e0.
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

        begin = self._wall_clock()
        try:
            self._timesheet_id = self._client.start_timesheet(
                self._project_id, self._activity_id, begin=begin, description=description
            )
            self._started_at = self._clock()
            self._started_wall = begin
            self._description = description
            self._last_error_msg = ""
            self.notify()
        except KimaiError as exc:
            self._handle_kimai_error(exc, "start_timesheet")

    def stop(self) -> None:
        """Ferma un timesheet. Se il server non conferma la chiusura,
        lo stato resta invariato e il timer continua."""
        try:
            self._client.stop_timesheet(self._timesheet_id)
            self._timesheet_id = None
            # Fermare azzera anche il cronometro (RF-05 della specifica):
            # senza questo la base di calcolo resta impostata e il
            # contatore continua a salire anche senza attivita' in corso.
            self._started_at = 0.0
            self._started_wall = None
            self._description = ""
            self._last_error_msg = ""
            self.notify()
        except KimaiError as exc:
            # Il server non ha confermato la chiusura (rete, auth, 4xx/5xx):
            # il timer continua a girare, e cosi' deve restare l'attivita'.
            # Azzerare qui mostrerebbe 00:00:00 per un lavoro che sul
            # server e' ancora aperto.
            self._handle_kimai_error(exc, "stop_timesheet")

    def is_running(self) -> bool:
        return self._timesheet_id is not None

    def elapsed_seconds(self) -> int:
        if not self._started_at:
            return 0
        return int(self._clock() - self._started_at)

    def started_at_label(self) -> str:
        if self._started_wall is None:
            return ""
        return self._started_wall.strftime("%d/%m/%Y %H:%M")

    # --- Progetto ---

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

    def toggle(self, description: str = "") -> None:
        """Avvia o ferma a seconda dello stato della cascata.

        Se un'attivita' e' in corso la ferma.
        Se la cascata e' completa (cliente/progetto/attivita' scelti) avvia.
        Altrimenti e' un no-op: non deve fare richieste al server.
        """
        if self.is_running():
            self.stop()
        elif self.can_start():
            self.start(description)

    def set_description(self, description: str) -> None:
        """Imposta la descrizione per il prossimo avvio."""
        self._description = description

    # --- Errori ---

    def _handle_kimai_error(self, exc: KimaiError, context: str) -> str:
        """Passa un errore del client attraverso log_exception.

        Registra il dettaglio tecnico nel log e assegna il messaggio
        breve (già italiano) a self._last_error_msg.
        """
        self._last_error_msg = log_exception(self._logger, exc, context)
        self.notify()

    def _overlaps_15min(
        self, begin: datetime.datetime, now: datetime.datetime | None = None
    ) -> bool:
        """Verifica se un timesheet attivo si sovrappone al prossimo blocco di 15 min.

        Kimai arrotonda il begin per eccesso alle 15 min. Se l'arrotondamento
        e' <= ora corrente, il nuovo timesheet si sovrapporrebbe.
        """
        if now is None:
            now = self._wall_clock()
        rounded = round_up_to_15min(begin)
        return rounded <= now
