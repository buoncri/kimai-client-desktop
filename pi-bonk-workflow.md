# Workflow Pi + Lemonade (aggiornato 2026-11-30)

Hardware ridotto: Lemonade Server (llama.cpp, Vulkan) + Pi Agent + pi-subagents + pi-superpowers.
Criteri: qualita' batte velocita'; un solo modello alla volta in VRAM (swap 8-30 s).

## Mappa ruoli

| Fase | Ruolo | Modello | Note |
|---|---|---|---|
| F0 | main session (pi-superpowers) | Qwen3.8-35B | delega al primo turno |
| F1 | oracle | Qwen3.8-35B | piano con file:line, domande prima del piano |
| F2 | worker | Qwen3.8-35B | robustezza esecuzione (Tess alternativa veloce) |
| F3 | reviewer | Tess-4.1-35B | testato, veloce e descrittivo (alternativa: Qwen3.8-35B) |
| Scout | scout | granite-4.0-h-tiny | tool-calling OK, 2 s/call |
| Delegate/Researcher/Evidence-auditor | - | GLM-4.7-Flash | - |

## Modelli ritirati (evitare nuovi test)
| Modello | Motivo del ritiro |
|---|---|
| Ornith-1.5-9B | timeout 1800 s come reviewer (decode 5-8 t/s + think alto) |
| Flint-39.8B | tutti i quant rimossi (Q2/Q3/IQ4), entry recipe_options rimosse |
| SmolLM3-3B | no tool-calling affidabile (descrive invece di chiamare tool) |
| Qwen3.5-4B | tool-calling OK ma piu' lento di Granite; rimosso dal disco |
| FrogNano-4B | rimosso completamente; era reviewer di routine, ora Tess-4.1-35B |
| MiMo-9B | ritirato (lento, ~5 t/s); sostituito da Tess-4.1-35B |

## Config attuale
- defaultModel = Qwen3.8-35B (lemonade)
- agentOverrides: worker=Qwen3.8; oracle=Qwen3.8; delegate/researcher/evidence-auditor=GLM; reviewer=Tess; scout assente -> defaultModel
- scout usa Granite quando disponibile (entry builtin)
- Profili: `locale` e `esterno-oracle` (oracle = modello esterno importante)
- Caricamento: `/subagents-load-profile <id>`
- pi-provider-lemonade v1.5.0, auto-discovery; nessun `models.ini`

## Invocazione subagent
```json
subagent({ "agent": "oracle", "task": "..." })
```
- Nomi minuscoli; `max_runtime_ms` va top-level, non nel testo del prompt.
- Prompt di delega: magro e imperativo (prima riga = azione; divieti; task compatto; report minimo).

## Regole operative
- Baseline test: "268 passed" (aggiornare a ogni commit)
- Test: `.venv\Scripts\python.exe -m pytest`
- Server HTTP porta 13305 (`NO_PROXY=127.0.0.1`)
- Riavvio Lemonade via app utente; verificare processo + API
- Timeout worker: 30 min troppo basso per refactor multi-file su macchina lenta; usare 60+ min o nessun `max_runtime_ms`
- Backup prima di ogni modifica

## Lezioni chiave
- Verifica sempre sul grezzo; non fidarsi della parafrasi del main.
- Interruttori generativi: qwen -> `--reasoning on/off` + `enable_thinking`; gpt-oss -> `reasoning_effort`.
- Prompt magri con qwen think-ON.
- L'oracle tende a delegare se il prompt dice "esegui": chiedergli esplicitamente di leggere/verificare e NON lanciare subagent.
- Nei micro-refactor il costo del ciclo (~1h30m) sta nell'oracle in thinking alto, non nel worker; sui refactor meccanici l'oracle è opzionale.
- Ciclo senza oracle (2 rinomine): ~7 min totali (worker 6 min, reviewer 30 s). Risparmio ~12×.
- Il reviewer non va mai saltato: se il modello titolare manca, fallback esplicito (GLM), poi si chiude.
- Profili pi-subagents hand-authored validi (`SubagentProfileFile`).
- `models.ini` assente: config via auto-discovery + override in `models.json`.

## Workflow
- **Modello esterno importante** -> fa il piano -> lo mette in `docs/`
- **Pi (locale)** -> esegue gli agenti (worker, reviewer, scout) usando il piano da `docs/`
- Oracle = Qwen3.8-35B (profilo locale)
- Regola: prima di agire, chiedere conferma all'utente

## Stato attuale
- Baseline: 268 passed su branch `main`
- Completati: duplicati/costanti, dead geometry, fix overlap 15min, estrazione `round_up_to_15min`, naming (interne/UI/composizione/helper), onboarding `docs/onboarding/` (README, architettura, convenzioni, glossario, first-task) + link in README
- Ruoli: oracle/worker Qwen3.8, reviewer Tess-4.1 (richiede checklist chiusa e timeout 60+ min), scout Granite, delegate/researcher/auditor GLM-4.7-Flash
- Ritirati: MiMo (lento), FrogNano (sperimentale), Tiel-Coder (ridondante vs Qwen)
- "ia inkling" come config finale futura (non ancora disponibile per Lemonade)
- Nota: i worker Pi possono fermarsi a un task se il reviewer entra in modalità "interview" senza accesso a git/test; per doc brevi conviene completare manualmente e validare con pytest + grep.