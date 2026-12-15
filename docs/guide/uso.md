# Guida all'uso — Kemai Desktop Client

> **Nota:** questa guida descrive il comportamento effettivo del software
> installato. Si basa sul codice sorgente del repository.

---

## 1. Prima connessione

### 1.1 Finestra Impostazioni

All'avvio, se non esiste un file di configurazione (il primo avvio),
appare la finestra **Impostazioni**.

Campi:

| Campo | Descrizione |
|---|---|
| **Host** | URL completo del server Kimai, es. `https://crono.bonificaumbra.local` |
| **Nome utente** | Nome utente del server Kimai |
| **Token** | Token API generato nel pannello Kimai (campo nascosto `show="*"`). |

Opzioni:

- **Chiudi nel vassoio di sistema** — se la casella è attiva, la X della
  finestra nasconde l'app nel vassoio invece di chiuderla.
- **Ignora la verifica del certificato TLS** — per server interni
  con certificato autofirmato o non fidato. Disattivata di default.

Pulsanti:

- **Prova** — verifica le credenziali senza salvare. Se l'autenticazione
  fallisce, l'etichetta di stato diventa rossa con il messaggio.
- **Annulla** — chiude la finestra. Al primo avvio, se non si salva,
  l'app termina.
- **Salva** — salva la configurazione in modo atomico
  (`%APPDATA%\KimaiClient\config.json`, scrittura `.tmp` → `os.replace()`)
  e chiude la finestra.

### 1.2 Generazione del Token API

1. Accedi al pannello Web di Kimai con le tue credenziali.
2. Vai su **Impostazioni utente** → **Token API** (o "Access tokens").
3. Clicca **Genera nuovo token** (dai un nome identificativo, es. "Desktop").
4. **Copia subito il token** — non sarà più visibile dopo la chiusura del dialog.
5. Incollalo nel campo **Token** della finestra Impostazioni.

> Il token è memorizzato in chiaro su disco (scelta deliberata):
> il file è sotto `%APPDATA%`, per utente, e non viene tracciato da git.

---

## 2. Sessioni: avvia, ferma, cronometro

### 2.1 Finestra principale (282×312 px)

La finestra contiene:

1. **Selettore Cliente** (combobox, `readonly`)
2. **Selettore Progetto** (combobox, `readonly`)
3. **Selettore Attività** (combobox, `readonly`)
4. **Campo Descrizione** — testo libero per l'attività (opzionale, non inviato se vuoto).
5. **Pulsante centrale** (ottagono 72×72 px) — alterna *Avvia* / *Ferma*.
6. **Avviato il** — data/ora in sola lettura (sorgente: `begin` dell'API).
7. **Cronometro** — HH:MM:SS, aggiornamento ogni 1 secondo (`1000 ms`).

### 2.2 Cascata Cliente → Progetto → Attività

La selezione è **cascata**:

1. Scegli un **Cliente** → il controller chiama `list_projects(cliente_id)`.
2. Scegli un **Progetto** → il controller chiama `list_activities(project_id)`.
3. Scegli un'**Attività** → la cascata è completa.

Il pulsante diventa abilitato (**Avvia**) solo quando tutti e tre i
selettori sono compilati e nessun timesheet è già in corso
(`can_start()`: `customer_id is not None`, `project_id is not None`,
`activity_id is not None`, `timesheet_id` è `None`).

> Se l'elenco supera 200 elementi, il server tronca la risposta e in basso
> appare l'avviso arancione: *"Elenco limitato: seleziona un altro
> elemento per vederne altri"*.

### 2.3 Avvio

Premi il pulsante centrale quando mostra **Avvia**. Il controller:

1. Verifica che non esista un timesheet attivo (`get_active_timesheet()`).
2. Verifica la **sovrapposizione di 15 minuti** (RF-06): se un timesheet attivo
   ha il `begin` arrotondato per eccesso al prossimo blocco di 15 min
   (`round_up_to_15min(begin)`) <= ora corrente, solleva `err_overlap`
   ("L'attività precedente è ancora in corso. Ferma prima.") e **non avvia**.
3. Chiama `start_timesheet(project_id, activity_id, begin=ora_attuale, description)`
   e riceve il `timesheet_id`.

### 2.4 Cronometro

Il cronometro mostra `HH:MM:SS` e si aggiorna ogni secondo.
La base di calcolo è `_started_at` (monotonic clock).
Quando la chiusura del timesheet va a buon fine, il cronometro si azzera.

### 2.5 Ferma

Premi il pulsante centrale quando mostra **Ferma**. Il controller:

1. Chiama `stop_timesheet(timesheet_id)`.
2. Se il server conferma: azzera il cronometro, il campo "Avviato il" e la
   descrizione.
3. Se il server **non conferma** (rete, auth, 4xx/5xx): lo stato resta
   invariato, il timer continua a girare. L'attività sul server resta aperta.

### 2.6 Arrotondamento 15 minuti

Il server Kimai arrotonda il `begin` di un timesheet per eccesso al
prossimo blocco di 15 minuti. Il client **previene sovrapposizioni**:

- Se un timesheet attivo ha il `begin` arrotondato a 15 min <= ora corrente,
  l'avvio viene bloccato con l'errore `"L'attività precedente è ancora in corso. Ferma prima."`.
- Esempio: se un timesheet è iniziato alle 09:07, il suo inizio viene arrotondato
  alle 09:15. Un nuovo avvio alle 09:20 viene quindi bloccato: occorre prima
  fermare il timesheet già attivo.

---

## 3. Progetti e Clienti

### 3.1 Selezione

La finestra principale presenta **tre combobox a cascata**:

| Riga | Widget | Etichetta |
|---|---|---|
| 1 | `ttk.Combobox` `readonly` | Cliente |
| 2 | `ttk.Combobox` `readonly` | Progetto |
| 3 | `ttk.Combobox` `readonly` | Attività |

Non esiste una quarta combobox. Il campo **Descrizione** è una casella di
testo a riga singola.

### 3.2 Creazione di un nuovo progetto

Dal menu **File → Nuovo progetto** (o `on_new_project()`), si apre un
dialog modale (`ProjectDialog`, 280×160 px) con:

- Campo **Nome** (obbligatorio; se vuoto → avviso rosso *"Il nome non può essere vuoto"*).
- Combobox **Cliente** (pre-selezionato se un cliente era già attivo nella finestra principale).
- Pulsanti **Salva** / **Annulla**.

Il controller chiama `create_project(nome, cliente_id)` e ricarica
l'elenco dei progetti del cliente.

---

## 4. Errori comuni

### 4.1 Errore di rete

- **Sintomo:** durante **Prova** nelle Impostazioni l'etichetta di stato diventa
  rossa; nella finestra principale il messaggio compare nel campo Descrizione.
- **Causa:** server non raggiungibile, DNS non risolto, connessione interrotta.
- **Azione:** verificare la connessione e l'URL dell'Host.

### 4.2 Errore di autenticazione

- **Sintomo:** il messaggio *"Autenticazione non valida. Verifica host e token."*
  appare nell'etichetta rossa delle Impostazioni o nel campo Descrizione della
  finestra principale.
- **Causa:** token scaduto, token errato, nome utente errato.
- **Azione:** rigenerare il token nel pannello Kimai e reinserirlo
  nelle Impostazioni.

### 4.3 Sessione attiva / sovrapposizione

- **Sintomo:** durante un tentativo di avvio può apparire *"Un'attività è già in corso"*
  oppure *"L'attività precedente è ancora in corso. Ferma prima."*.
- **Causa:** un timesheet era già aperto (forse da un'altra sessione).
- **Azione:** premere **Ferma** per chiudere il timesheet attivo.
  Il controller rileva automaticamente una sessione attiva all'avvio
  (`check_active_session()`) e riprende il cronometro da dove era.

### 4.4 Progetto senza attività
- **Sintomo:** messaggio *"Il progetto selezionato non ha attività"*
  (`err_project_no_activities`).
- **Causa:** il progetto scelto non ha attività associate.
- **Azione:** scegliere un progetto con attività disponibili.

### 4.5 [Troubleshooting](troubleshooting.md)

---

## 5. Uscita dall'app

Tutte le uscite (File → Esci, Modifica → Esci, menu del vassoio, X della
finestra) passano da un unico `exit_sequence`:

1. Richiede la chiusura del timesheet attivo (se presente).
2. Chiude il vassoio di sistema.
3. Distrugge la finestra.

Se il server non conferma la chiusura del timesheet, l'errore viene registrato
nel log ma l'uscita dall'app prosegue comunque.

Se è attiva la casella **Chiudi nel vassoio di sistema**, la X
nasconde la finestra (`root.withdraw()`) invece di uscire:
l'attività continua a girare nel vassoio.
