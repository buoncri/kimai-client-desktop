# Onboarding — Kimai Desktop Client

## Cos'è

Il **Kimai Desktop Client** è un'applicazione desktop in Python/Tkinter che funge da
interfaccia grafica locale per l'API REST del server **Kimai** (time tracking).
Permette di avviare/fermare timesheet, navigare la cascata Cliente → Progetto →
Attività e controllare il cronometro da un pulsante nel vassoio di sistema.

Serve a chi usa Kimai quotidianamente e preferisce un client desktop leggero
anziché l'interfaccia web.

## Prerequisiti

- **Python 3.10+** (3.12 consigliato)
- **Windows** 10 o 11

## Installazione

```bash
# Crea l'ambiente virtuale
python -m venv .venv

# Attivalo e installa le dipendenze
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Le dipendenze runtime sono **tre**: `requests`, `pystray` (che a sua volta
dipende da Pillow), e Tkinter (standard library).

## Esecuzione

```bash
.venv\Scripts\python.exe -m kemai_client
```

Al primo avvio appare la finestra **Impostazioni**: inserisci host, nome utente
e token API. Il pulsante "Salva" persiste la configurazione in
`%APPDATA%\KimaiClient\config.json` (scrittura atomica).

## Test

```bash
.venv\Scripts\python.exe -m pytest -q
```

La suite produce **268 test** (al momento della stesura di questa documentazione;
il numero può variare se vengono aggiunti nuovi test).

## Ordine di lettura consigliata

1. **[README.md](./README.md)** — questa pagina, panoramica generale.
2. **[architecture.md](./architecture.md)** — mappa dei moduli, flusso dati e
   regole architetturali.
3. **[conventions.md](./conventions.md)** — convenzioni di codice, naming e
   stile.
4. **[glossary.md](./glossary.md)** — glossario dei termini del dominio Kimai.
5. **[first-task.md](./first-task.md)** — primo task pratico per chi inizia
   a contribuire.

## Configurazione e sicurezza

La configurazione utente si trova in:

```
%APPDATA%\KimaiClient\config.json
```

Contiene host, username, token API, e preferenze di chiusura. Il token è
memorizzato in chiaro (scelta deliberata: su Windows DPAPI richiederebbe un
pacchetto aggiuntivo).

> ⚠️ **Il token non va mai committato.** Il file di configurazione non è
> tracciato da git, ma il `.gitignore` attuale contiene solo `config.json` e
> `*.local.json` come pattern generici; non include il percorso completo
> `%APPDATA%\KimaiClient\config.json`. Se il file di configurazione viene
> creato in una directory diversa, potrebbe essere tracciato per errore.

## Struttura dei file

```
kemai_client/
├── api/          # KimaiClient, endpoints, errori
├── ui/           # Finestre Tkinter
├── app.py        # Composizione (entry point: main())
├── controller.py # Stato unico, orchestrazione
├── config.py     # Persistenza su disco
├── tray.py       # Icona nel vassoio (pystray)
├── exit_handler.py
├── logging_setup.py
├── constants.py
├── i18n.py
├── models.py
└── geometry.py
```
