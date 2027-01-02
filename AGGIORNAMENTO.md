# Aggiornamento mensile della libreria

Procedura che Claude segue una volta al mese, il primo lunedì alle 0:30 (attività programmata). L'attività parte ogni lunedì, ma lavora solo se il giorno è tra 1 e 7.
Scopo: trovare esercizi nuovi nel profilo Instagram `capitanforma`, crearne l'animazione e pubblicarli.
L'app li scarica da sola.

## Regole

- Rispondi e scrivi in italiano.
- Regola dei 10 minuti: ogni allenamento deve durare esattamente 600 secondi (controllo automatico in `libreria.py` e nei test dell'app).
- Solo esercizi a corpo libero, fattibili a casa (al massimo una sedia, un muro, un asciugamano, un letto).
  Se serve un attrezzo (sbarra, pesi, elastici), scrivilo in `stato.json` → `esclusi` con il motivo.
- Guarda davvero il video: fotogrammi **e** voce. Non basarti solo sulla didascalia.
- Non cancellare esercizi esistenti senza chiederlo a Roberto.
- Non toccare dati personali. Questo progetto è pubblico.

## Altri profili

In `stato.json` → `altri_profili` ci sono i profili già letti. Se uno ha `lettura_completa: false`,
e ci sono crediti, continua a leggerlo da `cursore_per_riprendere` (opzione `next_max_id`).

## Aggiornare l'app

Esercizi, animazioni e piano arrivano all'app da soli: non serve un APK nuovo.
Solo per funzioni nuove dell'app: alza `versionCode` in `app-android/app/build.gradle.kts`,
metti l'APK in `app/allenamento-10.apk` e aggiorna `app/versione.json`. L'app mostra il pulsante «Aggiorna».

## Passi

1. **Leggi i post nuovi.**
   Firecrawl, strumento `alexandria_library_read`, provider `scrapecreators`, capacità `instagram/user-posts`,
   opzioni `{"handle": "capitanforma", "trim": true}`. Se serve, pagina successiva con `next_max_id`.
   Tieni solo i codici che non sono in `stato.json` → `post_visti`.
   Se Firecrawl non funziona: prova WebSearch/WebFetch o Parallel Search; se non basta, fermati e scrivi il motivo nel riepilogo.
2. **Scegli i post con esercizi.** Salta quelli di cibo (aggiungili a `post_di_cibo`).
3. **Scarica e guarda ogni video** (in una cartella temporanea, non nel progetto):
   - `curl -s -o VIDEO.mp4 "URL"` (campo `video_url` o `video_versions[0].url`);
   - mosaico: `ffmpeg -i VIDEO.mp4 -vf "fps=1/2,scale=200:-1,tile=8x4:padding=4:color=white" -frames:v 1 MOSAICO.png`, poi guardalo;
   - voce: `ffmpeg -i VIDEO.mp4 -ac 1 -ar 16000 -f s16le CARTELLA/CODICE.raw` e `python3 strumenti/trascrivi.py CARTELLA CARTELLA`
     (serve `pip install faster-whisper`).
4. **Per ogni esercizio nuovo** (se non c'è già in `library.json`):
   - aggiungi la posa in `strumenti/video.py`, sezione «esercizi nuovi», con `ex(...)`: nome, voce, spiegazione semplice, animazione.
     Esercizi con un lato solo: crea la versione destra e sinistra (`M(...)` e `view` negativa).
   - aggiungi i dati in `strumenti/libreria.py` → `META` (zone, tipo, link al reel, data di oggi) e, se a due lati, in `COPPIE`.
   - se ha senso, aggiungilo a uno o più gruppi di `FOCUS` e alle varianti del piano annuale in `strumenti/piano.py` (dizionari `M` e `R`).
     Non cambiare le settimane già passate senza motivo; aggiungi varianti nuove in fondo alle liste.
   - **categoria e livello** in `strumenti/piano.py`: se è postura o «sblocco» (lento, si tiene la posizione) mettilo in `POSTURA`
     e in `LENTI` di `video.py`; poi il livello in `LIVELLO` (1 facile, 2 medio, 3 avanzato). Gli avanzati solo nelle ultime fasi.
     Controlla con `python3 strumenti/piano.py`: deve stampare «ok 52 settimane».
   - controlla il disegno: `python3 strumenti/video.py sheet PROVA.png id1,id2 300 250 110` e guarda l'immagine. Correggi finché è chiaro.
5. **Cerca 1-2 esercizi simili online** (fonti sanitarie affidabili) e aggiungili allo stesso modo, con la fonte in `WEB`.
   Per cercare e leggere siti e documenti usa prima Parallel Search (gratis). Firecrawl serve solo per Instagram (punto dei post e dei video).
6. **Crea clip e libreria:** `python3 strumenti/libreria.py . solo_nuove` (serve `ffmpeg`, `pillow`, `numpy`).
   Crea le clip per tutti i 12 personaggi: uomo 90-60 kg (`clip/` e `corpi/<kg>/`) e donna 70-50 kg (`donna/<kg>/`).
   Controlla che `versione` in `library.json` sia aumentata.
7. **Aggiorna `stato.json`**: codici visti, data `ultimo_controllo`.
8. **Salva su GitHub**: un solo commit su `main` con messaggio in italiano, es. «Aggiunti 3 esercizi: …», poi push.
9. **Riepilogo finale** (breve, in italiano): esercizi aggiunti, esclusi e perché, link ai reel.
   Se non c'era niente di nuovo, dillo in una riga.
