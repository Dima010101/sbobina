<p align="center"><img src="risorse/icona.png" width="140" alt="Icona di Sbobina"></p>

<h1 align="center">Sbobina</h1>
<p align="center"><b>Dalle registrazioni delle lezioni agli appunti, tutto sul tuo PC.</b><br>
<sub>creato da <code>@ov.dimitri</code></sub></p>

<p align="center">
  <a href="https://github.com/Dima010101/sbobina/archive/refs/heads/main.zip"><b>⬇ Scarica Sbobina</b></a>
  &nbsp;·&nbsp; Windows 10/11 &nbsp;·&nbsp; gratis e offline
  &nbsp;·&nbsp; 🇬🇧 <a href="README.en.md">English</a>
</p>

Trascini l'audio di una lezione nella finestra: Sbobina lo trascrive in italiano e, se vuoi,
ne ricava appunti ordinati (sommario, appunti per argomento, concetti chiave, possibili domande d'esame)
in **PDF** o **Markdown**.

- 🧠 **Usa modelli di intelligenza artificiale scaricati sul tuo PC**: Whisper per la trascrizione e un modello
  linguistico (Gemma 4, Ministral 3...) tramite Ollama per gli appunti. Dopo l'installazione funziona
  **senza Internet** e le registrazioni non escono mai dal PC.
- 🖥️ **Sceglie i modelli in base al tuo PC**: l'installer guarda RAM, scheda video (e la sua memoria),
  processore e spazio libero, ti propone **solo i modelli che il PC regge** e ti consiglia quale scaricare.
  Se il PC può permettersi un modello più accurato (ma più lento), te lo segnala.
- 🎓 **Ti aiuta a scegliere anche in base alla materia**: per ogni modello l'installer mostra i
  **punti forti** e i **limiti** per tipo di corso, da **medicina** e biologia a **ingegneria**, matematica e fisica,
  fino a diritto, economia e materie umanistiche. Così scegli il modello giusto per quello che studi
  (vedi [Quale modello per quale materia](#quale-modello-per-quale-materia)).
- ⏱️ **Misurato su lezioni vere**: con una scheda video da 4 GB (GTX 1650) un'ora di lezione si trascrive
  in circa **5 minuti**; con il solo processore in circa **12 minuti**. Gli appunti di un'ora con il solo processore
  richiedono circa **22 minuti**; formule da ricontrollare. Tutte le misure sono in [Misure reali](#misure-reali).
- 💻 Funziona anche su un PC con 16 GB di RAM e senza scheda video.

## Come funziona

Sbobina **non usa servizi online**: lavora con modelli di intelligenza artificiale che **scarica sul tuo PC**
durante l'installazione e poi usa senza Internet.

1. **Trascrizione** con [Whisper](https://github.com/SYSTRAN/faster-whisper) (di OpenAI, versione
   *faster-whisper*): trasforma l'audio in testo.
2. **Appunti** (facoltativi) con un modello linguistico locale tramite [Ollama](https://ollama.com)
   (per esempio Gemma 4 di Google o Ministral 3 di Mistral AI): legge la trascrizione e scrive gli appunti.

**Quale modello scaricare dipende dal tuo PC.** I modelli più accurati sono anche più grandi e chiedono più
memoria: su un PC poco potente sarebbero lentissimi o non partirebbero. Per questo l'installer:

- **analizza il PC**: memoria (RAM), scheda video e la sua memoria (VRAM), processore e spazio libero;
- **ti mostra solo i modelli che il PC regge** e per ognuno stima quanto ci mette a fare gli appunti
  di un'ora di lezione e quanta parte sta sulla scheda video (dove è molto più veloce);
- **preseleziona il consigliato**: il più accurato che fa gli appunti in tempi ragionevoli (circa 25 minuti
  per un'ora di lezione al massimo);
- se il PC può far girare **un modello ancora più sofisticato**, te lo segnala come
  **"PIÙ ACCURATO, più lento"**: appunti migliori, a costo di aspettare di più;
- per i modelli troppo pesanti indica **quale scheda NVIDIA** (serie 30, 40 o 50) li farebbe andare veloci;
- dopo il download **misura la velocità reale** e, se il modello è troppo lento, propone uno più leggero.

L'elenco dei modelli consigliati è in [`modelli.json`](modelli.json) e l'installer lo scarica da qui ogni volta:
quando esce un modello migliore basta aggiornare quel file.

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
4. Scegli la lingua dell'installazione: **Italiano** o **English**.
5. Si apre la finestra **"Preparazione di Sbobina"**: prepara da sola i componenti necessari
   (compreso un Python privato dentro la cartella: non devi installare nulla e il resto del PC non viene toccato).
6. Poi la **procedura guidata** analizza il PC e ti fa scegliere, con il consigliato già selezionato:
   - il **modello per la trascrizione** (da 0,5 a 3 GB);
   - se vuoi, il modello per gli **appunti offline** (Ollama + un modello da 3 a 20 GB).

   Ciò che è già installato viene riconosciuto e non si riscarica.
7. Alla fine sul desktop compare **Sbobina**. Fatto!

Gli appunti offline si possono aggiungere o cambiare anche dopo, dall'app (*Scegli / installa modello...*).

## Uso

1. Apri **Sbobina** dal desktop e trascina uno o più audio nella prima zona della finestra
   (o trascinali direttamente sull'icona del desktop).
   Va bene **qualsiasi formato**: mp3, m4a, wav, registrazioni del telefono, video mp4...
   Se il formato è insolito o il file è un po' danneggiato, Sbobina lo converte da sola.
2. Finita la trascrizione compare il pulsante **Crea appunti →**: porta alla scheda *Appunti*,
   dove controlli modello e formato e premi *Crea gli appunti*.
   (Puoi anche trascinare un `.trascrizione.md` già fatto nella scheda *Appunti*.)
3. I risultati vengono salvati **accanto all'audio**. *Apri il risultato* li apre,
   *📂 Apri cartella trascrizioni* apre la cartella.

Consigli:
- Scrivi la **materia e i termini difficili** (es. "Farmacologia: beta-bloccanti, ACE-inibitori, warfarin"):
  Whisper riconosce meglio quei termini.
- Registra **vicino a chi parla**: con il telefono lontano o con molto brusio la trascrizione peggiora molto
  (vedi le misure sotto).
- Il pulsante **ℹ Modelli: punti forti e limiti** spiega per quali materie rende bene ogni modello
  scaricato e dove sbaglia più facilmente.
- Se interrompi gli appunti, rilanciando lo stesso file le parti già fatte vengono riusate.
- **Appunti con Gemini** (online, gratis, utile su PC senza scheda video): apri gemini.google.com,
  trascina nella chat il file `.trascrizione.md`, incolla la richiesta che trovi in
  *💡 Consigli → Copia la richiesta per Gemini* e invia. Il testo della lezione viene caricato su internet.

## Modelli consigliati

### Per gli appunti (in base al PC)

Esempi calcolati dal consigliere dell'installer. Sul tuo PC i numeri possono cambiare:
l'installer li ricalcola e poi misura la velocità reale.

| PC (RAM + scheda video) | Consigliato | Più accurato, più lento |
|---|---|---|
| 8 GB, senza scheda video | ministral-3:3b | - |
| 16 GB, senza scheda video | gemma4:e4b (~19 min) | ministral-3:8b (~34 min) |
| 16 GB + GTX 1650 4 GB | gemma4:12b (~23 min) | ministral-3:14b (~28 min) |
| 16 GB + 6 GB (RTX 3050, 2060) | ministral-3:14b (~21 min) | - |
| 16 GB + 8 GB (RTX 3060 Ti / 3070, 4060, 5060) | ministral-3:14b (~13 min) | - |
| 32 GB + 12 GB (RTX 3060 12 GB, 4070, 5070) | gemma4:26b (~6 min) | - |
| 32 GB + 16 GB (RTX 4060 Ti 16 GB, 4080, 5060 Ti, 5070 Ti, 5080) | gemma4:26b (~4 min) | gemma4:31b (~32 min) |
| 32 GB + 24-32 GB (RTX 3090, 4090, 5090) | gemma4:31b (~9 min) | - |

*Minuti = appunti di 1 ora di lezione, senza cicli di revisione.* Per scegliere conta soprattutto
**quanta memoria ha la scheda video**, più che la serie: una RTX 3090 (24 GB) regge modelli più grandi
di una RTX 5070 (12 GB), anche se è più vecchia. Le schede delle serie più recenti sono un po' più veloci
a parità di memoria.

Modelli nell'elenco: **Gemma 4** (31b, 26b, 12b, e4b, e2b), **Ministral 3** (14b, 8b, 3b; di Mistral AI,
scrive un buon italiano, richiede Ollama 0.13.1 o più recente), **Qwen 3.8** (27b) e Gemma 3 (4b).

### Quale modello per quale materia

Non tutti i modelli rendono allo stesso modo in ogni corso: alcuni sono più bravi con formule e passaggi
di calcolo, altri scrivono appunti più scorrevoli nelle materie discorsive. L'installer (e il pulsante
**ℹ Modelli: punti forti e limiti** nell'app) mostra queste informazioni accanto a ogni modello.

| Corso | Modelli che rendono meglio (se il PC li regge) | Su PC meno potenti |
|---|---|---|
| **Medicina**, biologia, professioni sanitarie | gemma4:31b, gemma4:26b, ministral-3:14b, gemma4:12b | ministral-3:8b (i termini rari vanno controllati) |
| **Ingegneria**, matematica, fisica, chimica, statistica | gemma4:31b, qwen3.8:27b | gemma4:12b (a volte sbaglia formule lunghe e calcoli) |
| Diritto, economia, psicologia | gemma4:26b, ministral-3:14b, gemma4:12b | ministral-3:8b, gemma4:e4b |
| Lettere, storia, filosofia e materie umanistiche | gemma4:26b, ministral-3:14b | ministral-3:8b, gemma4:e4b |

I modelli più piccoli (gemma4:e2b, ministral-3:3b, gemma3:4b) fanno solo riassunti generali di materie
discorsive: vanno bene se il PC non permette altro, ma gli appunti vanno sempre riletti.

Anche la **trascrizione** si adatta alla materia: nel campo *Materia e termini difficili* scrivi il corso e
le parole tecniche (es. "Farmacologia: beta-bloccanti, ACE-inibitori, warfarin" oppure
"Elettrotecnica: impedenza, fasori, trasformatore") e Whisper le riconosce meglio.

### Per la trascrizione

| Qualità | Modello | Precisione | Quando |
|---|---|---|---|
| Massima | large-v3 | la migliore | Scheda video NVIDIA, o tanto tempo a disposizione |
| **Media** (consigliata) | large-v3-turbo | quasi uguale | Quasi sempre: buon compromesso |
| Minima | small | più errori | PC lenti o prove veloci |

## Misure reali

Prove fatte su un portatile con **Ryzen 5 5600H, 16 GB di RAM e NVIDIA GTX 1650 (4 GB)**,
con registrazioni vere di lezioni universitarie fatte con il telefono.

### Registrazioni dal telefono (qualità Media, con la scheda video)

20 registrazioni vere: **13 lezioni** (circa 20 ore in tutto) e 7 registrazioni che non sono lezioni,
per vedere se l'app se ne accorge. I nomi sono generici e qui non c'è nessuna frase delle registrazioni.

| Registrazione | Argomento | Durata | Tempo di trascrizione | Minuti per ora di audio | Parole | "È una lezione?" |
|---|---|---|---|---|---|---|
| Lezione 1 | Fisica: campo elettrico, teorema di Gauss | 1 h 30 | 7,0 min | 4,7 | 6.422 | sì |
| Lezione 2 | Teoria dell'informazione: entropia e codifica | 2 h 20 | 9,0 min | 3,9 | 9.104 | sì |
| Lezione 3 | Elettrotecnica: sovrapposizione degli effetti | 1 h 25 | 6,2 min | 4,4 | 5.526 | sì |
| Lezione 4 | Fisica: densità di carica | 2 h 00 | 8,3 min | 4,1 | 8.385 | sì |
| Lezione 5 | Elettrotecnica: reti di resistenze | 1 h 16 | 5,7 min | 4,5 | 5.441 | sì |
| Lezione 6 | Teoria dell'informazione: codifica e compressione | 1 h 57 | 10,4 min | 5,3 | 10.776 | sì |
| Lezione 7 | Programmazione | 1 h 34 | 9,2 min | 5,8 | 9.945 | sì |
| Lezione 8 | Matematica: modelli di popolazione e stabilità | 2 h 15 | 16,5 min* | 7,3* | 13.435 | sì |
| Lezione 9 | Segnali: autocorrelazione | 55 min | 4,5 min | 4,9 | 5.273 | sì |
| Lezione 10 | Segnali: campionamento | 1 h 06 | 6,4 min | 5,8 | 7.180 | sì |
| Lezione 11 | Elettronica: raddrizzatori e demodulazione AM | 1 h 55 | 14,7 min* | 7,7* | 9.869 | sì |
| Lezione 12 | Informatica: applicazioni web | 1 h 17 | 7,4 min | 5,8 | 9.421 | sì |
| Lezione 13 | Laboratorio di segnali: modulazione | 54 min | - | - | 5.896 | prova fatta prima del controllo |
| Conversazione privata | - | 56 min | 5,6 min | 6,0 | 5.013 | **no** (corretto) |
| Conversazione privata breve | - | 1 min 10 | 15 s | - | 141 | **no** (corretto) |
| Conversazione in italiano e spagnolo | - | 1 h 35 | - | - | 1.057 | prova fatta prima del controllo |
| 5 note vocali | - | da 3 a 51 s | da 5 a 12 s | - | da 12 a 127 | troppo corte per capirlo (corretto) |

\* Durante queste due prove il PC era usato per giocare: tempi più lunghi, e anche il controllo
"è una lezione?" ha richiesto 3-7 minuti invece di 40 secondi.

- In media **circa 5 minuti per ogni ora di audio** (da 3,9 a 5,8). Il controllo "è una lezione?" richiede 30-45 secondi.
- Le lezioni danno da circa 3.900 a 7.300 parole per ora. La conversazione in italiano e spagnolo ne ha date
  circa 700: Whisper è impostato sull'italiano, quindi l'audio in altre lingue viene trascritto male.
- Nessuna frase inventata trovata nelle trascrizioni.
- Un ciclo di revisione con un modello Ministral ha lasciato il testo uguale al 99% e ha **raddoppiato i tempi**:
  per la trascrizione conviene di più scrivere la materia e i termini difficili.

### Qualità e rumore (10 minuti della Lezione 1, Fisica)

*"Parole diverse" = quante parole cambiano rispetto alla trascrizione di riferimento (qualità Media).
Non è un vero tasso di errore, ma mostra quanto il risultato si allontana.*

| Prova | Tempo per 1 ora di audio | Parole diverse |
|---|---|---|
| Media (riferimento) | 4,2 min | - |
| Massima | 15,8 min | 13,8% |
| Minima | 2,7 min | 33,8% |
| Media + materia e termini difficili | 4,4 min | 5,9% |
| Brusio di aula, forte (SNR 10 dB) | 6,6 min | 53,6% |
| Brusio di aula, fortissimo (SNR 5 dB) | 7,1 min | 79% |
| Ventola / condizionatore (SNR 10 dB) | 3,7 min | 20,6% |
| Ventola più forte della voce (SNR 0 dB) | - | 100% (testo vuoto) |
| Telefono lontano / audio scarso | 6,1 min | 87,5% |
| **Solo processore**, Media | 12,4 min | 10,2% |
| **Solo processore**, Minima | 4,2 min | 36,8% |

### Appunti offline

Appunti creati da Sbobina con un **modello Ministral** di circa 6 GB (metà nella scheda video da 4 GB, metà
nella RAM), partendo dalle trascrizioni qui sopra. Ogni file di appunti è stato riletto e confrontato con la
sua trascrizione.

| Registrazione | Trascrizione | Appunti | Argomenti | Formule e numeri | Problemi trovati |
|---|---|---|---|---|---|
| Lezione 1 (Fisica, 1 h 30) | 6.422 parole | 1.602 parole, 4 parti | tutti presenti, nell'ordine giusto | 3 formule giuste, **5 sbagliate** (manca ε₀, a volte anche r o r²) | qualche frase vaga |
| Lezione 13 (Laboratorio di segnali, 54 min) | 5.896 parole | 1.541 parole, 3 parti | tutti presenti, con le domande d'esame annunciate | frequenze giuste (500 Hz, 10 kHz, picchi a 9,5 e 10,5 kHz) | un passaggio capovolto sulla demodulazione, ripetizioni tra le parti, parole sbagliate copiate dalla trascrizione |
| Conversazione in italiano e spagnolo | 1.057 parole | 866 parole, 1 parte | - | - | ha **inventato una "lezione di traduzione"**: da qui è nato il controllo "è una lezione?" |

- Gli appunti sono circa **un quarto della trascrizione**, seguono l'ordine della lezione e hanno sommario,
  concetti chiave e possibili domande d'esame.
- Il punto debole sono le **formule**. Nella lezione di Fisica la trascrizione aveva già scritto "x con 0" al posto
  di "epsilon zero", e il modello ha tolto ε₀ dalle formule. Scrivere i termini difficili (es. "epsilon zero")
  nel campo *Materia e termini difficili* aiuta, ma le formule vanno **sempre ricontrollate** sul libro o sulle slide.
- Gli appunti fatti da una trascrizione rivista sono risultati quasi uguali (1.128 contro 1.121 parole).
- Tempi: con il **solo processore** (Ryzen 5 5600H) circa **22 minuti** per gli appunti di 1 ora di lezione.
  Con la scheda video i tempi scendono in base a quanta parte del modello entra nella sua memoria
  (vedi la tabella dei modelli consigliati).
- Queste prove usano solo il modello Ministral: gli altri modelli dell'elenco non sono ancora stati misurati qui.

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

- **Trascrizione offline**: audio lunghi (2-3 ore), salta i silenzi, mostra avanzamento e tempo residuo.
  Risultato: `nome.trascrizione.md`.
- **Appunti offline (facoltativi)**: la lezione viene divisa in parti da ~15 minuti, poi riassunta:
  sommario, appunti per argomento, concetti chiave e possibili domande d'esame.
- **Cicli di revisione (0-3, facoltativi)**: il modello rilegge appunti e trascrizione, aggiunge ciò che manca,
  corregge errori e toglie ripetizioni. Più completi, ma ogni ciclo aumenta i tempi.
- **Controllo "è una lezione?"**: prima di fare gli appunti, Sbobina controlla che la registrazione sia
  davvero una lezione. Se sembra una conversazione o quasi solo silenzio, chiede se continuare:
  niente appunti inventati.
- **Conversione automatica**: qualsiasi audio o video viene convertito se serve; i file danneggiati
  vengono recuperati saltando le parti rovinate.
- **GPU/VRAM quando c'è**: Automatico / Sì / No. Whisper usa le GPU NVIDIA, Ollama anche altre GPU compatibili.
- **Formato appunti a scelta**: PDF (predefinito) oppure Markdown (`.md`, testo modificabile).

## Problemi comuni

| Problema | Soluzione |
|---|---|
| "Prima estrai lo ZIP" | Tasto destro sullo ZIP → *Estrai tutto*, poi apri `Installa.bat` dalla cartella estratta. |
| Windows blocca `Installa.bat` | *Ulteriori informazioni → Esegui comunque* (o *Esegui*). |
| L'installazione si interrompe | Controlla la connessione e rilancia `Installa.bat`: riparte da dove era arrivata. Dettagli in `installazione.log`. |
| Download di un modello Ministral non riuscito | Aggiorna Ollama da [ollama.com](https://ollama.com) (serve la 0.13.1 o più recente) e riprova. |
| Hai spostato la cartella e Sbobina non parte | Rilancia `Installa.bat` dalla nuova posizione. |
| Gli appunti sono lenti | Riduci i cicli di revisione o scegli un modello più leggero (*Scegli / installa modello...*). |
| La trascrizione sbaglia i termini tecnici | Scrivi la materia e i termini difficili nel campo *Materia e termini difficili* o usa la qualità *Massima*. |
| Trascrizione vuota o quasi | L'audio è coperto dal rumore: registra più vicino a chi parla. |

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
| `modelli.json` | Elenco dei modelli consigliati per gli appunti (aggiornabile, in italiano e inglese) |
| `aggiorna.py` / `versione.json` | Aggiornamento automatico da GitHub |
| `Installa.bat` / `setup.ps1` | Installazione: scelta della lingua e preparazione dei componenti |
| `installa_gui.py` | Installazione: procedura guidata per la scelta dei modelli (italiano / inglese) |
| `requisiti.txt` | Componenti Python necessari |
| `Apri app.bat` | Apre l'app senza il collegamento sul desktop |

## Limiti

- Gli appunti generati da un modello locale possono contenere errori: verifica sempre sulla
  registrazione i punti importanti.
- La trascrizione non vede la lavagna (perde i riferimenti a "questo", "qui") e a volte sbaglia
  i termini più tecnici.
- Con molto rumore (brusio forte, telefono lontano) la trascrizione peggiora molto.
- La trascrizione e l'app sono in italiano; l'installazione è anche in inglese.
- Testato su Windows 11.
