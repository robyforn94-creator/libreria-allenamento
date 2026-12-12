# Libreria allenamento 10 minuti

Esercizi a corpo libero, ognuno con una breve animazione in loop.
La usa l'app Android «Allenamento 10′»: ogni giorno l'app controlla questo progetto e scarica gli esercizi nuovi.

**Importante:** perché l'app possa scaricare gli aggiornamenti, questo progetto deve essere **pubblico**.
Non contiene dati personali: solo esercizi, animazioni e strumenti.

## Cosa c'è

| File | A cosa serve |
|---|---|
| `library.json` | Elenco degli esercizi, piano di 4 settimane e allenamenti a tema |
| `clip/ID.mp4` | Animazione dell'esercizio (6-8 secondi, in loop) |
| `clip/ID.jpg` | Anteprima fissa |
| `stato.json` | Post di Instagram già controllati |
| `strumenti/video.py` | Disegna l'omino e crea i video |
| `strumenti/libreria.py` | Crea `library.json` e le clip |
| `strumenti/trascrivi.py` | Trascrive la voce dei video |
| `AGGIORNAMENTO.md` | Procedura dell'aggiornamento settimanale |

## Regola dei 10 minuti

Ogni allenamento dura **esattamente 600 secondi**:

- riscaldamento: 4 esercizi × 30″
- parte centrale: 3 esercizi × 2 giri × (lavoro + pausa = 60″)
- defaticamento: 4 esercizi × 30″

Lavoro e pausa cambiano con la settimana: 30/30, 40/20, 45/15, 50/10.

## Fonti

- Video del profilo Instagram [Capitan Forma](https://www.instagram.com/capitanforma/) (guardati e trascritti).
- Esercizi simili da fonti sanitarie: Harvard Health, Mayo Clinic, Cleveland Clinic, ACE Fitness, CUNY, Kaiser Permanente, Gundersen Health.
  Il link preciso è dentro `library.json`, campo `fonte`.

Non sostituisce il parere del medico.
