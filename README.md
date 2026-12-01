# Cubetto — dashboard live di riconoscimento rotazione

Legge il flusso di tocco da un broker MQTT (indirizzo e credenziali presi da
variabili d'ambiente, vedi `.env.example` — nessun dato sensibile è
presente nel codice), topic configurabile (default `cubetto/touch`),
payload = intero 0-63 = bitmask a 6 bit, bit *i* = faccia *i*), lo passa
all'algoritmo (`cube_algorithm.py`) e mostra in tempo reale, in una pagina
web, lo stato del cubo e ogni rotazione riconosciuta.

**Nota:** il codice non è stato testato dal vivo contro il broker perché
l'ambiente in cui è stato scritto non ha accesso di rete a quell'indirizzo
né a PyPI. Va eseguito e verificato in locale.

## Avvio

```bash
python -m venv .venv
source .venv/bin/activate        # su Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # poi compila .env con i tuoi valori reali
export $(grep -v '^#' .env | xargs)
python app.py
```

Poi apri http://127.0.0.1:5000 nel browser: vedrai le 6 facce illuminarsi
quando toccate, il bitmask grezzo, lo stato (asse pinzato + faccia indice)
e l'ultima mossa riconosciuta (spin/ribaltamento), con un log scorrevole di
tutti gli eventi.

## Se la connessione al broker non parte

- Controlla il log in console (`python app.py` stampa lo stato della
  connessione MQTT).
- Il path websocket di default è `/mqtt` (standard paho-mqtt). Se il
  broker usa un path diverso, imposta `CUBETTO_BROKER_WS_PATH` in `.env`.
- Se il payload non è un intero semplice ("9"), controlla il log: i
  payload non interpretabili vengono segnalati (evento `raw_error`) invece
  di far crashare l'app — usa quell'informazione per adattare
  `_parse_bitmask` in `mqtt_client.py`.

## Se le facce non corrispondono a quelle toccate fisicamente

Il bit meno significativo (bit 0) è assunto corrispondere alla faccia 0,
bit 1 → faccia 1, ecc. (`bitmask_to_faces` in `cube_algorithm.py`). Se il
firmware del cubo usa un ordine diverso, aggiorna quella funzione.

## Scelta della webcam (`webcam_recorder.py`)

Se ci sono più telecamere collegate (es. la FaceTime integrata del Mac più
una esterna), l'indice OpenCV assegnato da AVFoundation a ciascuna non è
garantito restare lo stesso tra un riavvio e l'altro. Per questo la
telecamera viene scelta così, in ordine di priorità:

1. `CUBETTO_CAMERA_INDEX`, se impostata — un indice esplicito ha sempre
   la precedenza.
2. `CUBETTO_CAMERA_NAME` (default `"FaceTime"`) — risolto a un indice
   all'avvio interrogando `ffmpeg -f avfoundation -list_devices` e
   cercando il nome per sottostringa (case-insensitive).
3. indice `0`, se nessuna delle due sopra si risolve (es. `ffmpeg` non è
   installato, o nessun nome corrisponde).

Richiede `ffmpeg` installato (`brew install ffmpeg`) perché il passo 2
funzioni; altrimenti il log mostra un warning e si usa l'indice 0.

## Analisi degli errori (`analyze_errors.py`)

Script a riga di comando che legge tutte le sessioni registrate in
`logs/user_*/session_*.jsonl` e produce la tabella riassuntiva degli errori
per il report (es. "12 partecipanti x 16 simboli = 192 simboli"), dividendo
ogni incidente in una delle categorie:

- **Wrong move, attribuito al partecipante** — mossa sbagliata rilevata con
  certezza dal tracker (`live_result.kind == "wrong_move"`), diversa da
  quella prevista dal protocollo.
- **Wrong move, attribuito all'algoritmo (misrecognition)** — sottoinsieme
  dei wrong move sopra, risultato essere un errore di riconoscimento e non
  del partecipante dopo revisione video. Lo script non può distinguerlo da
  solo (per questo esistono le clip in `logs/<user_id>/clips/`): va
  indicato a mano con `--algorithm-errors N` dopo aver rivisto i video.
- **Lost or ambiguous reading** — lettura persa o ambigua
  (`live_result.kind == "lost_reading"`), ricalibrazione automatica.
- **Cube released** — cubo lasciato o rilasciato durante un simbolo
  (`live_result.kind == "released"`).
- **Total** — numero totale di simboli osservati (partecipanti × 16), non
  la somma degli errori.

Più ripetizioni dello stesso simbolo (retry dopo un errore) contano come un
unico incidente per `(partecipante, step, tipo)`.

Uso:

```bash
python3 analyze_errors.py                      # tabella riassuntiva
python3 analyze_errors.py --list                # + elenco dei wrong_move con la clip video collegata, per revisione
python3 analyze_errors.py --algorithm-errors N   # dopo la revisione video: N wrong_move sono misrecognition dell'algoritmo
```

## Struttura

- `cube_algorithm.py` — il modello geometrico e il classificatore delle
  rotazioni (`CubeTracker`), verificato con test automatici (round-trip su
  500 mosse casuali, 0 errori).
- `mqtt_client.py` — connessione al broker, parsing del payload, aggiorna
  il tracker.
- `broadcaster.py` — inoltra gli eventi dal thread MQTT alle connessioni
  browser (SSE).
- `session_recorder.py` — registra sessione/protocollo, log eventi su file,
  avanzamento dei simboli, calibrazione.
- `webcam_recorder.py` — buffer circolare della webcam, salva una clip ad
  ogni errore di rotazione (opzionale, `CUBETTO_ENABLE_WEBCAM=1`).
- `analyze_errors.py` — riepilogo degli errori su tutte le sessioni
  registrate (vedi sopra).
- `app.py` — server Flask, route `/` (dashboard) e `/stream` (SSE).
- `templates/index.html` — dashboard live.
