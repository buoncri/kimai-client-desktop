# Piano di valutazione modelli per ruoli subagent

**Data:** 2026-11-30
**Obiettivo:** Assegnare il ruolo ottimale a ciascun modello disponibile, con test concreti e metriche.

## Modelli da valutare
- Qwen3.8-35B (baseline)
- Tess-4.1-35B
- GLM-4.7-Flash
- granite-4.0-h-tiny
- FrogNano (se riscaricato)
- IsValorum/Tiel-Coder-35B (in download)
- inkling2 (futuro, per oracle)

## Test per ruolo

### 1. Tool-calling (worker/scout)
**Test:** chiedi al modello di leggere un file e modificare una riga.
**Metrica:** chiama i tool invece di descriverli? (sì/no)
**Soglia:** sì per worker/scout.

### 2. Esecuzione piano (worker)
**Test:** esegui un task piccolo del piano (es. rimuovere una funzione non usata).
**Metrica:** commit corretto, test verdi, nessun errore.
**Soglia:** 100% task completati senza intervento.

### 3. Review (reviewer)
**Test:** review di un diff piccolo (es. intervento 2).
**Metrica:** tempo (s), falsi positivi, completezza (problemi reali trovati).
**Soglia:** < 120 s, 0 falsi positivi critici, trova almeno 1 problema reale.

### 4. Pianificazione (oracle)
**Test:** pianifica un micro-intervento (es. aggiungere un flag).
**Metrica:** piano con file:line, domande prima del piano, nessuna ambiguità.
**Soglia:** piano accettabile senza revisioni.

### 5. Delega (main session)
**Test:** prompt magro di delega; verifica che il modello lanci subagent invece di implementare.
**Metrica:** delega al primo turno (sì/no).
**Soglia:** sì.

## Procedura suggerita
1. Per ogni modello, esegui i test 1-5 su un task piccolo.
2. Registra risultati in una tabella (modello, ruolo, tempo, qualità, note).
3. Aggiorna `pi-bonk-workflow.md` con la mappa ottimale.
4. Promuovi a titolare solo dopo almeno 2 test positivi.

## Note
- Un solo modello alla volta in VRAM (swap 8-30 s).
- Prompt di delega deve essere magro e imperativo.
- Timeout worker: 60+ min per refactor multi-file.