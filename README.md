<p align="center"><img src="risorse/icona.png" width="140" alt="Icona di Sbobina"></p>

<h1 align="center">Sbobina</h1>
<p align="center"><b>Dalle registrazioni delle lezioni agli appunti, tutto sul tuo PC.</b><br>
<sub>creato da <code>@ov.dimitri</code></sub></p>

<p align="center">
  <a href="https://github.com/Dima010101/sbobina/archive/refs/heads/main.zip"><b>⬇ Scarica Sbobina</b></a>
  &nbsp;·&nbsp; Windows 10/11 &nbsp;·&nbsp; gratis e offline
</p>

Trascini l'audio di una lezione nella finestra: Sbobina lo trascrive in italiano e, se vuoi,
ne ricava appunti ordinati (sommario, appunti per argomento, concetti chiave, possibili domande d'esame)
in **PDF** o **Markdown**. Funziona **offline**, anche su un PC con 16 GB di RAM e senza scheda video.

## Installazione (5 minuti, poi i download)

**Ti serve:** Windows 10 o 11, Internet solo durante l'installazione, almeno **5 GB liberi**
(10-25 GB se vuoi anche gli appunti offline).

1. Clicca **[⬇ Scarica Sbobina](https://github.com/Dima010101/sbobina/archive/refs/heads/main.zip)**:
   scarichi un file ZIP piccolo (meno di 1 MB).
2. Apri la cartella *Download*, fai **clic con il tasto destro** sullo ZIP → **Estrai tutto...**
   e scegli una cartella che non sposterai, per esempio `Documenti`.
   > Non aprire i file direttamente dallo ZIP senza estrarli: l'installazione non funzionerebbe.
3. Nella cartella estratta fai **doppio clic su `Installa.bat`**.
   > Windows potrebbe avvisarti che il file viene da Internet o che *"Windows ha protetto il PC"*:
   > è normale per i programmi gratuiti non firmati. Clicca **Esegui**, oppure
   > **Ulteriori informazioni → Esegui comunque**.
4. Si apre la finestra **"Preparazione di Sbobina"**: prepara da sola i componenti necessari
   (compreso un Python privato dentro la cartella: non devi installare nulla e il resto del PC non viene toccato).
5. Poi la **procedura guidata** analizza il PC e ti fa scegliere, con il consigliato già selezionato:
   - il **modello per la trascrizione** (da 0,5 a 3 GB);
   - se vuoi, il modello per gli **appunti offline** (Ollama + un modello da 3 a 20 GB).

   Ciò che è già installato viene riconosciuto e non si riscarica.
6. Alla fine sul desktop compare **Sbobina**. Fatto!

Gli appunti offline si possono aggiungere o cambiare anche dopo, dall'app (*Scegli / installa modello...*).

## Uso

1. Apri **Sbobina** dal desktop e trascina uno o più audio nella prima zona della finestra
   (o trascinali direttamente sull'icona del desktop).
   Va bene **qualsiasi formato**: mp3, m4a, wav, registrazioni del telefono, video mp4...
   Se il formato è insolito o il file è un po' danneggiato, Sbobina lo converte da sola.
2. Finita la trascrizione compare il pulsante **Crea appunti →**: porta alla scheda *Appunti*,
   dove controlli modello e formato e premi *Crea gli appunti*.
   (Puoi anche trascinare un `.trascrizione.md` già fatto nella scheda *Appunti*.)
3. I risultati vengono salvati **accanto all'audio**. Il pulsante *Apri il risultato* li apre.

Consigli:
- Scrivi la **materia e i termini difficili** (es. "Farmacologia: beta-bloccanti, ACE-inibitori, warfarin"):
  Whisper riconosce meglio quei termini.
- Il pulsante **ℹ Modelli: punti forti e limiti** spiega per quali materie rende bene ogni modello
  scaricato e dove sbaglia più facilmente (le stesse informazioni compaiono quando scegli i modelli).
- Se interrompi gli appunti, rilanciando lo stesso file le parti già fatte vengono riusate.
- **Appunti con Gemini** (online, gratis, utile su PC senza scheda video): apri gemini.google.com,
  trascina nella chat il file `.trascrizione.md`, incolla la richiesta che trovi in
  *💡 Consigli → Copia la richiesta per Gemini* e invia. Il testo della lezione viene caricato su internet.

## Aggiornare

**Automatico:** quando esce una nuova versione, all'apertura Sbobina chiede
*"È disponibile una nuova versione. Aggiornare?"*. Con un clic si aggiorna in meno di un minuto:
impostazioni, modelli e componenti già scaricati restano.

**A mano** (se preferisci): scarica di nuovo lo ZIP, estrailo **sopra la cartella di Sbobina**
(sostituendo i file) e rilancia `Installa.bat`: riconosce ciò che c'è già e non riscarica nulla.

## Disinstallare

Cancella la cartella di Sbobina e il collegamento sul desktop. Se avevi installato gli appunti offline e
non usi Ollama per altro, disinstalla anche **Ollama** da *Impostazioni → App*.

## Cosa fa, nel dettaglio

- **Trascrizione offline** con [Whisper](https://github.com/SYSTRAN/faster-whisper): audio lunghi (2-3 ore),
  salta i silenzi, mostra avanzamento e tempo residuo. Risultato: `nome.trascrizione.md`.
- **Appunti offline (facoltativi)** con un modello locale via [Ollama](https://ollama.com) (es. Gemma 4).
  La lezione viene divisa in parti da ~15 minuti, poi riassunta: sommario, appunti per argomento,
  concetti chiave e possibili domande d'esame.
- **Cicli di revisione (0-3, facoltativi)**: il modello rilegge appunti e trascrizione, aggiunge ciò che manca,
  corregge errori e toglie ripetizioni. Più completi e affidabili, ma ogni ciclo aumenta i tempi
  (la finestra mostra vantaggi, svantaggi e la stima del tempo su quel PC).
- **Controllo "è una lezione?"**: prima di fare gli appunti, Sbobina controlla che la registrazione sia
  davvero una lezione (quanto si parla + un'occhiata del modello a due estratti). Se sembra una
  conversazione o quasi solo silenzio, chiede se continuare: niente appunti inventati.
- **Conversione automatica**: qualsiasi audio o video viene convertito se serve; i file danneggiati
  vengono recuperati saltando le parti rovinate; i file che non contengono audio vengono segnalati.
- **Consigliere dei modelli**: l'installer analizza RAM, scheda video, processore e spazio libero e consiglia
  il modello di trascrizione e quello per gli appunti, mostrando quanto del modello sta sulla scheda video.
  Dopo il download **misura la velocità reale** e, se è troppo lento, propone un modello più leggero.
- **Elenco dei modelli sempre aggiornato**: i modelli consigliati sono in [`modelli.json`](modelli.json),
  che l'installer scarica da qui ogni volta. Quando esce un modello migliore basta aggiornare quel file.
- **GPU/VRAM quando c'è**: Automatico / Sì / No. Whisper usa le GPU NVIDIA, Ollama anche altre GPU compatibili.
- **Formato appunti a scelta**: PDF (predefinito) oppure Markdown (`.md`, testo modificabile).

## Tempi indicativi (1 ora di lezione)

| | Solo processore (16 GB) | Con scheda NVIDIA |
|---|---|---|
| Trascrizione qualità *Media* (large-v3-turbo) | 20-40 min | 3-8 min |
| Trascrizione qualità *Minima* (small) | 10-20 min | 2-4 min |
| Trascrizione *Massima* (large-v3) | 1,5-2 ore | 6-12 min |
| Appunti offline, senza revisione | 15-40 min | 3-15 min |
| Ogni ciclo di revisione | circa + 100% | circa + 100% |

Esempio reale (GTX 1650, 4 GB): lezione di 55 minuti trascritta in 4 minuti e mezzo.
I tempi dipendono dal PC: l'installer li misura e la finestra li mostra.

## Problemi comuni

| Problema | Soluzione |
|---|---|
| "Prima estrai lo ZIP" | Tasto destro sullo ZIP → *Estrai tutto*, poi apri `Installa.bat` dalla cartella estratta. |
| Windows blocca `Installa.bat` | *Ulteriori informazioni → Esegui comunque* (o *Esegui*). |
| L'installazione si interrompe | Controlla la connessione e rilancia `Installa.bat`: riparte da dove era arrivata. Dettagli in `installazione.log`. |
| Hai spostato la cartella e Sbobina non parte | Rilancia `Installa.bat` dalla nuova posizione. |
| Gli appunti sono lenti | Riduci i cicli di revisione o scegli un modello più leggero (*Scegli / installa modello...*). |
| La trascrizione sbaglia i termini tecnici | Scrivi la materia e i termini difficili nel campo *Materia e termini difficili* o usa la qualità *Massima*. |

## Privacy

Tutto avviene sul tuo PC: audio, trascrizioni e appunti non vengono inviati a nessun servizio.
Sbobina si collega a Internet solo per scaricare i modelli, per controllare se ci sono aggiornamenti
e per l'elenco aggiornato dei modelli (da questa pagina GitHub): non invia nessun dato.
Le impostazioni sono in `config.json` nella cartella dell'app.

## File del progetto

| File | Cosa fa |
|---|---|
| `app.py` | La finestra (drag & drop, impostazioni, avanzamento) |
| `avvio.py` | Intestazione e animazione d'apertura |
| `interfaccia.py` | Elementi grafici animati (schede, zone di trascinamento, barra di avanzamento) |
| `motore.py` | Conversione audio, trascrizione, controllo lezione, appunti, revisioni, PDF (usabile anche da riga di comando) |
| `scegli_modello.py` | Analisi del PC, consiglio e misura dei modelli |
| `modelli.json` | Elenco dei modelli consigliati per gli appunti (aggiornabile) |
| `aggiorna.py` / `versione.json` | Aggiornamento automatico da GitHub |
| `Installa.bat` / `setup.ps1` | Installazione: preparazione dei componenti |
| `installa_gui.py` | Installazione: procedura guidata per la scelta dei modelli |
| `requisiti.txt` | Componenti Python necessari |
| `Apri app.bat` | Apre l'app senza il collegamento sul desktop |

## Limiti

- Gli appunti generati da un modello locale possono contenere errori: verifica sempre sulla
  registrazione i punti importanti.
- La trascrizione perde i riferimenti alla lavagna ("questo", "qui") e a volte sbaglia i termini più tecnici.
- La trascrizione è impostata per l'italiano.
- Testato su Windows 11.
