# Primo task guidato

Questo esercizio ti fa fare una modifica reale e completa, senza toccare la logica
di business: **aggiungere un'etichetta all'interfaccia passando dal dizionario
delle stringhe**. È il percorso più sicuro per imparare il flusso di lavoro del
progetto.

## Obiettivo

Mostrare la scritta `Tempo trascorso` sopra al cronometro della finestra
principale, usando `i18n` invece di una stringa hardcoded.

## Passaggi

### 1. Aggiungi la chiave al dizionario

In `kemai_client/i18n.py`, subito dopo la riga:

```python
"label_started_at": "Avviato il",
```

aggiungi:

```python
"label_elapsed": "Tempo trascorso",
```

### 2. Usa la chiave nella UI

In `kemai_client/ui/main_window.py`, subito prima di `self._lbl_elapsed = ttk.Label(`,
aggiungi:

```python
ttk.Label(self._container, text=t("label_elapsed")).grid(
    row=6, column=0, sticky="w"
)
```

Poi sposta giù di una riga i due widget che seguono, per non sovrapporli:

- `self._lbl_elapsed.grid(...)`: da `row=6` a `row=7`
- `self._lbl_truncated.grid(...)`: da `row=7` a `row=8`

### 3. Aggiorna il contratto dei test

In `tests/test_i18n.py` aggiungi `"label_elapsed"` a **entrambe** le tuple
`required`: quella di `test_all_required_keys_exist` e quella di
`test_no_extra_keys`.

> Il test `test_no_extra_keys` vieta chiavi non dichiarate: se aggiungi la chiave
> solo al dizionario, il test fallisce. Questo è voluto: evita che una chiave
> scritta male resti inosservata.

Sempre in `tests/test_i18n.py`, aggiungi un'assert in
`TestValuesAreStrings.test_new_keys_have_expected_values`:

```python
assert i18n.t("label_elapsed") == "Tempo trascorso"
```

### 4. Verifica

```bash
.venv\Scripts\python.exe -m pytest -q
```

Risultato atteso: **268 passed** (hai aggiunto un'assert a un test esistente,
non una nuova funzione di test). Poi:

```bash
git status --short
git add kemai_client/i18n.py kemai_client/ui/main_window.py tests/test_i18n.py
git commit -m "feat(ui): aggiungi etichetta Tempo trascorso via i18n"
```

## Checklist prima di committare

- [ ] Nessuna stringa hardcoded nella UI: ho usato `t("label_elapsed")`.
- [ ] La chiave è in `i18n.STRINGS` e in entrambe le liste `required`.
- [ ] Non ho modificato `tools/`, `tests/conftest.py` o la logica del controller.
- [ ] `pytest` è verde.
- [ ] Il commit ha un messaggio `tipo(area): descrizione`.

## Se qualcosa non torna

| Sintomo | Dove guardare |
|---|---|
| `KeyError: 'label_elapsed'` | `kemai_client/i18n.py` (chiave mancante o typo in `t()`) |
| `test_no_extra_keys` fallisce | `tests/test_i18n.py`: la chiave non è in una delle due tuple |
| La UI non si aggiorna | `AppController.subscribe()` / `notify()` in `kemai_client/controller.py` |
| Errore di autenticazione o rete | `kemai_client/api/client.py` e `kemai_client/logging_setup.py` |
| La X non chiude l'app | `kemai_client/exit_handler.py` (`exit_sequence`) |
| `tk.Tk()` fallisce a ripetizione | `tests/conftest.py`: la root Tk è una sola per sessione |

## Prossimo passo

Ora che hai seguito un flusso completo, ripassa
[`architecture.md`](./architecture.md): ogni modulo che hai toccato compare nella
mappa con il suo ruolo.
