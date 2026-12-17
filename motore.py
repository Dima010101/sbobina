"""
Motore dell'app "Sbobina".

  1. trascrivi()        audio -> <nome>.trascrizione.md     (offline, faster-whisper)
  2. appunti_offline()  .md   -> <nome>.appunti.md          (offline, Ollama, facoltativo)
     con 0..N cicli di revisione: il modello rilegge appunti + trascrizione e li corregge.

Il file .trascrizione.md si può anche caricare a mano nella chat di Gemini/ChatGPT.

GPU/VRAM: modalità "auto" | "si" | "no"
  - Whisper usa la GPU solo se è NVIDIA (CUDA); altrimenti CPU.
  - Ollama usa da solo la VRAM disponibile (NVIDIA, AMD...); con "no" resta su CPU.

Uso anche da riga di comando (utile per prove):
  python motore.py lezione.mp3                       # trascrive + appunti offline
  python motore.py lezione.mp3 --appunti no          # solo trascrizione
  python motore.py lezione.trascrizione.md --revisioni 1
"""
import difflib
import gc
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
MAC = sys.platform == "darwin"
# se l'installazione ha creato la cartella "modelli", i modelli Whisper stanno lì
# (per disinstallare Sbobina basta cancellarne la cartella)
if (Path(__file__).resolve().parent / "modelli").is_dir():
    os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parent / "modelli"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = "http://" + OLLAMA_HOST
REPO_GITHUB = "Dima010101/sbobina"  # da qui arrivano aggiornamenti ed elenco dei modelli
AUTORE = "@ov.dimitri"
MODELLI_WHISPER = {"massima": "large-v3", "precisa": "large-v3-turbo", "veloce": "small"}
# nomi mostrati all'utente (i valori interni restano quelli sopra, già salvati nelle impostazioni)
NOMI_QUALITA = {"veloce": "Minima", "precisa": "Media", "massima": "Massima"}
OLLAMA_DEFAULT = "gemma4:e4b"

# Punti forti e limiti dei modelli, mostrati nell'installer e nel pulsante "Modelli" dell'app
INFO_WHISPER = {
    "large-v3": {
        "adatto": "È il più preciso in tutte le materie, soprattutto con i termini rari: nomi di farmaci, "
                  "termini latini, parole straniere.",
        "limiti": "Senza una scheda video NVIDIA è molto lento: circa 1 ora e 40 minuti per ogni ora di lezione."},
    "large-v3-turbo": {
        "adatto": "Funziona molto bene con lettere, storia, filosofia, diritto, economia e psicologia, e bene "
                  "anche con medicina, biologia, fisica e ingegneria.",
        "limiti": "Sbaglia un po' più spesso i termini rari (nomi di farmaci, termini latini, sigle come p53) "
                  "e le formule lette a voce in matematica e chimica."},
    "small": {
        "adatto": "Va bene per le materie discorsive (lettere, storia, diritto), se la registrazione è chiara "
                  "e fatta da vicino.",
        "limiti": "Sbaglia spesso i termini tecnici: è sconsigliato per medicina, chimica e matematica, "
                  "e nelle aule rumorose."},
}
LIMITI_TRASCRIZIONE = (
    "Nessun modello vede la lavagna o le slide. Le formule dette a voce vengono scritte a parole "
    "(per esempio «x al quadrato»). Le voci lontane dal telefono, come le domande degli studenti, "
    "e due persone che parlano insieme possono andare perse.")
LIMITI_APPUNTI = (
    "Gli appunti sono un riassunto: qualche dettaglio può mancare. Controlla sempre formule, passaggi "
    "di calcolo, dosi, valori e nomi propri. Se la trascrizione ha sbagliato una parola, il modello di "
    "solito la corregge, ma non sempre.")
INFO_SCONOSCIUTO = {
    "adatto": "Questo modello non è nell'elenco di Sbobina, quindi non è stato valutato: il risultato "
              "dipende dal modello.",
    "limiti": "Dopo la prima lezione controlla bene soprattutto le formule e i termini tecnici.", "noto": False}

# Gli stessi testi in inglese (installer in inglese)
NOMI_QUALITA_EN = {"veloce": "Minimum", "precisa": "Medium", "massima": "Maximum"}
INFO_WHISPER_EN = {
    "large-v3": {
        "adatto": "The most accurate in every subject, especially with rare terms: drug names, Latin terms, "
                  "foreign words.",
        "limiti": "Very slow without an NVIDIA graphics card: about 1 hour 40 minutes for each hour of lecture."},
    "large-v3-turbo": {
        "adatto": "Works very well for literature, history, philosophy, law, economics and psychology, and well "
                  "for medicine, biology, physics and engineering too.",
        "limiti": "Gets rare terms (drug names, Latin terms, acronyms like p53) and formulas read aloud in maths "
                  "and chemistry wrong a little more often."},
    "small": {
        "adatto": "Fine for discursive subjects (literature, history, law) if the recording is clear and made "
                  "close to the speaker.",
        "limiti": "Often gets technical terms wrong: not recommended for medicine, chemistry and maths, "
                  "or in noisy lecture halls."},
}
LIMITI_TRASCRIZIONE_EN = (
    "No model can see the blackboard or the slides. Formulas spoken aloud are written out in words "
    "(for example «x squared»). Voices far from the phone, such as students' questions, and two people "
    "talking at once can be lost.")
LIMITI_APPUNTI_EN = (
    "The notes are a summary: some details may be missing. Always check formulas, calculation steps, "
    "doses, values and proper names. If the transcription misheard a word, the model usually fixes it, "
    "but not always.")
INFO_SCONOSCIUTO_EN = {
    "adatto": "This model is not in Sbobina's list, so it has not been evaluated: the result depends on the model.",
    "limiti": "After the first lecture, check formulas and technical terms carefully.", "noto": False}


def catalogo_locale() -> list:
    """Elenco dei modelli per gli appunti dalla copia di modelli.json nella cartella dell'app."""
    try:
        return json.loads((Path(__file__).resolve().parent / "modelli.json").read_text("utf-8"))["appunti"]
    except Exception:
        return []


def info_appunti(tag: str, catalogo=None, lingua: str = "it") -> dict:
    """Punti forti e limiti di un modello per gli appunti (prima dal catalogo dato, poi da quello locale).
    Con lingua="en" usa i testi inglesi del catalogo (adatto_en, limiti_en) se ci sono."""
    en = lingua == "en"
    base = tag[: -len(":latest")] if tag.endswith(":latest") else tag
    for elenco in (catalogo or [], catalogo_locale()):
        m = next((m for m in elenco if m.get("tag") == base and m.get("adatto") and m.get("limiti")), None)
        if m:
            if en and m.get("adatto_en") and m.get("limiti_en"):
                return {"adatto": m["adatto_en"], "limiti": m["limiti_en"]}
            return {"adatto": m["adatto"], "limiti": m["limiti"]}
    n = base.lower()
    if "coder" in n or "code" in n.split(":")[0].split("-"):
        if en:
            return {"adatto": "Writing and explaining programming code.", "noto": False,
                    "limiti": "It specialises in programming: for lecture notes it works worse than a "
                              "general model."}
        return {"adatto": "Scrivere e spiegare codice di programmazione.", "noto": False,
                "limiti": "È specializzato nella programmazione: per gli appunti in italiano funziona peggio "
                          "di un modello generico."}
    if any(k in n for k in ("moondream", "llava", "vision", "-vl")):
        if en:
            return {"adatto": "Describing what is in images.", "noto": False,
                    "limiti": "It is made for images: not well suited to lecture notes."}
        return {"adatto": "Descrivere il contenuto delle immagini.", "noto": False,
                "limiti": "È fatto per le immagini: per gli appunti di una lezione è poco adatto."}
    if "embed" in n:
        if en:
            return {"adatto": "Searching for information in texts (it does not write text).", "noto": False,
                    "limiti": "It cannot create notes."}
        return {"adatto": "Cercare informazioni nei testi (non scrive testo).", "noto": False,
                "limiti": "Non può creare appunti."}
    return INFO_SCONOSCIUTO_EN if en else INFO_SCONOSCIUTO


def whisper_presente(nome: str) -> bool:
    try:
        from faster_whisper.utils import download_model
        download_model(nome, local_files_only=True)
        return True
    except Exception:
        return False


def stima_minuti(scrittura_tps: float, lettura_tps: float, cicli: int = 0) -> float:
    """Minuti per gli appunti di 1 ora di lezione (~9000 parole di trascrizione).
    Prima stesura: legge ~16000 token, ne scrive ~4500. Ogni revisione rilegge
    trascrizione + appunti (~22000) e riscrive gli appunti (~4500)."""
    letti = 16000 + cicli * 22000
    scritti = 4500 * (1 + cicli)
    return (scritti / max(scrittura_tps, 0.1) + letti / max(lettura_tps, 0.1)) / 60


def trova_ollama():
    exe = shutil.which("ollama")
    if exe:
        return exe
    if MAC:
        # app Ollama (in Applicazioni) oppure installazione con Homebrew
        candidati = [Path(a) / "Ollama.app" / "Contents" / "Resources" / "ollama"
                     for a in ("/Applications", Path.home() / "Applications")]
        candidati += [Path("/opt/homebrew/bin/ollama"), Path("/usr/local/bin/ollama")]
        return next((str(p) for p in candidati if p.exists()), None)
    p = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    return str(p) if p.exists() else None


def apri_file(percorso) -> None:
    """Apre un file o una cartella con il programma predefinito (Esplora file, Finder...)."""
    if MAC:
        subprocess.Popen(["open", str(percorso)])
    elif os.name == "nt":
        os.startfile(percorso)
    else:
        subprocess.Popen(["xdg-open", str(percorso)])


class Errore(Exception):
    pass


class Annullato(Exception):
    pass


class Reporter:
    """Riceve log e avanzamento. La GUI ne usa una sottoclasse."""

    def __init__(self):
        self.stop = threading.Event()

    def log(self, msg: str) -> None:
        print(msg, flush=True)

    def progress(self, frac, testo: str = "") -> None:  # frac 0..1 oppure None (indefinito)
        print(f"\r  {testo:<70}", end="\n" if frac == 1 else "", flush=True)

    def check(self) -> None:
        if self.stop.is_set():
            raise Annullato()


# --------------------------------------------------------------------------- #
# Utilità
# --------------------------------------------------------------------------- #
def hms(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def aggiungi_dll_cuda() -> None:
    """Windows: rende visibili le DLL CUDA installate via pip (nvidia-cublas/cudnn)."""
    if os.name != "nt":
        return
    import site

    cartelle = list(site.getsitepackages())
    try:
        cartelle.append(site.getusersitepackages())
    except Exception:
        pass
    for sp in cartelle:
        for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(d)
            except OSError:
                pass
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


aggiungi_dll_cuda()


def cuda_disponibile() -> bool:
    """True se c'è una GPU NVIDIA e le librerie CUDA per Whisper sono caricabili."""
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() <= 0:
            return False
        if os.name == "nt":
            import ctypes

            for dll in ("cublas64_12.dll", "cudnn64_9.dll"):
                ctypes.WinDLL(dll)
        return True
    except Exception:
        return False


def descrivi_gpu() -> str:
    """Testo breve sulle schede video presenti (per la finestra)."""
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8, creationflags=NO_WINDOW,
        )
        if r.returncode == 0 and r.stdout.strip():
            nome, mb = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
            cuda = "Whisper e Ollama possono usarla" if cuda_disponibile() else "solo Ollama (CUDA per Whisper non pronto)"
            return f"{nome} ({int(mb) / 1024:.0f} GB VRAM) - {cuda}"
    except Exception:
        pass
    if MAC:
        chip = nome_chip_mac()
        if chip.startswith("Apple"):
            return f"{chip} - Ollama usa la GPU del chip (Metal); Whisper usa il processore"
        return f"{chip or 'Mac Intel'} - si usa il processore"
    if os.name == "nt":
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_VideoController).Name -join ' + '"],
                capture_output=True, text=True, timeout=15, creationflags=NO_WINDOW,
            )
            nomi = r.stdout.strip()
            if nomi:
                return f"{nomi} - nessuna NVIDIA: Whisper usa la CPU, Ollama decide da solo"
        except Exception:
            pass
    return "Nessuna GPU NVIDIA: si usa la CPU"


def nome_chip_mac() -> str:
    """Mac: nome del processore, es. "Apple M2 Pro" o "Intel(R) Core(TM) i5...". Vuoto se non si legge."""
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


# --------------------------------------------------------------------------- #
# 1. Trascrizione (offline)
# --------------------------------------------------------------------------- #
# formati che Whisper legge direttamente; tutti gli altri vengono prima convertiti in WAV
FORMATI_DIRETTI = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".opus", ".flac", ".mp4", ".webm", ".mkv", ".mov"}


def _errore_lettura(e: Exception) -> bool:
    try:
        import av
        if isinstance(e, av.error.FFmpegError):
            return True
    except ImportError:
        pass
    testo = str(e).lower()
    return any(p in testo for p in ("invalid data", "decod", "demux", "codec", "end of file"))


def prepara_audio(audio: Path, rep: Reporter):
    """Controlla che il file contenga davvero dell'audio e, se il formato è insolito, lo converte.
    Restituisce (file da trascrivere, True se è una copia temporanea da cancellare)."""
    import av
    try:
        contenitore = av.open(str(audio))
    except Exception:
        raise Errore(f"'{audio.name}' non è un file audio o video leggibile: forse è un documento, "
                     f"un'immagine o un file danneggiato.")
    with contenitore:
        if not contenitore.streams.audio:
            raise Errore(f"'{audio.name}' non contiene audio (forse è un'immagine o un video muto).")
    if audio.suffix.lower() in FORMATI_DIRETTI:
        return audio, False
    rep.log(f"Formato '{audio.suffix or 'senza estensione'}': converto l'audio in un formato standard...")
    return converti_in_wav(audio, rep), True


def converti_in_wav(audio: Path, rep: Reporter) -> Path:
    """Converte qualsiasi audio/video in WAV mono 16 kHz (quello che usa Whisper),
    saltando le parti danneggiate invece di fermarsi."""
    import tempfile
    import wave

    import av
    out = Path(tempfile.gettempdir()) / f"sbobina_{os.getpid()}_{re.sub(r'[^A-Za-z0-9]+', '_', audio.stem)[:40]}.wav"
    saltati = 0
    with av.open(str(audio)) as c, wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        flusso = c.streams.audio[0]
        durata = c.duration / av.time_base if c.duration else None
        ricampiona = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for pacchetto in c.demux(flusso):
            rep.check()
            try:
                frame = pacchetto.decode()
            except av.error.FFmpegError:
                saltati += 1
                continue
            for f in frame:
                for r in ricampiona.resample(f):
                    w.writeframes(r.to_ndarray().tobytes())
                if durata and f.time:
                    rep.progress(min(f.time / durata, 1), f"Conversione dell'audio {min(f.time / durata, 1) * 100:.0f}%")
        for r in ricampiona.resample(None):
            w.writeframes(r.to_ndarray().tobytes())
    if saltati:
        rep.log(f"Attenzione: {saltati} pezzi dell'audio erano danneggiati e sono stati saltati.")
    if out.stat().st_size < 16000 * 2:  # meno di un secondo di audio
        out.unlink(missing_ok=True)
        raise Errore(f"'{audio.name}': non sono riuscito a ricavare dell'audio (file danneggiato?).")
    return out


def trascrivi(audio, rep: Reporter, qualita="precisa", lingua="it", argomento="", gpu="auto",
              cartella_out=None) -> Path:
    audio = Path(audio)
    sorgente, temporaneo = prepara_audio(audio, rep)
    try:
        return _trascrivi(audio, sorgente, temporaneo, rep, qualita, lingua, argomento, gpu, cartella_out)
    finally:
        if temporaneo:
            Path(sorgente).unlink(missing_ok=True)


def _trascrivi(audio: Path, sorgente: Path, temporaneo: bool, rep: Reporter, qualita, lingua, argomento,
               gpu, cartella_out) -> Path:
    from faster_whisper import WhisperModel

    cartella = Path(cartella_out) if cartella_out else audio.parent
    out_md = cartella / f"{audio.stem}.trascrizione.md"
    nome_modello = MODELLI_WHISPER.get(qualita, qualita)

    dispositivo = "cpu"
    if gpu != "no":
        if cuda_disponibile():
            dispositivo = "cuda"
        elif gpu == "si":
            rep.log("Nessuna GPU NVIDIA utilizzabile per Whisper: uso la CPU.")

    def esegui(dispositivo, sorgente):
        compute = "int8_float16" if dispositivo == "cuda" else "int8"
        threads = max(1, (os.cpu_count() or 4) // 2)
        rep.log(f"Carico Whisper '{nome_modello}' su {'GPU' if dispositivo == 'cuda' else 'CPU'} "
                f"(la prima volta lo scarica, può volerci qualche minuto)...")
        rep.progress(None, "Caricamento modello...")
        modello = WhisperModel(nome_modello, device=dispositivo, compute_type=compute, cpu_threads=threads)
        segmenti, info = modello.transcribe(
            str(sorgente),
            language=None if lingua == "auto" else lingua,
            beam_size=5 if dispositivo == "cuda" else 1,
            vad_filter=True,                   # salta i silenzi
            condition_on_previous_text=False,  # evita ripetizioni in loop su audio lunghi
            # materia e termini difficili scritti dall'utente: Whisper tende a scriverli così
            initial_prompt=f"Lezione universitaria di {argomento}." if argomento else None,
        )
        durata = info.duration or 1
        rep.log(f"Durata audio: {hms(durata)} - lingua: {info.language}")
        tmp = out_md.with_suffix(".parziale")
        t0 = time.time()
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"# Trascrizione: {audio.stem}\n\n"
                    f"*Durata {hms(durata)} · lingua {info.language} · Whisper {nome_modello}*\n\n")
            paragrafo, inizio_par = [], 0.0
            for s in segmenti:
                rep.check()
                testo = s.text.strip()
                if testo:
                    if not paragrafo:
                        inizio_par = s.start
                    paragrafo.append(testo)
                    if s.end - inizio_par >= 45:  # un paragrafo ogni ~45 s
                        f.write(f"**[{hms(inizio_par)}]** {' '.join(paragrafo)}\n\n")
                        f.flush()
                        paragrafo = []
                frac = min(s.end / durata, 1)
                eta = (time.time() - t0) / max(s.end, 1) * (durata - s.end)
                rep.progress(frac, f"Trascrizione {frac * 100:.0f}% - mancano ~{hms(eta)}")
            if paragrafo:
                f.write(f"**[{hms(inizio_par)}]** {' '.join(paragrafo)}\n\n")
        tmp.replace(out_md)
        rep.progress(1, f"Trascrizione completata in {hms(time.time() - t0)}")
        del modello
        gc.collect()

    convertito = None
    try:
        for _ in range(3):  # al massimo: lettura diretta, conversione, CPU invece della GPU
            try:
                esegui(dispositivo, convertito or sorgente)
                break
            except (Annullato, Errore):
                raise
            except Exception as e:
                if _errore_lettura(e) and not temporaneo and not convertito:
                    rep.log("L'audio non si legge bene così com'è: lo converto e riprovo...")
                    convertito = converti_in_wav(audio, rep)
                elif dispositivo == "cuda":
                    rep.log(f"GPU non utilizzabile ({e}); passo alla CPU.")
                    dispositivo = "cpu"
                else:
                    raise
                gc.collect()
    finally:
        if convertito:
            convertito.unlink(missing_ok=True)
    rep.log(f"Trascrizione salvata: {out_md}")
    return out_md


def leggi_trascrizione(path) -> list:
    """Restituisce [(secondi, testo), ...] da una trascrizione .md/.txt (con o senza minuti)."""
    righe = []
    for r in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        r = r.strip()
        if not r or r.startswith("#") or (r.startswith("*") and r.endswith("*") and not r.startswith("**[")):
            continue
        m = re.match(r"^\**\[(\d\d):(\d\d):(\d\d)\]\**\s*(.*)", r)
        if m:
            h, mi, s, t = m.groups()
            righe.append((int(h) * 3600 + int(mi) * 60 + int(s), t))
        else:
            righe.append((righe[-1][0] if righe else 0, r))
    return righe


def _out_appunti(trascrizione: Path) -> Path:
    nome = trascrizione.name
    for suff in (".trascrizione.md", ".trascrizione.txt", ".md", ".txt"):
        if nome.endswith(suff):
            nome = nome[: -len(suff)]
            break
    return trascrizione.parent / f"{nome}.appunti.md"


# --------------------------------------------------------------------------- #
# 2a. Appunti offline con Ollama
# --------------------------------------------------------------------------- #
SISTEMA = (
    "Sei un assistente che prende appunti universitari accurati a partire dalla trascrizione "
    "automatica di una lezione. La trascrizione può contenere errori di riconoscimento vocale: "
    "correggili quando il senso è chiaro dal contesto, ma non inventare mai contenuti che non "
    "sono stati detti. Mantieni corretta la terminologia tecnica, anche medica o latina (nomi di "
    "farmaci, strutture anatomiche, malattie, esami), e riporta esattamente dosi, valori e unità di "
    "misura detti dal docente. Scrivi in {lingua}, in Markdown. "
    "Scrivi le formule in testo semplice con i simboli (λ, π, ε₀, θ, ∫, Σ, √, ², ·, →, ≤), "
    "per esempio: E = λ / (2π ε₀ r). Non usare MAI LaTeX: niente \\frac, \\( \\), \\[ \\] o $...$."
)

# Conversione di LaTeX in testo leggibile, per le formule che il modello scrive comunque in LaTeX
_SIMBOLI = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ",
    "eta": "η", "theta": "θ", "vartheta": "θ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ",
    "Omega": "Ω", "int": "∫", "oint": "∮", "iint": "∬", "sum": "Σ", "prod": "Π", "infty": "∞", "partial": "∂",
    "nabla": "∇", "cdot": "·", "times": "×", "div": "÷", "pm": "±", "leq": "≤", "le": "≤", "geq": "≥",
    "ge": "≥", "neq": "≠", "ne": "≠", "approx": "≈", "propto": "∝", "rightarrow": "→", "to": "→",
    "Rightarrow": "⇒", "leftarrow": "←", "leftrightarrow": "↔", "Leftrightarrow": "⇔", "in": "∈",
    "forall": "∀", "exists": "∃", "degree": "°", "circ": "°", "ldots": "…", "dots": "…", "cdots": "⋯",
    "quad": " ", "qquad": "  ", ",": " ", ";": " ", "!": "", "sin": "sin", "cos": "cos", "tan": "tan",
    "log": "log", "ln": "ln", "exp": "exp", "lim": "lim", "max": "max", "min": "min",
}
_APICI = str.maketrans("0123456789+-=()n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ")
_PEDICI = str.maketrans("0123456789+-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")


def _gruppo(x: str, denominatore: bool) -> str:
    x = x.strip()
    if re.fullmatch(r"[^\W\d_]|\d+", x) or (not denominatore and re.fullmatch(r"\w+", x)):
        return x  # una lettera o un numero (o una parola al numeratore): niente parentesi
    return f"({x})"


def _formula_semplice(f: str) -> str:
    f = re.sub(r"\\(?:mathbf|mathrm|mathit|vec|text|textbf|operatorname|boldsymbol|hat|bar)\s*\{([^{}]*)\}", r"\1", f)
    f = re.sub(r"\\left|\\right|\\displaystyle|\\limits", "", f)
    f = re.sub(r"\\(?!d?t?frac\b|sqrt\b)([A-Za-z]+|[,;!])", lambda m: _SIMBOLI.get(m[1], m[1]), f)
    for _ in range(4):  # \frac anche annidate
        f = re.sub(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
                   lambda m: _gruppo(m[1], False) + "/" + _gruppo(m[2], True), f)
        f = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"√(\1)", f)
    f = re.sub(r"\^\{([0-9+\-=()n]+)\}|\^([0-9n])", lambda m: (m[1] or m[2]).translate(_APICI), f)
    f = re.sub(r"_\{([0-9+\-=()]+)\}|_([0-9])", lambda m: (m[1] or m[2]).translate(_PEDICI), f)
    f = re.sub(r"\^\{([^{}]*)\}", lambda m: "^" + (m[1] if len(m[1]) == 1 else f"({m[1]})"), f)
    f = re.sub(r"_\{([^{}]*)\}", r"_\1", f)
    f = re.sub(r"[{}]", "", re.sub(r"[ \t]{2,}", " ", f)).strip()
    return re.sub(r"(/\S+) (?=\S+/)", r"\1 · ", f)  # due frazioni di seguito: λ/(4π) · 1/r


def formule_leggibili(md: str) -> str:
    """Trasforma le formule LaTeX (\\( \\), \\[ \\], $ $, $$ $$) in testo con simboli Unicode."""
    md = re.sub(r"\$\$(.+?)\$\$|\\\[(.+?)\\\]", lambda m: "\n**" + _formula_semplice(m[1] or m[2]) + "**\n",
                md, flags=re.S)
    md = re.sub(r"\\\((.+?)\\\)", lambda m: _formula_semplice(m[1]), md, flags=re.S)
    md = re.sub(r"(?<![\w$\\])\$([^$\n]+?)\$(?![\w$])", lambda m: _formula_semplice(m[1]), md)
    return md

PROMPT_BLOCCO = """Questa è la parte {i} di {n} della lezione{argomento} (da {inizio} a {fine}).
Trasformala in appunti di studio dettagliati:
- un titoletto ### per ogni argomento trattato
- elenchi puntati con concetti, definizioni e passaggi logici
- riporta formule, date, nomi, numeri ed esempi fatti dal docente
- segnala con "**Importante:**" ciò che il docente sottolinea (es. "questo è da esame")
- ignora saluti, battute, ripetizioni e parti organizzative irrilevanti, ma tieni avvisi su esami e scadenze
- ogni informazione compare UNA sola volta: niente sezioni "Conclusione", "Riepilogo" o "Note aggiuntive" che ripetono
- usa solo titoletti ### (mai # o ##)
- se questa parte non contiene contenuti di lezione (chiacchiere, rumore, conversazione privata), scrivi solo
  "_Nessun contenuto di lezione in questa parte._" senza inventare nulla
Non scrivere introduzioni o conclusioni: solo gli appunti.

TRASCRIZIONE:
\"\"\"
{testo}
\"\"\""""

PROMPT_REVISIONE = """Revisione {c} di {tot} degli appunti della parte {i} di {n} della lezione{argomento}.
Confronta con attenzione gli APPUNTI con la TRASCRIZIONE e riscrivili migliorati:
- aggiungi concetti, definizioni, esempi, formule, numeri o avvisi presenti nella trascrizione ma mancanti negli appunti
- correggi ciò che è sbagliato o impreciso rispetto alla trascrizione
- elimina ciò che negli appunti non trova riscontro nella trascrizione
- elimina le ripetizioni: ogni informazione deve comparire una sola volta
- rendi più chiari ordine e titoletti ### (mai # o ##), mantenendo "**Importante:**" dove serve
Scrivi SOLO gli appunti completi revisionati, senza commenti sulla revisione.

TRASCRIZIONE:
\"\"\"
{testo}
\"\"\"

APPUNTI DA REVISIONARE:
\"\"\"
{appunti}
\"\"\""""

PROMPT_FINALE = """Qui sotto ci sono gli appunti dettagliati di un'intera lezione{argomento}, divisi in parti.
Scrivi SOLO queste sezioni, in quest'ordine:

# <titolo della lezione>
## Sommario
(5-10 righe che spiegano di cosa parla la lezione e il filo logico)
## Concetti chiave
(elenco puntato dei concetti più importanti, MASSIMO 15, ognuno con una riga di spiegazione)
## Possibili domande d'esame
(3-8 domande)

Non riscrivere gli appunti dettagliati e non elencare dettagli pratici minori: scegli solo l'essenziale.
Se il testo NON sembra una lezione (per esempio una conversazione privata) o è troppo frammentario,
scrivilo chiaramente nel Sommario e non inventare argomenti, concetti o domande.

APPUNTI:
\"\"\"
{appunti}
\"\"\""""


def _get_json(url: str, timeout=10, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def ollama_modelli(host=OLLAMA_HOST) -> list:
    try:
        return [m["name"] for m in _get_json(f"{host}/api/tags").get("models", [])]
    except (urllib.error.URLError, OSError) as e:
        raise Errore(f"Ollama non risponde su {host} ({e}).")


def ollama_avvia_se_serve(rep: Reporter, host=OLLAMA_HOST) -> list:
    try:
        return ollama_modelli(host)
    except Errore:
        pass
    exe = trova_ollama()
    if not exe:
        raise Errore("Gli appunti offline non sono installati: usa il pulsante 'Scegli / installa modello'.")
    rep.log("Avvio Ollama...")
    subprocess.Popen([exe, "serve"], creationflags=NO_WINDOW,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        time.sleep(1)
        try:
            return ollama_modelli(host)
        except Errore:
            pass
    raise Errore("Ollama non si avvia. Aprilo dalla cartella Applicazioni e riprova." if MAC
                 else "Ollama non si avvia. Aprilo dal menu Start e riprova.")


def ollama_uso_vram(modello: str, host=OLLAMA_HOST) -> str:
    try:
        for m in _get_json(f"{host}/api/ps").get("models", []):
            if m.get("name", "").split(":")[0] == modello.split(":")[0]:
                tot, vram = m.get("size", 0), m.get("size_vram", 0)
                if vram <= 0:
                    return "Ollama sta usando solo la CPU/RAM."
                return f"Ollama: {vram / 2**30:.1f} GB in VRAM su {tot / 2**30:.1f} GB ({vram / max(tot, 1) * 100:.0f}% su GPU)."
    except Exception:
        pass
    return ""


_CAPACITA = {}


def ollama_ragiona(modello: str, host=OLLAMA_HOST) -> bool:
    """True se il modello ha la modalità "ragionamento" (thinking), che qui va spenta: è lenta."""
    if modello not in _CAPACITA:
        try:
            req = urllib.request.Request(f"{host}/api/show", data=json.dumps({"model": modello}).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                _CAPACITA[modello] = "thinking" in json.load(r).get("capabilities", [])
        except Exception:
            _CAPACITA[modello] = False
    return _CAPACITA[modello]


def ollama_chat(rep: Reporter, modello: str, sistema: str, utente: str, num_ctx: int, gpu="auto",
                etichetta="", host=OLLAMA_HOST) -> str:
    opzioni = {"num_ctx": num_ctx, "temperature": 0.3}
    if gpu == "no":
        opzioni["num_gpu"] = 0  # nessun livello in VRAM
    corpo = {
        "model": modello,
        "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": utente}],
        "stream": True, "keep_alive": "5m", "options": opzioni,
    }
    if ollama_ragiona(modello, host):
        corpo["think"] = False
    req = urllib.request.Request(f"{host}/api/chat", data=json.dumps(corpo).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    pezzi, n, t0 = [], 0, time.time()
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            for riga in r:
                rep.check()
                if not riga.strip():
                    continue
                d = json.loads(riga)
                if "error" in d:
                    raise Errore(f"Ollama: {d['error']}")
                c = d.get("message", {}).get("content", "")
                if c:
                    pezzi.append(c)
                    n += 1
                    if n % 10 == 0:
                        rep.progress(None, f"{etichetta} - {n} parole/token scritti ({n / (time.time() - t0):.1f}/s)")
                if d.get("done"):
                    break
    except urllib.error.HTTPError as e:
        raise Errore(f"Ollama {e.code}: {e.read().decode('utf-8', 'replace')}")
    return re.sub(r"<think>.*?</think>", "", "".join(pezzi), flags=re.S).strip()


PROMPT_VERIFICA = """Qui sotto ci sono due estratti della trascrizione automatica di una registrazione \
(uno dall'inizio, uno dal mezzo; possono esserci errori di trascrizione).

Stabilisci se la registrazione è una LEZIONE (lezione, seminario, conferenza, corso, spiegazione \
didattica: qualcuno spiega argomenti di studio) oppure ALTRO (conversazione privata, telefonata, \
chiacchierata, riunione di lavoro, musica, film, rumore...).

Rispondi con UNA sola riga, in italiano, in uno di questi due formati:
LEZIONE: <di che argomento parla, in massimo 12 parole>
ALTRO: <che cosa si sente davvero in QUESTA registrazione, con parole tue, in massimo 12 parole>

Il motivo deve descrivere il contenuto reale degli estratti, non ripetere queste istruzioni.

--- ESTRATTO DALL'INIZIO ---
{inizio}

--- ESTRATTO DAL MEZZO ---
{mezzo}"""

PAROLE_MINUTO_MIN = 35  # in una lezione si parla di solito a 100-150 parole al minuto


def verifica_lezione(trascrizione, rep: Reporter, modello=OLLAMA_DEFAULT, gpu="auto") -> dict:
    """Controlla, prima di fare gli appunti, se la registrazione sembra davvero una lezione.
    Restituisce {"lezione": True/False/None (non so), "motivo": testo}."""
    trascrizione = Path(trascrizione)
    righe = leggi_trascrizione(trascrizione)
    parole = " ".join(t for _, t in righe).split()
    m = re.search(r"Durata\D*(\d+):(\d\d):(\d\d)", trascrizione.read_text(encoding="utf-8", errors="replace")[:600])
    durata = (int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])) if m else (righe[-1][0] if righe else 0)

    # 1. controllo veloce: quanto si parla
    if durata >= 180:
        al_minuto = len(parole) / (durata / 60)
        if al_minuto < PAROLE_MINUTO_MIN:
            return {"lezione": False, "motivo": f"quasi solo silenzio o rumore: {al_minuto:.0f} parole al minuto "
                                                f"(in una lezione di solito sono 100-150)"}
    if len(parole) < 120:
        return {"lezione": None, "motivo": "trascrizione troppo corta per capirlo"}

    # 2. il modello legge due estratti e dice che cos'è
    rep.progress(None, "Controllo che sia una lezione...")
    ollama_avvia_se_serve(rep)
    meta = len(parole) // 2
    testo = PROMPT_VERIFICA.format(inizio=" ".join(parole[:600]), mezzo=" ".join(parole[meta:meta + 600]))
    try:
        risposta = ollama_chat(rep, modello, "Sei un classificatore preciso e sintetico.", testo,
                               num_ctx=4096, gpu=gpu, etichetta="Controllo lezione")
    except Errore as e:
        return {"lezione": None, "motivo": f"controllo non riuscito ({e})"}
    riga = next((r.strip(" *#-") for r in risposta.splitlines() if r.strip()), "")
    tipo, _, motivo = riga.partition(":")
    tipo = tipo.strip().upper()
    if tipo.startswith("LEZIONE"):
        return {"lezione": True, "motivo": motivo.strip()}
    if tipo.startswith("ALTRO"):
        return {"lezione": False, "motivo": motivo.strip() or "non sembra una lezione"}
    return {"lezione": None, "motivo": riga[:150]}


def _titoli_parte(testo: str) -> str:
    """Dentro una parte i titoli devono essere ### (i livelli # e ## sono del documento)."""
    return re.sub(r"(?m)^#{1,2}\s+", "### ", testo)


def _blocchi(righe: list, parole_max: int) -> list:
    blocchi, cur, n = [], [], 0
    for t, testo in righe:
        cur.append((t, testo))
        n += len(testo.split())
        if n >= parole_max:
            blocchi.append(cur)
            cur, n = [], 0
    if cur:
        if blocchi and n < parole_max * 0.3:
            blocchi[-1].extend(cur)
        else:
            blocchi.append(cur)
    return blocchi


def appunti_offline(trascrizione, rep: Reporter, modello=OLLAMA_DEFAULT, argomento="", gpu="auto",
                    lingua_appunti="italiano", parole_per_blocco=1800, contesto=8192,
                    contesto_finale=16384, cicli_revisione=0) -> Path:
    trascrizione = Path(trascrizione)
    out_md = _out_appunti(trascrizione)
    disponibili = ollama_avvia_se_serve(rep)
    nomi = set(disponibili) | {m[: -len(":latest")] for m in disponibili if m.endswith(":latest")}
    if modello not in nomi:
        raise Errore(f"Il modello '{modello}' non è installato.\n"
                     f"Usa il pulsante 'Scegli / installa modello' oppure scegline uno dall'elenco.")

    righe = leggi_trascrizione(trascrizione)
    if not righe:
        raise Errore("La trascrizione è vuota.")
    blocchi = _blocchi(righe, parole_per_blocco)
    arg = f' di "{argomento}"' if argomento else ""
    sistema = SISTEMA.format(lingua=lingua_appunti)

    # le parti già fatte vengono riusate se l'elaborazione si interrompe
    cache = out_md.parent / (out_md.stem + ".parti")
    cache.mkdir(exist_ok=True)
    meta = cache / "info.json"
    firma = {"modello": modello, "parole": parole_per_blocco, "blocchi": len(blocchi),
             "mtime": int(trascrizione.stat().st_mtime)}
    if not meta.exists() or json.loads(meta.read_text("utf-8")) != firma:
        for f in cache.glob("*.md"):
            f.unlink()
        meta.write_text(json.dumps(firma), encoding="utf-8")

    cicli = max(0, int(cicli_revisione))
    n = len(blocchi)
    passi_tot = n * (1 + cicli) + 1
    rep.log(f"Appunti offline con '{modello}': {n} parti"
            f"{f', {cicli} cicli di revisione' if cicli else ''} + sommario"
            f"{' (GPU disattivata)' if gpu == 'no' else ''}")
    parti, t0, passo = [], time.time(), 0
    for i, b in enumerate(blocchi, 1):
        inizio = hms(b[0][0])
        fine = hms(blocchi[i][0][0]) if i < n else hms(b[-1][0])
        testo = " ".join(t for _, t in b)
        note = None
        # versione 0 = prima stesura, 1..cicli = revisioni (ognuna salvata, per riprendere)
        for c in range(cicli + 1):
            rep.check()
            f_cache = cache / f"{i:03d}_r{c}.md"
            etichetta = f"Parte {i}/{n}" + (f" - revisione {c}/{cicli}" if c else "")
            rep.progress(passo / passi_tot, etichetta)
            passo += 1
            if f_cache.exists():
                note = f_cache.read_text(encoding="utf-8")
                rep.log(f"{etichetta}: già fatta, la riuso.")
                continue
            if c == 0:
                rep.log(f"{etichetta} ({inizio} - {fine})...")
                prompt = PROMPT_BLOCCO.format(i=i, n=n, argomento=arg, inizio=inizio, fine=fine, testo=testo)
            else:
                rep.log(f"{etichetta}...")
                prompt = PROMPT_REVISIONE.format(c=c, tot=cicli, i=i, n=n, argomento=arg, testo=testo, appunti=note)
            nuova = _titoli_parte(ollama_chat(rep, modello, sistema, prompt, contesto, gpu, etichetta=etichetta))
            if c and len(nuova.split()) < 0.4 * len(note.split()):
                rep.log(f"{etichetta}: la revisione ha accorciato troppo gli appunti, tengo la versione precedente.")
                nuova = note
            uguale = c and difflib.SequenceMatcher(None, note.split(), nuova.split()).ratio() > 0.97
            note = nuova
            f_cache.write_text(note, encoding="utf-8")
            if uguale and c < cicli:
                # i modelli piccoli spesso ricopiano: altri cicli costerebbero tempo senza migliorare
                rep.log(f"{etichetta}: la revisione non ha cambiato quasi nulla, salto i cicli rimanenti "
                        f"di questa parte.")
                for c2 in range(c + 1, cicli + 1):
                    (cache / f"{i:03d}_r{c2}.md").write_text(note, encoding="utf-8")
                passo += cicli - c
                break
            if i == 1 and c == 0:
                uso = ollama_uso_vram(modello)
                if uso:
                    rep.log(uso)
        parti.append((inizio, note))

    rep.log("Sommario, concetti chiave e domande d'esame...")
    rep.progress(passo / passi_tot, "Sommario finale")
    budget = int(contesto_finale / 1.6) - 900
    testi = [n for _, n in parti]
    if sum(len(n.split()) for n in testi) > budget:
        quota = max(80, budget // len(testi))
        testi = [" ".join(n.split()[:quota]) + " [...]" for n in testi]
    appunti_testo = "\n\n".join(f"--- Parte {i} ---\n{n}" for i, n in enumerate(testi, 1))
    finale = ollama_chat(rep, modello, sistema, PROMPT_FINALE.format(argomento=arg, appunti=appunti_testo),
                         contesto_finale, gpu, etichetta="Sommario")

    testo = finale.strip() + "\n\n---\n\n# Appunti dettagliati\n\n"
    for i, (inizio, note) in enumerate(parti, 1):
        testo += f"## Parte {i} (dal minuto {inizio})\n\n{note.strip()}\n\n"
    rev = f", {cicli} cicli di revisione" if cicli else ""
    testo += (f"---\n*Appunti creati offline con Sbobina di {AUTORE} (modello {modello}{rev}) da "
              f"`{trascrizione.name}`. Verifica sulla registrazione i punti importanti.*\n")
    out_md.write_text(formule_leggibili(testo), encoding="utf-8")
    shutil.rmtree(cache, ignore_errors=True)
    rep.progress(1, f"Appunti pronti in {hms(time.time() - t0)}")
    rep.log(f"Appunti salvati: {out_md}")
    return out_md


# --------------------------------------------------------------------------- #
# 3. Esportazione in PDF (con Microsoft Edge, presente in ogni Windows 10/11;
#    sul Mac con Google Chrome, se è installato)
# --------------------------------------------------------------------------- #
CSS_PDF = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: "Segoe UI", Calibri, -apple-system, "Helvetica Neue", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1d1d1f; }
h1 { font-size: 20pt; color: #1a4f8b; border-bottom: 2px solid #1a4f8b; padding-bottom: 4px; margin-top: 18px; }
h2 { font-size: 14.5pt; color: #1a4f8b; margin-top: 18px; border-bottom: 1px solid #c9d6e6; padding-bottom: 2px; }
h3 { font-size: 12pt; color: #24364d; margin: 14px 0 4px; }
h4 { font-size: 11pt; margin: 10px 0 2px; }
ul, ol { margin: 4px 0 6px 0; padding-left: 20px; }
li { margin: 2px 0; }
strong { color: #111; }
code { font-family: Consolas, Menlo, monospace; background: #f1f3f5; padding: 0 3px; border-radius: 3px; }
blockquote { border-left: 3px solid #c9d6e6; margin: 6px 0; padding: 2px 10px; color: #444; }
hr { border: none; border-top: 1px solid #ccc; margin: 16px 0; }
em { color: #555; }
h1, h2, h3 { page-break-after: avoid; }
li { page-break-inside: avoid; }
"""


def trova_browser_pdf():
    if MAC:
        nomi = ("Google Chrome.app/Contents/MacOS/Google Chrome", "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "Chromium.app/Contents/MacOS/Chromium", "Brave Browser.app/Contents/MacOS/Brave Browser")
        candidati = [os.path.join(a, n) for n in nomi
                     for a in ("/Applications", os.path.expanduser("~/Applications"))]
        return next((c for c in candidati if os.path.isfile(c)), None)
    candidati = [
        os.path.join(os.environ.get(v, ""), *p)
        for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")
        for p in (("Microsoft", "Edge", "Application", "msedge.exe"),
                  ("Google", "Chrome", "Application", "chrome.exe"))
    ]
    return next((c for c in candidati if os.path.isfile(c)), None)


def esporta_pdf(md_path, rep: Reporter = None) -> Path:
    """Converte gli appunti .md in un PDF impaginato (A4) accanto al file."""
    import tempfile

    import markdown

    md_path = Path(md_path)
    out_pdf = md_path.with_suffix(".pdf")
    browser = trova_browser_pdf()
    if not browser:
        if MAC:
            raise Errore("Per creare il PDF sul Mac serve Google Chrome (gratuito, da google.com/chrome): "
                         "installalo e riprova.")
        raise Errore("Per creare il PDF serve Microsoft Edge o Google Chrome.")
    corpo = markdown.markdown(formule_leggibili(md_path.read_text(encoding="utf-8")),
                              extensions=["extra", "sane_lists"], output_format="html5")
    html = (f"<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'><title>{md_path.stem}</title>"
            f"<style>{CSS_PDF}</style></head><body>{corpo}</body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        f_html = Path(tmp) / "appunti.html"
        f_html.write_text(html, encoding="utf-8")
        r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--user-data-dir={Path(tmp) / 'profilo'}", "--no-first-run",
                            f"--print-to-pdf={out_pdf}", f_html.as_uri()],
                           capture_output=True, timeout=180, creationflags=NO_WINDOW)
    if not out_pdf.exists() or out_pdf.stat().st_size == 0:
        raise Errore(f"Creazione del PDF non riuscita ({r.stderr.decode('utf-8', 'replace')[-200:]}).")
    if rep:
        rep.log(f"PDF salvato: {out_pdf}")
    return out_pdf


# --------------------------------------------------------------------------- #
# Riga di comando
# --------------------------------------------------------------------------- #
def main() -> int:
    import argparse

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Audio di una lezione -> trascrizione -> appunti.")
    p.add_argument("file", help="file audio, oppure una trascrizione .md/.txt")
    p.add_argument("--appunti", choices=["offline", "no"], default="offline")
    p.add_argument("--qualita", default="precisa", help="precisa | veloce | nome modello Whisper")
    p.add_argument("--lingua", default="it")
    p.add_argument("--argomento", default="")
    p.add_argument("--gpu", choices=["auto", "si", "no"], default="auto")
    p.add_argument("--modello-ollama", default=OLLAMA_DEFAULT)
    p.add_argument("--revisioni", type=int, default=0, help="cicli di revisione degli appunti (0 = nessuno)")
    a = p.parse_args()
    rep = Reporter()
    f = Path(a.file)
    try:
        if f.suffix.lower() not in (".md", ".txt"):
            f = trascrivi(f, rep, a.qualita, a.lingua, a.argomento, a.gpu)
        if a.appunti == "offline":
            appunti_offline(f, rep, a.modello_ollama, a.argomento, a.gpu, cicli_revisione=a.revisioni)
    except Errore as e:
        print(f"\nERRORE: {e}")
        return 1
    except KeyboardInterrupt:
        print("\nInterrotto.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
