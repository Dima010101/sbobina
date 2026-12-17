"""
Sceglie e installa il modello per gli appunti offline in base al PC.

Guarda RAM, scheda video (VRAM NVIDIA), processore e spazio libero, mostra quali
modelli il PC può far girare bene, consiglia il migliore e lo installa con Ollama
(installando anche Ollama se manca). Il modello scelto viene salvato in config.json.

  python scegli_modello.py            # interattivo
  python scegli_modello.py --auto     # installa il consigliato senza chiedere
  python scegli_modello.py --solo-consiglio
"""
import argparse
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motore import MAC, NOMI_QUALITA, REPO_GITHUB, nome_chip_mac, stima_minuti, trova_ollama  # stesse stime dell'app

CARTELLA = Path(__file__).resolve().parent
CONFIG = CARTELLA / "config.json"
HOST = "http://localhost:11434"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Elenco dei modelli per gli appunti (dal migliore al più leggero): sta in modelli.json.
# Si scarica la versione aggiornata da GitHub, così i modelli nuovi vengono proposti
# senza aggiornare l'app; senza Internet si usa la copia inclusa nella cartella.
URL_CATALOGO = f"https://raw.githubusercontent.com/{REPO_GITHUB}/main/modelli.json"
EXTRA_CONTESTO = 1.5    # GB per il contesto (testo da elaborare)


def _catalogo_valido(dati) -> bool:
    try:
        return len(dati["appunti"]) > 0 and all(
            isinstance(m["tag"], str) and float(m["gb"]) > 0 and float(m["totali"]) >= float(m["attivi"]) > 0
            and isinstance(m["qualita"], str) for m in dati["appunti"])
    except (KeyError, TypeError, ValueError):
        return False


LINGUA = "it"  # lingua dei testi mostrati ("it" o "en"); l'installer in inglese la imposta a "en"


def carica_catalogo():
    """(modelli, data dell'elenco, True se scaricato ora): la versione online, oppure la copia locale
    se è più recente (o se Internet non c'è)."""
    locale = None
    try:
        dati = json.loads((CARTELLA / "modelli.json").read_text(encoding="utf-8"))
        if _catalogo_valido(dati):
            locale = dati
    except Exception:
        pass
    if "UTENTE" not in URL_CATALOGO:
        try:
            with urllib.request.urlopen(URL_CATALOGO, timeout=6) as r:
                dati = json.load(r)
            if _catalogo_valido(dati) and (not locale or str(dati.get("aggiornato", "")) >= str(locale.get("aggiornato", ""))):
                return dati["appunti"], dati.get("aggiornato", "?"), True
        except Exception:
            pass
    if locale:
        return locale["appunti"], locale.get("aggiornato", "?"), False
    raise SystemExit("Elenco dei modelli (modelli.json) mancante o danneggiato.")


MODELLI, DATA_CATALOGO, CATALOGO_ONLINE = carica_catalogo()


def fonte_catalogo() -> str:
    if LINGUA == "en":
        return f"list updated on {DATA_CATALOGO} " + ("(downloaded now)" if CATALOGO_ONLINE else "(local copy)")
    return (f"elenco aggiornato al {DATA_CATALOGO} (scaricato ora)" if CATALOGO_ONLINE
            else f"elenco del {DATA_CATALOGO} (copia locale)")


FONTE_CATALOGO = fonte_catalogo()  # per compatibilità (testo in italiano)


# --------------------------------------------------------------------------- #
# Rilevamento hardware
# --------------------------------------------------------------------------- #
def _sysctl(chiave: str) -> str:
    """Mac: un valore di sistema (es. hw.memsize), oppure "" se non si legge."""
    try:
        return subprocess.run(["sysctl", "-n", chiave], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


# Mac con chip Apple (M1, M2...): memoria unificata, Ollama usa la GPU del chip (Metal)
APPLE_SILICON = MAC and _sysctl("hw.optional.arm64") == "1"


def ram_gb() -> float:
    if MAC:
        try:
            return int(_sysctl("hw.memsize")) / 2**30
        except ValueError:
            pass
    if os.name == "nt":
        class MEM(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MEM()
        m.dwLength = ctypes.sizeof(MEM)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullTotalPhys / 2**30
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30


def gpu_nvidia():
    """(nome, VRAM GB) della GPU NVIDIA più grande, oppure None."""
    if MAC:
        return None  # i Mac non hanno schede NVIDIA (CUDA)
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10, creationflags=NO_WINDOW)
        gpu = [(n.strip(), int(mb) / 1024) for n, mb in
               (l.rsplit(",", 1) for l in r.stdout.strip().splitlines() if "," in l)]
        return max(gpu, key=lambda g: g[1]) if gpu else None
    except Exception:
        return None


def gpu_apple(ram=None):
    """Mac con chip Apple: (nome, GB di memoria che la GPU può usare), oppure None.
    La memoria è unificata: Metal lascia alla GPU circa 2/3 della RAM (3/4 oltre i 36 GB)."""
    if not APPLE_SILICON:
        return None
    ram = ram if ram is not None else ram_gb()
    return f"{nome_chip_mac() or 'Apple'} (GPU integrata)", ram * (0.75 if ram > 36 else 0.67)


def banda_apple_gbs(chip: str) -> float:
    """Velocità approssimata della memoria (GB/s) dei chip Apple: decide quanto scrive Ollama."""
    c = chip.lower()
    if "ultra" in c:
        return 800
    if "max" in c:
        return 400
    if "pro" in c:
        return 200
    if "m1" in c:
        return 68
    return 110  # M2, M3, M4... base


def schede_video() -> str:
    if MAC:
        return nome_chip_mac() or "Mac"
    if os.name != "nt":
        return ""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-CimInstance Win32_VideoController).Name -join ' + '"],
                           capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW)
        return r.stdout.strip()
    except Exception:
        return ""


def nome_cpu() -> str:
    if MAC:
        nome = nome_chip_mac()
        if nome:
            return nome
    if os.name == "nt":
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        except Exception:
            pass
    return platform.processor() or "sconosciuto"


def spazio_libero_gb() -> float:
    cartella = os.environ.get("OLLAMA_MODELS") or str(Path.home())
    try:
        return shutil.disk_usage(cartella).free / 2**30
    except Exception:
        return 999


# --------------------------------------------------------------------------- #
# Valutazione
# --------------------------------------------------------------------------- #
SOGLIA_CONSIGLIO = 25  # minuti per 1 ora di lezione oltre i quali si consiglia un modello più veloce
LIMITE_MINUTI = 45  # dopo la misura reale: oltre questo tempo si propone un modello più leggero


# Mac con chip Apple: velocità della memoria, da cui dipende quanto scrive Ollama sulla GPU del chip
BANDA_APPLE = banda_apple_gbs(nome_chip_mac()) if APPLE_SILICON else 0


def valuta(m, ram, vram, thread, libero):
    """Restituisce (adatto, velocità_testo, minuti_per_ora_di_lezione).
    Sui Mac con chip Apple "vram" è la parte della RAM che la GPU può usare (memoria unificata)."""
    serve = m["gb"] + EXTRA_CONTESTO
    en = LINGUA == "en"
    if m["gb"] + 2 > libero:
        return False, "not enough disk space" if en else "spazio su disco insufficiente", None
    riserva = max(2.5, min(4.5, ram * 0.28))  # RAM da lasciare a Windows e ai programmi aperti
    # memoria unificata (Mac Apple): la "VRAM" è già dentro la RAM, non si somma
    memoria = max(ram - riserva, 0) if APPLE_SILICON else vram + max(ram - riserva, 0)
    if serve > memoria:
        return False, "not enough RAM" if en else "RAM insufficiente", None
    su_gpu = min(1.0, vram / serve) if vram else 0.0
    # stima approssimata dei token al secondo (tarata su un Ryzen 5 / DDR4: ~5 token/s con 5 GB)
    gb_attivi = m["gb"] * m["attivi"] / m["totali"]
    cpu_tps = 22 / max(gb_attivi, 1) * min(1.0, thread / 12) ** 0.5
    # GPU NVIDIA: ~220 GB/s utili; chip Apple: circa 2/3 della velocità della sua memoria
    gpu_tps = (BANDA_APPLE * 0.65 if APPLE_SILICON else 220) / max(gb_attivi, 1)
    tps = 1 / ((1 - su_gpu) / cpu_tps + su_gpu / gpu_tps)
    minuti = stima_minuti(tps, tps * 10)  # la lettura è circa 10 volte più veloce della scrittura
    scheda = ("the Apple chip's GPU" if en else "GPU del chip Apple") if APPLE_SILICON else \
             ("the graphics card" if en else "scheda video")
    if en:
        if su_gpu >= 0.99:
            vel = f"fast (all on {scheda})"
        elif su_gpu > 0:
            vel = f"{'medium' if minuti <= 25 else 'slow'} ({su_gpu:.0%} on {scheda})"
        else:
            vel = "slow (processor only)" if minuti > 25 else "medium (processor only)"
    elif su_gpu >= 0.99:
        vel = f"veloce (tutto sulla {scheda})"
    elif su_gpu > 0:
        vel = f"{'media' if minuti <= 25 else 'lenta'} ({su_gpu:.0%} sulla {scheda})"
    else:
        vel = "lenta (solo processore)" if minuti > 25 else "media (solo processore)"
    return True, vel, minuti


def consiglia(ram, vram, thread, libero):
    righe = [(m, *valuta(m, ram, vram, thread, libero)) for m in MODELLI]
    # il migliore che entra e fa gli appunti di 1 ora di lezione in non più di ~25 minuti
    # (oltre, conviene il successivo: qualità di poco inferiore, tempi molto più brevi)
    adatti = [r for r in righe if r[1]]
    scelto = next((r for r in adatti if r[3] <= SOGLIA_CONSIGLIO), adatti[-1] if adatti else None)
    return righe, (scelto[0] if scelto else None)


# Schede NVIDIA (serie 30, 40 e 50) per quantità di memoria video: servono a dire quale scheda
# farebbe girare un modello tutto in VRAM, cioè veloce.
SCHEDE_RTX = [
    (8,  "RTX 3060 Ti / 3070, 4060, 5060"),
    (12, "RTX 3060 12 GB, 4070, 5070"),
    (16, "RTX 4060 Ti 16 GB, 4070 Ti Super / 4080, 5060 Ti 16 GB, 5070 Ti / 5080"),
    (24, "RTX 3090, 4090"),
    (32, "RTX 5090"),
]


def scheda_consigliata(m):
    """(GB di VRAM, schede RTX) con cui il modello sta tutto sulla scheda video, oppure None."""
    if MAC:
        return None  # sui Mac non si montano schede NVIDIA
    serve = m["gb"] + EXTRA_CONTESTO
    return next(((gb, nomi) for gb, nomi in SCHEDE_RTX if gb >= serve), None)


def consiglia_accurato(righe, scelto):
    """Il modello più sofisticato del consigliato che il PC regge ancora: appunti migliori, ma più lenti
    (al massimo LIMITE_MINUTI per 1 ora di lezione). None se non ce n'è uno."""
    if not scelto:
        return None
    for m, ok, _, minuti in righe:  # l'elenco va dal migliore al più leggero
        if m is scelto:
            return None
        if ok and minuti <= LIMITE_MINUTI:
            return m
    return None


# --------------------------------------------------------------------------- #
# Ollama
# --------------------------------------------------------------------------- #
def ollama_attivo() -> bool:
    try:
        urllib.request.urlopen(f"{HOST}/api/tags", timeout=3)
        return True
    except Exception:
        return False


def modelli_installati() -> list:
    """Modelli già presenti in Ollama (senza installare nulla). Avvia Ollama se è installato ma spento."""
    exe = trova_ollama()
    if not exe:
        return []
    if not ollama_attivo():
        subprocess.Popen([exe, "serve"], creationflags=NO_WINDOW,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(20):
            time.sleep(1)
            if ollama_attivo():
                break
    try:
        with urllib.request.urlopen(f"{HOST}/api/tags", timeout=10) as r:
            nomi = [m["name"] for m in json.load(r).get("models", [])]
    except Exception:
        return []
    return nomi + [n[: -len(":latest")] for n in nomi if n.endswith(":latest")]


def whisper_scaricato(nome) -> bool:
    try:
        from faster_whisper.utils import download_model
        download_model(nome, local_files_only=True)
        return True
    except Exception:
        return False


def prepara_ollama():
    exe = trova_ollama()
    if not exe and MAC:
        raise SystemExit("Ollama non è installato. Scaricalo da https://ollama.com/download (versione per Mac), "
                         "aprilo una volta e riprova.")
    if not exe:
        print("\nOllama non è installato: lo installo con winget...")
        subprocess.run(["winget", "install", "-e", "--id", "Ollama.Ollama",
                        "--accept-package-agreements", "--accept-source-agreements"])
        exe = trova_ollama()
        if not exe:
            raise SystemExit("Installazione di Ollama non riuscita. Scaricalo da https://ollama.com e riprova.")
    if not ollama_attivo():
        subprocess.Popen([exe, "serve"], creationflags=NO_WINDOW,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            time.sleep(1)
            if ollama_attivo():
                break
    return exe


TESTO_PROVA = (
    "Oggi parliamo della rivoluzione industriale e delle sue conseguenze economiche e sociali. "
    "Tra la fine del Settecento e l'inizio dell'Ottocento in Inghilterra si diffondono le macchine "
    "a vapore, che cambiano profondamente il modo di produrre. Il professore sottolinea che questo "
    "punto è importante per l'esame: la differenza tra manifattura e fabbrica. Nella fabbrica il "
    "lavoro viene diviso in fasi e il ritmo è dettato dalla macchina. Le città crescono rapidamente "
    "e nascono nuove classi sociali, la borghesia industriale e il proletariato urbano. "
)


def ragiona(tag) -> bool:
    try:
        req = urllib.request.Request(f"{HOST}/api/show", data=json.dumps({"model": tag}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return "thinking" in json.load(r).get("capabilities", [])
    except Exception:
        return False


def misura_velocita(tag):
    """Fa elaborare al modello un testo di prova simile a una lezione e misura la velocità
    reale su questo PC. Restituisce (token letti/s, token scritti/s)."""
    corpo = {
        "model": tag, "stream": False, "keep_alive": "1m",
        "prompt": "Trasforma questa parte di lezione in appunti puntati in italiano:\n\n" + TESTO_PROVA * 18,
        "options": {"num_ctx": 8192, "num_predict": 160, "temperature": 0.3},
    }
    if ragiona(tag):
        corpo["think"] = False
    req = urllib.request.Request(f"{HOST}/api/generate", data=json.dumps(corpo).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.load(r)
    lettura = d.get("prompt_eval_count", 0) / max(d.get("prompt_eval_duration", 1) / 1e9, 1e-3)
    scrittura = d.get("eval_count", 0) / max(d.get("eval_duration", 1) / 1e9, 1e-3)
    return lettura, scrittura


def leggi_cfg() -> dict:
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def salva_modello(tag, lettura=None, scrittura=None):
    cfg = leggi_cfg()
    cfg["ollama_modello"] = tag
    if lettura and scrittura:
        cfg["velocita"] = {"modello": tag, "lettura": round(lettura, 1), "scrittura": round(scrittura, 1)}
    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def installa_e_misura(exe, tag, righe, auto) -> str:
    """Scarica il modello, ne misura la velocità reale e, se è troppo lento,
    propone (e installa) il successivo più leggero. Restituisce il modello finale."""
    while True:
        if tag in modelli_installati():
            print(f"\n{tag} è già installato: non lo riscarico.")
            vel = leggi_cfg().get("velocita") or {}
            if vel.get("modello") == tag:
                print(f"Velocità già misurata: ~{stima_minuti(vel['scrittura'], vel['lettura']):.0f} min "
                      f"per ora di lezione.")
                salva_modello(tag)
                return tag
        else:
            print(f"\nScarico {tag} (può richiedere un po', dipende dalla connessione)...\n")
            if subprocess.run([exe, "pull", tag]).returncode != 0:
                raise SystemExit(f"\nDownload di {tag} non riuscito. Controlla la connessione e riprova.")
        print(f"\nMisuro la velocità reale di {tag} su questo PC (circa 1-3 minuti)...")
        try:
            lettura, scrittura = misura_velocita(tag)
        except Exception as e:
            print(f"  Misura non riuscita ({e}): tengo {tag}.")
            salva_modello(tag)
            return tag
        minuti = stima_minuti(scrittura, lettura)
        print(f"  Lettura {lettura:.0f} token/s, scrittura {scrittura:.1f} token/s")
        print(f"  => appunti di 1 ora di lezione in circa {minuti:.0f} min"
              f" (con 1 revisione ~{stima_minuti(scrittura, lettura, 1):.0f} min,"
              f" con 2 ~{stima_minuti(scrittura, lettura, 2):.0f} min)")
        salva_modello(tag, lettura, scrittura)

        idx = next(i for i, r in enumerate(righe) if r[0]["tag"] == tag)
        piu_leggero = next((r[0] for r in righe[idx + 1:] if r[1]), None)
        if minuti <= LIMITE_MINUTI or not piu_leggero:
            return tag
        print(f"\n{tag} su questo PC è più lento del previsto (oltre {LIMITE_MINUTI} min per ora di lezione).")
        print(f"Un modello più leggero, {piu_leggero['tag']} ({piu_leggero['gb']} GB), fa appunti un po' meno"
              f" accurati ma in molto meno tempo.")
        if auto or input(f"Tengo {tag} (Invio) o passo a {piu_leggero['tag']} (scrivi L)? ").strip().lower() != "l":
            return tag
        if input(f"Rimuovo {tag} per liberare {righe[idx][0]['gb']} GB? (S/n) ").strip().lower() not in ("n", "no"):
            subprocess.run([exe, "rm", tag])
        tag = piu_leggero["tag"]


# --------------------------------------------------------------------------- #
# Trascrizione: quale modello Whisper
# --------------------------------------------------------------------------- #
# minuti per 1 ora di audio: su CPU (tarati su 12 thread) e su GPU NVIDIA
WHISPER = [
    {"qualita": "massima", "nome": "large-v3",       "gb": 3.1, "precisione": "la migliore",
     "precisione_en": "the best", "cpu": 100, "gpu": 8, "vram": 4},
    {"qualita": "precisa", "nome": "large-v3-turbo", "gb": 1.6, "precisione": "quasi uguale",
     "precisione_en": "almost the same", "cpu": 25, "gpu": 4, "vram": 3},
    {"qualita": "veloce",  "nome": "small",          "gb": 0.5, "precisione": "più errori",
     "precisione_en": "more mistakes", "cpu": 10, "gpu": 2, "vram": 2},
]


def consiglia_whisper(ram, vram, thread):
    """Restituisce [(modello, minuti per ora di audio, usa_gpu)] e il consigliato."""
    if MAC:
        vram = 0  # sul Mac Whisper (faster-whisper) usa sempre il processore: niente CUDA
    fattore = (12 / max(thread, 2)) ** 0.8
    righe = []
    for w in WHISPER:
        gpu = vram >= w["vram"]
        righe.append((w, w["gpu"] if gpu else w["cpu"] * fattore, gpu))
    if vram >= 4:
        scelto = WHISPER[0]          # con una NVIDIA anche il modello più grande è veloce
    elif thread <= 4 or ram < 8:
        scelto = WHISPER[2]          # PC modesto: meglio il modello piccolo
    else:
        scelto = WHISPER[1]          # il miglior compromesso senza scheda video
    return righe, scelto


def scegli_whisper(hw, auto) -> int:
    ram, vram, thread, _, _ = hw
    righe, scelto = consiglia_whisper(ram, vram, thread)
    scaricati = {w["nome"] for w in WHISPER if whisper_scaricato(w["nome"])}
    attuale = next((w for w in WHISPER if w["qualita"] == leggi_cfg().get("qualita")), None)
    print("\n  N  Qualità   Modello          Download  Precisione     1 ora di audio")
    for i, (w, minuti, gpu) in enumerate(righe, 1):
        segno = "  <-- CONSIGLIATO" if w is scelto else ""
        gia = "  [già scaricato]" if w["nome"] in scaricati else ""
        dove = "GPU" if gpu else "CPU"
        print(f"  {i}  {NOMI_QUALITA.get(w['qualita'], w['qualita']):<8}  {w['nome']:<15}  {w['gb']:>4.1f} GB   {w['precisione']:<13}  "
              f"~{minuti:.0f} min ({dove}){gia}{segno}")
    print("\n  (stime indicative; la qualità si può cambiare in qualsiasi momento nell'app)")

    # se è già installato un modello in uso, di default lo si tiene
    w = attuale if attuale and attuale["nome"] in scaricati else scelto
    if w is attuale:
        print(f"\nGià installato e in uso: {w['nome']}.")
    if not auto:
        azione = "tieni" if w is attuale else "usa"
        r = input(f"Invio = {azione} {w['nome']}, oppure scrivi un numero per cambiare: ").strip()
        if r.isdigit() and 1 <= int(r) <= len(righe):
            w = righe[int(r) - 1][0]
    cfg = leggi_cfg()
    cfg["qualita"] = w["qualita"]
    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    if w["nome"] in scaricati:
        print(f"{w['nome']} è già scaricato: niente da fare.")
    else:
        print(f"\nScarico il modello di trascrizione {w['nome']} ({w['gb']} GB, una volta sola)...")
        from faster_whisper import WhisperModel
        WhisperModel(w["nome"], device="cpu", compute_type="int8")
    print(f"Fatto: la trascrizione userà {w['nome']}.")
    return 0


def analizza():
    print("Analizzo il PC...")
    ram, nv = ram_gb(), gpu_nvidia()
    apple = gpu_apple(ram)
    vram = nv[1] if nv else (apple[1] if apple else 0.0)
    thread = os.cpu_count() or 4
    libero = spazio_libero_gb()
    print(f"  RAM:           {ram:.0f} GB")
    print(f"  Processore:    {nome_cpu()} ({thread} thread)")
    if apple:
        print(f"  Scheda video:  {apple[0]} - memoria unificata: Ollama può usarne ~{vram:.0f} GB")
    elif nv:
        print(f"  Scheda video:  {nv[0]} ({vram:.0f} GB VRAM) - verrà usata")
    else:
        sv = schede_video()
        print(f"  Scheda video:  {sv or 'non rilevata'} - nessuna VRAM NVIDIA: si usa la CPU")
    print(f"  Spazio libero: {libero:.0f} GB")
    return ram, vram, thread, libero, nv


# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--whisper", action="store_true", help="scegli e scarica il modello di trascrizione")
    ap.add_argument("--auto", action="store_true", help="installa il consigliato senza chiedere")
    ap.add_argument("--solo-consiglio", action="store_true", help="mostra il consiglio e basta")
    ap.add_argument("--pausa", action="store_true", help="aspetta Invio prima di chiudere")
    ap.add_argument("--misura", metavar="MODELLO", help="misura soltanto la velocità di un modello già installato")
    ap.add_argument("--stato-offline", action="store_true",
                    help="esce con 0 (e stampa il modello) se gli appunti offline sono già installati")
    a = ap.parse_args()

    if a.stato_offline:
        in_uso = leggi_cfg().get("ollama_modello")
        installati = modelli_installati()
        if in_uso and in_uso in installati:
            print(in_uso)
            return 0
        return 1

    if a.misura:
        prepara_ollama()
        print(f"Misuro {a.misura}...")
        lettura, scrittura = misura_velocita(a.misura)
        print(f"Lettura {lettura:.0f} token/s, scrittura {scrittura:.1f} token/s")
        for c in range(4):
            print(f"  1 ora di lezione con {c} revisioni: ~{stima_minuti(scrittura, lettura, c):.0f} min")
        if leggi_cfg().get("ollama_modello") == a.misura:
            salva_modello(a.misura, lettura, scrittura)
        return 0

    if a.whisper:
        print("\n=== Modello per la trascrizione ===\n")
        hw = analizza()
        if a.solo_consiglio:
            righe, scelto = consiglia_whisper(hw[0], hw[1], hw[2])
            print(f"\nConsigliato: {scelto['nome']}")
            return 0
        return scegli_whisper(hw, a.auto)

    print("\n=== Modello per gli appunti offline ===\n")
    ram, vram, thread, libero, nv = analizza()

    righe, scelto = consiglia(ram, vram, thread, libero)
    installati = modelli_installati()
    in_uso = leggi_cfg().get("ollama_modello")
    if trova_ollama():
        nomi = [n for n in installati if ":" in n]  # senza i doppioni senza ":latest"
        print(f"\n  Ollama: già installato" + (f" - modelli presenti: {', '.join(nomi)}" if nomi else ""))
    print("\n  N  Modello        Download  Appunti      Su questo PC              1 ora di lezione")
    for i, (m, ok, vel, minuti) in enumerate(righe, 1):
        stima = f"~{minuti:.0f} min" if ok else "-"
        segno = "  <-- CONSIGLIATO" if m is scelto else ""
        gia = " [installato]" if m["tag"] in installati else ""
        print(f"  {i}  {m['tag']:<13} {m['gb']:>5.1f} GB  {m['qualita']:<11}  {vel:<25} {stima:<8}{gia}{segno}")
    print("\n  (i tempi sono stime indicative: dipendono molto dal PC)")

    if a.solo_consiglio:
        return 0
    if in_uso and in_uso in installati:
        print(f"\nGli appunti offline sono già installati e usano {in_uso}.")
        if a.auto or input("Invio = tienilo, oppure scrivi C per cambiare modello: ").strip().lower() != "c":
            print(f"Ok, tengo {in_uso}.")
            return 0
    if not scelto:
        print("\nQuesto PC non ha abbastanza memoria o spazio per un modello locale adatto.")
        print("Puoi comunque trascrivere e caricare il file .md nella chat di Gemini.")
        return 1

    tag = scelto["tag"]
    if not a.auto:
        r = input(f"\nInvio = installa {tag}, oppure scrivi un numero (0 = annulla): ").strip()
        if r == "0":
            print("Nessun modello installato.")
            return 0
        if r.isdigit() and 1 <= int(r) <= len(righe):
            m, ok, vel, _ = righe[int(r) - 1]
            if not ok and input(f"{m['tag']}: {vel}. Installarlo comunque? (s/N) ").strip().lower() != "s":
                return 0
            tag = m["tag"]

    exe = prepara_ollama()
    tag = installa_e_misura(exe, tag, righe, a.auto)
    print(f"\nFatto: gli appunti offline useranno {tag}.")
    return 0


if __name__ == "__main__":
    try:
        codice = main()
    except KeyboardInterrupt:
        codice = 130
    except SystemExit as e:
        print(e)
        codice = 1
    if "--pausa" in sys.argv:
        input("\nPremi Invio per chiudere questa finestra...")
    sys.exit(codice)
