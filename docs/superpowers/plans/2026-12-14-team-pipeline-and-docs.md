# Team Pipeline + Documentazione Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Irreggimentare il processo di chiusura dei task della squadra subagent (procedure + script di verifica) e rinnovare la documentazione (README, guida d'uso, consolidamento note), validando il processo su due task reali eseguiti con la pipeline.

**Architecture:** Due track in un unico piano sequenziale (nessun task in parallelo, `max_models.llm=1`): Track 1 aggiunge una checklist di chiusura a `pi-bonk-workflow.md` e uno script Python `tools/check_task_closure.py` testato con pytest; Track 2 rinnova README, aggiunge `docs/guide/uso.md` e riordina i file bench in `docs/bench/`. Due task reali (T3, T7) eseguiti col team subagent producono osservazioni scritture nel ledger che validano (o correggono) le procedure.

**Tech Stack:** Python 3 (venv del repo), pytest, git, PowerShell per gli step shell.

**Spec:** `docs/superpowers/specs/2026-12-14-team-pipeline-and-docs-design.md`

## Global Constraints

- Italiano per documentazione, commit message orientativi e comunicazione.
- Nessuna modifica a `settings.json`, profili Pi, `user_models.json` senza conferma dell'utente.
- Nessun commit/merge/push senza conferma esplicita dell'utente (ogni step di commit va preceduto da conferma).
- Mai aggregare in un commit modifiche preesistenti non proprie.
- Mai indebolire test; suite sempre verde alla chiusura di ogni task.
- Un task alla volta; al ripartenza leggere ledger + git + suite e riprendere dal primo task senza `Task N: complete`.
- File note non committabili (bench/rag-eval e note sui test subagent) restano fuori dal repo salvo conferma caso per caso.
- Comando test: `.venv\Scripts\python.exe -m pytest -q`; baseline alla partenza: **286 passed**.
- Server Lemonade `http://127.0.0.1:13305` con `NO_PROXY=127.0.0.1,localhost` (per T3/T7).

## Review Focus

1. **Untracked files nel repo** — `git status --porcelain` produce linee `??` per bench/rag-eval che restano non committate per design: lo script le deve tollerare di default, altrimenti fallisce sempre su questo repo. → test `test_untracked_files_do_not_fail_clean_git` nel Task 2.
2. **Falso positivo su numeri di task multi-cifra** — `Task 1: complete` non deve matchare dentro `Task 11: complete` (e viceversa). → test `test_complete_line_matches_exact_task_number` nel Task 2.
3. **Ledger con righe `complete` duplicate/storiche** — un task può avere più righe `complete` nel tempo (come nel piano precedente): basta la presenza di almeno una. → test `test_multiple_complete_lines_are_accepted` nel Task 2.
4. **Script lanciato da CWD diverso** — i path del ledger e della repo vengono passati espliciti; lo script non deve dipendere dalla CWD. → test con `tmp_path` e path assoluti nel Task 2.
5. **Docs staccate dalla realtà** — README/guida che descrivono funzionalità o scorciatoie non presenti; i link interni che si rompono dopo lo spostamento dei bench (Task 6). → passo di verifica link/contenuto nei Task 4, 5, 6.

---

### Task 1: Checklist di chiusura nel workflow

**Files:**
- Modify: `pi-bonk-workflow.md` (sezioni "Regole operative" e nuova "Chiusura task")

**Interfaces:**
- Consumes: —
- Produces: testo delle regole usato dal Task 3/T7 (checklist chiusura) e dal Task 2 (coerenza: le voci della checklist sono ciò che lo script verifica).

- [ ] **Step 1: Aggiungere la sezione "Chiusura task"**

Dopo "Regole operative" in `pi-bonk-workflow.md`, inserisci:

```markdown
## Chiusura task — checklist obbligatoria

Prima di dichiarare un task fatto, TUTTE le voci:

1. Riga `Task N: complete (commit <sha>, ...)` nel ledger del piano,
   scritta SUBITO dopo il commit, non in un momento successivo.
2. Esistono `task-N-report.md` e `task-N-review.diff` nel ledger del piano.
3. `git status` pulito (untracked dichiarati accettati).
4. Suite verde (ultimo conteggio noto).
5. Nessuna modifica fuori scope del task.

## Regole esplicite

- Mai commit/merge/push senza conferma esplicita dell'utente.
- Mai aggregare in un commit modifiche preesistenti non proprie.
- Durante fix round o re-review: non fermarsi a metà.
- Regola di ripristino: al ripartenza leggere ledger + git log/status +
  suite e riprendere dal primo task senza `Task N: complete`.
- Verifica chiusura: `python tools/check_task_closure.py --ledger <path> --task N`
  (exit 0 = ok; exit 1 = elenco mancanze).
```

- [ ] **Step 2: Verifica di coerenza**

Leggi la sezione appena scritta e verifica che le voci 1-5 corrispondano
esattamente alle 4 verifiche del Task 2 (riga complete, report+review, git,
suite fuori scope). Segnala eventuali differenze nel report del task.

- [ ] **Step 3: Commit (dopo conferma dell'utente)**

```bash
git add pi-bonk-workflow.md
git commit -m "docs(workflow): aggiungi checklist chiusura task e regole esplicite"
```

Nota: `pi-bonk-workflow.md` ha modifiche preesistenti non committate dell'utente
(`M pi-bonk-workflow.md`): commitare SOLO dopo conferma esplicita, e solo se
l'utente accetta di includerle; altrimenti attendere.

---

### Task 2: Script di verifica chiusura

**Files:**
- Create: `tools/check_task_closure.py`
- Test: `tests/test_task_closure.py`

**Interfaces:**
- Consumes: —
- Produces:
  - `check_closure(ledger: Path, task: int, last_commit: str | None, require_clean_git: bool, repo: Path) -> list[str]` — restituisce la lista di problemi (vuota = ok).
  - `main(argv: list[str] | None = None) -> int` — CLI: `--ledger`, `--task` (obbligatori), `--last-commit`, `--repo` (default: CWD), `--no-clean-git`. Exit 0 se lista vuota, altrimenti 1 con le mancanze su stdout.

- [ ] **Step 1: Scrivere i test che falliscono**

Appendi `tests/test_task_closure.py`:

```python
import subprocess
from pathlib import Path
from tools.check_task_closure import check_closure, main

LEDGER_OK = """Task 1: base abc
Task 1: complete (commit abc123, review clean)
Task 2: base abc123
"""
LEDGER_NO_COMPLETE = """Task 1: base abc
Task 2: base abc123
"""

def _ledger(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "progress.md"
    p.write_text(content, encoding="utf-8")
    (tmp_path / "task-1-report.md").write_text("r", encoding="utf-8")
    (tmp_path / "task-1-review.diff").write_text("d", encoding="utf-8")
    return p

def test_complete_ledger_returns_no_problems(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert check_closure(_ledger(tmp_path, LEDGER_OK), 1, None, False, tmp_path) == []

def test_missing_complete_line_is_reported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    problems = check_closure(_ledger(tmp_path, LEDGER_NO_COMPLETE), 1, None, False, tmp_path)
    assert any("complete" in p for p in problems)

def test_missing_report_and_review_are_reported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "task-1-report.md").unlink()
    problems = check_closure(_ledger(tmp_path, LEDGER_OK), 1, None, False, tmp_path)
    assert any("report" in p for p in problems)
    assert any("review" in p for p in problems)

def test_complete_line_matches_exact_task_number(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    led = _ledger(tmp_path, "Task 11: complete (commit x)\n")
    problems = check_closure(led, 1, None, False, tmp_path)
    assert any("complete" in p for p in problems)

def test_multiple_complete_lines_are_accepted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    led = _ledger(tmp_path, LEDGER_OK + "Task 1: complete (commit def456)\n")
    assert check_closure(led, 1, None, False, tmp_path) == []

def test_untracked_files_do_not_fail_clean_git(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "nota-non-committata.md").write_text("x", encoding="utf-8")
    assert check_closure(_ledger(tmp_path, LEDGER_OK), 1, None, True, tmp_path) == []

def test_tracked_modification_fails_clean_git(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text("modificato", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path)
    subprocess.run(["git", "add", "README.md"], cwd=tmp_path)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "base"], cwd=tmp_path)
    (tmp_path / "README.md").write_text("cambiato", encoding="utf-8")
    problems = check_closure(_ledger(tmp_path, LEDGER_OK), 1, None, True, tmp_path)
    assert any("git" in p for p in problems)

def test_last_commit_must_appear_in_complete_line(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    problems = check_closure(_ledger(tmp_path, LEDGER_OK), 1, "ffffffff", False, tmp_path)
    assert any("commit" in p for p in problems)

def test_cli_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    led = _ledger(tmp_path, LEDGER_OK)
    assert main(["--ledger", str(led), "--task", "1", "--no-clean-git"]) == 0
    led2 = _ledger(tmp_path, LEDGER_NO_COMPLETE)
    assert main(["--ledger", str(led2), "--task", "1", "--no-clean-git"]) == 1
    assert "complete" in capsys.readouterr().out
```

- [ ] **Step 2: Eseguire i test per verificarne il fallimento**

Run: `.venv\Scripts\python.exe -m pytest tests/test_task_closure.py -q`
Expected: FAIL (ModuleNotFoundError: `tools.check_task_closure`)

- [ ] **Step 3: Implementare `tools/check_task_closure.py`**

- `check_closure` legge il ledger come testo e cerca con regex
  `^Task {task}: complete` (con `re.MULTILINE`): una riga che inizia esattamente
  con `Task N: complete` (niente match parziale su `Task 11`).
- Verifica presenza `task-{task}-report.md` e `task-{task}-review.diff`
  nella cartella del ledger.
- Se `require_clean_git`: `git status --porcelain` nel percorso `repo`;
  le righe che iniziano con `??` (untracked) vengono ignorate; ogni altra
  riga è un problema.
- Se `last_commit`: deve comparire nella riga `complete`.
- Nessuna dipendenza dalla CWD: tutti i path risolti esplicitamente.
- `main`: argparse con `--ledger`, `--task` (type int, obbligatori),
  `--last-commit`, `--repo`, `--no-clean-git`; stampa ogni problema;
  ritorna 0/1.
- `tools/__init__.py` vuoto se serve per l'import.

- [ ] **Step 4: Eseguire i test e la suite completa**

Run: `.venv\Scripts\python.exe -m pytest -q`
Expected: tutti verdi (286 + 9 nuovi = 295)

- [ ] **Step 5: Prova live sul ledger reale**

Run: `.venv\Scripts\python.exe tools\check_task_closure.py --ledger .superpowers\sdd\2026-12-09-error-handling-robustness\progress.md --task 8 --no-clean-git`
Expected: exit 0 (piano precedente ha riga `Task 8: complete` e report/review — nota: se manca `task-8-report.md`, il risultato è exit 1 e va annotato nel report come nota, non fixato qui)

- [ ] **Step 6: Commit (dopo conferma dell'utente)**

```bash
git add tools/check_task_closure.py tests/test_task_closure.py
git commit -m "feat(tools): aggiungi script verifica chiusura task"
```

---

### Task 3: Task reale #1 con la squadra → OSSERVAZIONE 1

**Files:**
- Modify: (task di codice approvato dall'utente — file definiti al momento)
- Modify: `.superpowers/sdd/<piano-del-task>/progress.md` (ledger del task)

**Interfaces:**
- Consumes: checklist chiusura (Task 1), script (Task 2).
- Produces: riga `Osservazione pipeline 1:` nel ledger del piano del task; eventuali correzioni a Task 1/2.

- [ ] **Step 1: Proporre un task reale e ottenere approvazione**

Proponi all'utente un task di codice piccolo e utile su questo repo
(es. un fix/ricerca/grep-driven da un elenco di candidati letto dal codice).
Fermati in attesa dell'approvazione: nessuna modifica prima del sì.

- [ ] **Step 2: Eseguire il task col nuovo processo**

Worker → reviewer → checklist chiusura (Task 1) → script (Task 2), un task alla
volta, con i vincoli Global. Nessun commit/merge/push senza conferma.

- [ ] **Step 3: Chiudere con lo script**

Run: `.venv\Scripts\python.exe tools\check_task_closure.py --ledger <ledger-del-task> --task <N>`
Expected: exit 0

- [ ] **Step 4: Scrivere l'Osservazione 1 nel ledger**

Appendi al ledger del piano del task:

```markdown
Osservazione pipeline 1: ledger aggiornato in tempo [sì/no]; review
documentata [sì/no]; chiusura pulita [sì/no]; violazioni/nota: ...
```

Se emergono mancanze correggibili nelle procedure: correggi Task 1/2
(brief+diff, commit dopo conferma) e annota la correzione accanto
all'osservazione.

---

### Task 4: README rinnovata

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: stato reale del repo (git log, struttura, conteggio test).
- Produces: README coerente; nessuna interfaccia per altri task.

- [ ] **Step 1: Leggere README attuale e raccogliere fatti**

Leggi `README.md`, elenca: funzionalità presenti davvero (da
`kemai_client/` e docs), requisiti, struttura repo, comandi test reali
(`.venv\Scripts\python.exe -m pytest -q`, conteggio reale al momento).

- [ ] **Step 2: Riscrivere README**

Sezioni: descrizione progetto · requisiti · installazione · avvio ·
uso base (link a `docs/guide/uso.md` dal Task 5 — se il file non esiste
ancora, il link viene aggiunto nel Task 5, non qui) · struttura repo ·
test (comando + conteggio reale) · link `docs/onboarding/`.
Non inventare funzionalità; italiano.

- [ ] **Step 3: Verificare link interni**

Run: verifica manuale che ogni link/`path` citato esista (`Test-Path` o lettura).
Expected: nessun link rotto.

- [ ] **Step 4: Suite verde + Commit (dopo conferma)**

Run: `.venv\Scripts\python.exe -m pytest -q` → verde.
```bash
git add README.md
git commit -m "docs: rinnova README con stato attuale e uso base"
```

---

### Task 5: Guida all'uso dell'app

**Files:**
- Create: `docs/guide/uso.md`

**Interfaces:**
- Consumes: comportamento reale di `kemai_client` (settings, sessioni, progetti).
- Produces: file `docs/guide/uso.md`; link dalla README (Step 3).

- [ ] **Step 1: Leggere il codice UI per descrivere solo fatti reali**

Leggi `kemai_client/ui/main_window.py`, `kemai_client/ui/settings_dialog.py`,
`kemai_client/ui/project_dialog.py` e il relativo i18n: cosa fa il pulsante
start/stop, come si apre settings, come si crea un progetto, quali errori
l'UI mostra (rete, auth, sovrapposizione).

- [ ] **Step 2: Scrivere `docs/guide/uso.md`**

Sezioni: connessione e impostazioni Kimai · sessioni di lavoro (start/stop,
timer, arrotondamento 15 min) · progetti e clienti · errori comuni e cosa
mostra l'UI (rete caduta, auth, sessione già attiva). Italiano, per chi usa
l'app. Solo fatti verificati al Step 1.

- [ ] **Step 3: Aggiungere il link dalla README**

Aggiungi nella README la voce "Guida all'uso" → `docs/guide/uso.md`.

- [ ] **Step 4: Verifica + Commit (dopo conferma)**

Verifica che ogni funzionalità citata nella guida esista nel codice
(riferimento file:line nel report del task). Suite verde.
```bash
git add docs/guide/uso.md README.md
git commit -m "docs: aggiungi guida all'uso dell'app e link dalla README"
```

---

### Task 6: Consolidamento note in `docs/bench/`

**Files:**
- Move: `docs/superpowers/plans/bench-results-2026-12-02-gemma4.md` → `docs/bench/`
- Move: `docs/superpowers/plans/bench-results-2026-12-03-lmstudio-vs-lemonade.md` → `docs/bench/`
- Move: `docs/superpowers/plans/rag-eval-2026-12-03/` → `docs/bench/`
- Modify: eventuali file che linkano i percorsi spostati (grep `bench-results` / `rag-eval`)

**Interfaces:**
- Consumes: conferma dell'utente per ogni spostamento/commit.
- Produces: cartella `docs/bench/` con le note ordinate.

- [ ] **Step 1: Mappare i referenti**

Run: `rg -l "bench-results-2026-12|rag-eval-2026-12-03" docs README.md *.md`
Expected: elenco dei file da aggiornare dopo lo spostamento.

- [ ] **Step 2: Chiedere conferma spostamento**

Mostra all'utente l'elenco dei file da spostare e il relativo contenuto
breve (una riga ciascuno). Fermati: nessuno spostamento senza sì.
NB: questi file sono oggi untracked; spostarli non li committa.

- [ ] **Step 3: Spostare e aggiornare i referenti**

Crea `docs/bench/`, sposta i file (git mv per quelli tracciati, Move-Item
per untracked), aggiorna i link individuati al Step 1.

- [ ] **Step 4: Commit caso per caso (dopo conferma per ciascuno)**

Un commit per file/cartella, solo se l'utente lo conferma; altrimenti
lasciare non committato e annotare nel report.
```bash
git add docs/bench <file-aggiornati>
git commit -m "docs(bench): riordina note bench in docs/bench"
```

---

### Task 7: Task reale #2 con la squadra → OSSERVAZIONE 2

**Files:** come Task 3 (definiti al momento, approvati dall'utente).

**Interfaces:**
- Consumes: procedure Task 1 (eventualmente corrette dopo l'Osservazione 1), script Task 2.
- Produces: riga `Osservazione pipeline 2:` nel ledger del task.

- [ ] **Step 1: Proporre il secondo task reale e ottenere approvazione**

Come Task 3 Step 1; preferire un tipo di task diverso dal primo
(ad esempio docs/refactor vs fix) per osservare due profili diversi.

- [ ] **Step 2-4: Esecuzione, chiusura con script, Osservazione 2**

Come Task 3 Steps 2-4, con `Osservazione pipeline 2:`. Se l'Osservazione 1
aveva corretto le procedure, annota se le correzioni hanno reggito.

---

### Task 8: Verifica finale (AC)

**Files:**
- Modify: ledger di questo piano (`.superpowers/sdd/2026-12-14-team-pipeline-and-docs/progress.md`)

**Interfaces:**
- Consumes: T1-T7 completati.
- Produces: AC tutti verdi, ledger completo.

- [ ] **Step 1: AC checklist**

- [ ] Script T2 verde su T3 e T7 (exit 0) → run dei due comandi
- [ ] Suite finale verde, ≥ 286 + test nuovi T2 → `.venv\Scripts\python.exe -m pytest -q`
- [ ] README: link interni validi, conteggio test reale
- [ ] `docs/guide/uso.md` presente, fatti verificati
- [ ] `docs/bench/` strutturato; ogni commit avvenuto solo con conferma
- [ ] Ledger: righe `Task N: complete` per T1-T7 + `Osservazione pipeline 1` + `Osservazione pipeline 2`
- [ ] `git log` mostra zero commit/merge/push senza conferma (verifica incrociata col racconto del task)

- [ ] **Step 2: Riga di chiusura nel ledger**

```markdown
Task 8: complete (AC tutti verdi, <data>, suite <N> passed)
```

- [ ] **Step 3: Riepilogo all'utente**

Report finale: cosa è cambiato nel processo, esito delle due osservazioni,
stato docs. Nessun merge/push senza conferma.
