"""
Sbobina - procedura guidata di installazione (tutta in finestre).

Analizza il PC, fa scegliere il modello di trascrizione e (facoltativo) quello per gli
appunti offline, li scarica con una barra di avanzamento, misura la velocità reale e
crea il collegamento sul desktop. Rileva ciò che è già installato e non lo riscarica.

  pythonw installa_gui.py            # installazione completa (la avvia Installa.bat)
  pythonw installa_gui.py --appunti  # solo il modello per gli appunti (dal pulsante dell'app)
  pythonw installa_gui.py --lingua en  # in inglese (la lingua scelta resta salvata in config.json)
"""
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
if sys.stdout is None or sys.stderr is None:  # pythonw: niente console
    _log = open(CARTELLA / "installazione.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

import tkinter as tk
from tkinter import messagebox, ttk

sys.path.insert(0, str(CARTELLA))


def _whisper_gia_nel_pc() -> bool:
    """True se sul PC ci sono già modelli Whisper nella cartella standard (non li si riscarica)."""
    hub = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub"
    try:
        return any("faster-whisper" in p.name for p in hub.iterdir())
    except OSError:
        return False


if not _whisper_gia_nel_pc():
    (CARTELLA / "modelli").mkdir(exist_ok=True)  # i modelli Whisper vanno nella cartella di Sbobina

import scegli_modello as sm  # importa anche motore (che imposta la cartella dei modelli)
import motore
from motore import MAC, stima_minuti, trova_ollama

SOLO_APPUNTI = "--appunti" in sys.argv


def _lingua_scelta() -> str:
    """Lingua dell'installazione: --lingua it|en (da Installa.bat), altrimenti quella salvata."""
    if "--lingua" in sys.argv:
        i = sys.argv.index("--lingua")
        if i + 1 < len(sys.argv) and sys.argv[i + 1] in ("it", "en"):
            return sys.argv[i + 1]
    lingua = sm.leggi_cfg().get("lingua")
    return lingua if lingua in ("it", "en") else "it"


LINGUA = _lingua_scelta()
EN = LINGUA == "en"
sm.LINGUA = LINGUA


def T(it: str, en: str) -> str:
    """Il testo nella lingua scelta."""
    return en if EN else it


NOMI_QUALITA = motore.NOMI_QUALITA_EN if EN else motore.NOMI_QUALITA
INFO_WHISPER = motore.INFO_WHISPER_EN if EN else motore.INFO_WHISPER
LIMITI_TRASCRIZIONE = motore.LIMITI_TRASCRIZIONE_EN if EN else motore.LIMITI_TRASCRIZIONE
LIMITI_APPUNTI = motore.LIMITI_APPUNTI_EN if EN else motore.LIMITI_APPUNTI
INFO_SCONOSCIUTO = motore.INFO_SCONOSCIUTO_EN if EN else motore.INFO_SCONOSCIUTO


def info_appunti(tag):
    return motore.info_appunti(tag, sm.MODELLI, LINGUA)


def campo(m, chiave):
    """Un campo del catalogo nella lingua scelta (es. "nota" -> "nota_en"), se tradotto."""
    return (m.get(chiave + "_en") if EN else None) or m.get(chiave)


BLU = "#1a4f8b"
GRIGIO = "#666"
VERDE = "#1f8a4c"
NESSUNO, ATTUALE = "__nessuno__", "__attuale__"
URL_OLLAMA = "https://ollama.com/download/OllamaSetup.exe"
URL_OLLAMA_MAC = "https://ollama.com/download/Ollama-darwin.zip"  # contiene Ollama.app


def python_finestra() -> Path:
    """Il Python privato con cui aprire le finestre di Sbobina (pythonw su Windows: niente console)."""
    if MAC:
        py = CARTELLA / ".venv" / "bin" / "python"
        return py if py.exists() else Path(sys.executable)
    pyw = CARTELLA / ".venv" / "Scripts" / "pythonw.exe"
    if not pyw.exists():
        pyw = Path(sys.executable).with_name("pythonw.exe")
    return pyw


def dimensione(cartella: Path) -> int:
    tot = 0
    for radice, _, file in os.walk(cartella):
        for f in file:
            try:
                tot += os.path.getsize(os.path.join(radice, f))
            except OSError:
                pass
    return tot


def altri_modelli_installati() -> list:
    """Modelli già presenti in Ollama, anche fuori dal catalogo di Sbobina (es. quelli usati da
    altri programmi): [(nome, GB, capacità)]. Esclude quelli che non generano testo (embedding)."""
    try:
        with urllib.request.urlopen(f"{sm.HOST}/api/tags", timeout=10) as r:
            modelli = json.load(r).get("models", [])
    except Exception:
        return []
    out = []
    for m in modelli:
        try:
            req = urllib.request.Request(f"{sm.HOST}/api/show", data=json.dumps({"model": m["name"]}).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                capacita = json.load(r).get("capabilities", [])
        except Exception:
            capacita = []
        if capacita and "completion" not in capacita:
            continue
        out.append((m["name"], m.get("size", 0) / 1e9, capacita))
    return out


class Procedura:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.hw = None
        self.lavoro = None
        cfg = sm.leggi_cfg()
        if cfg.get("lingua") != LINGUA:  # la lingua scelta vale anche per le prossime volte
            cfg["lingua"] = LINGUA
            sm.CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        root.title(T("Installazione di Sbobina", "Sbobina setup"))
        root.geometry("740x700")
        root.minsize(640, 520)
        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass
        st = ttk.Style()
        st.configure("Titolo.TLabel", font=("Segoe UI", 15, "bold"), foreground=BLU)
        st.configure("Sotto.TLabel", foreground=GRIGIO)
        st.configure("Voce.TRadiobutton", font=("Segoe UI", 10, "bold"))

        # intestazione con icona
        testa = ttk.Frame(root)
        testa.pack(fill="x", padx=18, pady=(14, 4))
        try:
            self.img = tk.PhotoImage(file=str(CARTELLA / "risorse" / "icona.png")).subsample(8)
            ttk.Label(testa, image=self.img).pack(side="left", padx=(0, 12))
        except tk.TclError:
            pass
        col = ttk.Frame(testa)
        col.pack(side="left", fill="x")
        self.l_titolo = ttk.Label(col, style="Titolo.TLabel")
        self.l_titolo.pack(anchor="w")
        self.l_sotto = ttk.Label(col, style="Sotto.TLabel", wraplength=560, justify="left")
        self.l_sotto.pack(anchor="w")
        ttk.Separator(root).pack(fill="x", pady=(8, 0))

        self.esterno = ttk.Frame(root)
        self.esterno.pack(fill="both", expand=True, padx=(22, 6), pady=12)

        ttk.Separator(root).pack(fill="x")
        piede = ttk.Frame(root)
        piede.pack(fill="x", padx=18, pady=10)
        self.b_annulla = ttk.Button(piede, text=T("Annulla", "Cancel"), command=self.annulla)
        self.b_annulla.pack(side="left")
        from motore import AUTORE
        ttk.Label(piede, text=T(f"Sbobina · creato da {AUTORE}", f"Sbobina · made by {AUTORE}"),
                  foreground="#8a8a8a", font=("Segoe UI", 8)).pack(side="left", padx=14)
        self.b_avanti = ttk.Button(piede, text=T("Avanti >", "Next >"), command=lambda: self.azione_avanti())
        self.b_avanti.pack(side="right")
        self.b_indietro = ttk.Button(piede, text=T("< Indietro", "< Back"), command=lambda: self.azione_indietro())
        self.b_indietro.pack(side="right", padx=6)

        root.protocol("WM_DELETE_WINDOW", self.annulla)
        root.after(100, self._leggi_coda)
        self.pagina_analisi()

    # ------------------------------------------------------------------ utilità
    def nuova_pagina(self, titolo, sotto, avanti=None, indietro=None, avanti_ok=True):
        avanti = avanti or T("Avanti >", "Next >")
        for w in self.esterno.winfo_children():
            w.destroy()
        # area della pagina, scorrevole se il contenuto è più alto della finestra
        canvas = tk.Canvas(self.esterno, highlightthickness=0, borderwidth=0, background=self.root.cget("bg"))
        barra = ttk.Scrollbar(self.esterno, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=barra.set)
        self.corpo = ttk.Frame(canvas)
        finestra = canvas.create_window((0, 0), window=self.corpo, anchor="nw")
        canvas.pack(side="left", fill="both", expand=True)

        def adatta(_=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            serve = self.corpo.winfo_reqheight() > canvas.winfo_height() > 1
            if serve and not barra.winfo_ismapped():
                barra.pack(side="right", fill="y")
            elif not serve and barra.winfo_ismapped():
                barra.pack_forget()
                canvas.yview_moveto(0)

        self.corpo.bind("<Configure>", adatta)
        canvas.bind("<Configure>", lambda e: (canvas.itemconfigure(finestra, width=e.width), adatta()))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units")
                        if barra.winfo_ismapped() else None)
        self.l_titolo.configure(text=titolo)
        self.l_sotto.configure(text=sotto)
        self.b_avanti.configure(text=avanti, state="normal" if avanti_ok else "disabled")
        if indietro:
            self.b_indietro.configure(state="normal")
            self.b_indietro.pack(side="right", padx=6)
            self.azione_indietro = indietro
        else:
            self.b_indietro.pack_forget()

    def testo(self, padre, t, **kw):
        kw.setdefault("wraplength", 640)
        kw.setdefault("justify", "left")
        lab = ttk.Label(padre, text=t, **kw)
        lab.pack(anchor="w", pady=2)
        return lab

    def in_background(self, funzione, *args):
        def gira():
            try:
                funzione(*args)
            except Exception as e:
                traceback.print_exc()
                self.q.put(("errore", str(e)))
        self.lavoro = threading.Thread(target=gira, daemon=True)
        self.lavoro.start()

    def chiedi(self, titolo, domanda) -> bool:
        """Dal thread di lavoro: fa una domanda Sì/No nella finestra e aspetta la risposta."""
        evento, risposta = threading.Event(), []
        self.q.put(("chiedi", titolo, domanda, evento, risposta))
        evento.wait()
        return risposta[0]

    def stato(self, testo, frac=None):
        self.q.put(("stato", testo, frac))

    def _leggi_coda(self):
        try:
            while True:
                m = self.q.get_nowait()
                tipo = m[0]
                if tipo == "analisi":
                    self.hw = m[1]
                    self.mostra_analisi()
                elif tipo == "stato":
                    _, testo, frac = m
                    self.l_stato.configure(text=testo)
                    if frac is None:
                        if str(self.barra["mode"]) != "indeterminate":
                            self.barra.configure(mode="indeterminate")
                            self.barra.start(12)
                    else:
                        if str(self.barra["mode"]) != "determinate":
                            self.barra.stop()
                            self.barra.configure(mode="determinate")
                        self.barra["value"] = frac * 100
                elif tipo == "fatto":
                    self.lista.insert("end", "✔  " + m[1])
                    self.lista.see("end")
                elif tipo == "chiedi":
                    _, titolo, domanda, evento, risposta = m
                    risposta.append(messagebox.askyesno(titolo, domanda, parent=self.root))
                    evento.set()
                elif tipo == "finito":
                    self.pagina_fine(m[1])
                elif tipo == "errore":
                    self.barra.stop()
                    messagebox.showerror(T("Installazione non riuscita", "Setup failed"),
                                         f"{m[1]}\n\n" + T("Controlla la connessione a Internet e riprova.\n"
                                                           "Dettagli in installazione.log.",
                                                           "Check your Internet connection and try again.\n"
                                                           "Details in installazione.log."), parent=self.root)
                    self.pagina_appunti() if SOLO_APPUNTI else self.pagina_trascrizione()
        except queue.Empty:
            pass
        self.root.after(100, self._leggi_coda)

    def annulla(self):
        if self.lavoro and self.lavoro.is_alive():
            if not messagebox.askyesno(T("Annulla", "Cancel"),
                                       T("L'installazione è in corso. Vuoi davvero interromperla?\n"
                                         "Potrai riprenderla rilanciando l'installazione.",
                                         "Setup is in progress. Do you really want to stop it?\n"
                                         "You can resume it by running the setup again."), parent=self.root):
                return
        self.root.destroy()

    # ------------------------------------------------------------------ 1. analisi
    def pagina_analisi(self):
        self.nuova_pagina(T("Benvenuto in Sbobina", "Welcome to Sbobina"),
                          T("Sbobina trasforma le registrazioni delle lezioni in trascrizioni e appunti, "
                            "tutto sul tuo PC.",
                            "Sbobina turns lecture recordings into transcriptions and notes, "
                            "all on your PC."), avanti_ok=False)
        self.testo(self.corpo, T("Analizzo il PC per consigliarti i modelli più adatti...",
                                 "Checking your PC to recommend the best models for it..."))
        pb = ttk.Progressbar(self.corpo, mode="indeterminate")
        pb.pack(fill="x", pady=10)
        pb.start(12)
        self.azione_avanti = lambda: None
        self.in_background(self._analizza)

    def _analizza(self):
        ram, nv = sm.ram_gb(), sm.gpu_nvidia()
        apple = sm.gpu_apple(ram)  # Mac con chip Apple: la GPU usa parte della RAM (memoria unificata)
        hw = {
            "ram": ram, "nv": nv, "apple": apple, "thread": os.cpu_count() or 4,
            "vram": nv[1] if nv else (apple[1] if apple else 0.0),
            "libero": sm.spazio_libero_gb(), "cpu": sm.nome_cpu(),
            "schede": "" if nv else sm.schede_video(),
            "whisper_ok": {w["nome"] for w in sm.WHISPER if sm.whisper_scaricato(w["nome"])},
            "ollama": bool(trova_ollama()), "installati": sm.modelli_installati(), "cfg": sm.leggi_cfg(),
        }
        hw["altri"] = altri_modelli_installati() if hw["ollama"] else []
        self.q.put(("analisi", hw))

    def mostra_analisi(self):
        h = self.hw
        self.nuova_pagina(T("Il tuo PC", "Your PC"),
                          T("Ecco cosa ho trovato. In base a questo ti consiglio i modelli.",
                            "Here is what I found. I will recommend the models based on this."))
        g = ttk.Frame(self.corpo)
        g.pack(fill="x", pady=4)
        if h.get("apple"):
            video = (motore.nome_chip_mac() + " - "
                     + T(f"memoria unificata: per gli appunti la GPU del chip può usarne ~{h['vram']:.0f} GB",
                         f"unified memory: for the notes the chip's GPU can use ~{h['vram']:.0f} GB"))
        elif MAC:
            video = T("Mac Intel: si usa il processore", "Intel Mac: the processor is used")
        elif h["nv"]:
            video = f"{h['nv'][0]} ({h['vram']:.0f} GB) - " + T("verrà usata per andare più veloce",
                                                                 "it will be used to go faster")
        else:
            video = (f"{h['schede'] or T('non rilevata', 'not detected')} - "
                     + T("nessuna scheda NVIDIA: si usa il processore", "no NVIDIA card: the processor is used"))
        righe = [(T("Memoria (RAM)", "Memory (RAM)"), f"{h['ram']:.0f} GB"),
                 (T("Processore", "Processor"), f"{h['cpu']} ({h['thread']} " + T("thread)", "threads)")),
                 (T("Scheda video", "Graphics card"), video),
                 (T("Spazio libero", "Free space"), f"{h['libero']:.0f} GB")]
        for i, (k, v) in enumerate(righe):
            ttk.Label(g, text=k + ":", font=("Segoe UI", 10, "bold")).grid(row=i, column=0, sticky="nw", pady=3)
            ttk.Label(g, text=v, wraplength=470, justify="left").grid(row=i, column=1, sticky="w", padx=12, pady=3)
        gia = []
        if h["whisper_ok"]:
            gia.append(T("modello di trascrizione", "transcription model")
                       + " (" + ", ".join(sorted(h["whisper_ok"])) + ")")
        if h["ollama"]:
            gia.append(T("Ollama, per gli appunti offline", "Ollama, for offline notes"))
        if gia:
            ttk.Label(self.corpo, text=T("Già installato: ", "Already installed: ") + "; ".join(gia)
                      + T(". Non verrà riscaricato.", ". It will not be downloaded again."),
                      foreground=VERDE, wraplength=640).pack(anchor="w", pady=(14, 0))
        self.azione_avanti = self.pagina_appunti if SOLO_APPUNTI else self.pagina_trascrizione

    def _adatto_limiti(self, info):
        """Sotto un modello: in verde dove rende bene, in arancione i punti deboli."""
        if not info:
            return
        g = ttk.Frame(self.corpo)
        g.pack(anchor="w", fill="x", padx=(26, 0), pady=(2, 8))
        noto = info.get("noto", True)
        for n, (etichetta, colore, testo) in enumerate((
                (T("✔  Punti forti", "✔  Strengths"), VERDE if noto else "#777", info["adatto"]),
                (T("⚠  Limiti", "⚠  Limits"), "#b35c00", info["limiti"]))):
            ttk.Label(g, text=etichetta, foreground=colore, font=("Segoe UI", 9, "bold"), width=13
                      ).grid(row=n, column=0, sticky="nw", pady=1)
            ttk.Label(g, text=testo, foreground="#333" if noto or n else "#777", wraplength=520,
                      justify="left").grid(row=n, column=1, sticky="w", pady=1)

    # ------------------------------------------------------------------ 2. trascrizione
    def pagina_trascrizione(self):
        h = self.hw
        self.nuova_pagina(T("Modello per la trascrizione", "Transcription model"),
                          T("Trasforma l'audio in testo. Ho già selezionato quello consigliato per questo PC.",
                            "It turns audio into text. The one recommended for this PC is already selected."),
                          indietro=self.mostra_analisi)
        righe, scelto = sm.consiglia_whisper(h["ram"], h["vram"], h["thread"])
        attuale = next((w for w in sm.WHISPER if w["qualita"] == h["cfg"].get("qualita")), None)
        if not hasattr(self, "v_whisper"):
            pre = attuale if attuale and attuale["nome"] in h["whisper_ok"] else scelto
            self.v_whisper = tk.StringVar(value=pre["nome"])
        fattore = (12 / max(h["thread"], 2)) ** 0.8
        for w, minuti, gpu in righe:
            note = []
            if w is scelto:
                note.append(T("CONSIGLIATO", "RECOMMENDED"))
            if w["nome"] in h["whisper_ok"]:
                note.append(T("già scaricato", "already downloaded"))
            nome_q = NOMI_QUALITA.get(w["qualita"], w["qualita"])
            titolo = (T(f"Qualità {nome_q.lower()}", f"{nome_q} quality") + f"  ({w['nome']})"
                      + ("   ★ " + ", ".join(note) if note else ""))
            ttk.Radiobutton(self.corpo, text=titolo, value=w["nome"], variable=self.v_whisper,
                            style="Voce.TRadiobutton").pack(anchor="w", pady=(10, 0))
            if EN:
                dove = "with the graphics card" if gpu else "with the processor"
                dett = (f"Accuracy: {w.get('precisione_en', w['precisione'])} · {w['gb']} GB download · "
                        f"1 hour of audio in about {minuti:.0f} min {dove}")
            else:
                dove = "con la scheda video" if gpu else "con il processore"
                dett = (f"Precisione: {w['precisione']} · download {w['gb']} GB · "
                        f"1 ora di audio in circa {minuti:.0f} min {dove}")
            ttk.Label(self.corpo, foreground=GRIGIO, text=dett).pack(anchor="w", padx=24)
            self._adatto_limiti(INFO_WHISPER.get(w["nome"]))
        ttk.Label(self.corpo, foreground=GRIGIO, wraplength=640, justify="left",
                  text=T(f"\nℹ Vale per tutti i modelli: {LIMITI_TRASCRIZIONE}\n"
                         "I tempi sono indicativi. La qualità si può cambiare quando vuoi dall'app.",
                         f"\nℹ Applies to every model: {LIMITI_TRASCRIZIONE}\n"
                         "Times are approximate. You can change the quality whenever you like in the app.")
                  ).pack(anchor="w")
        self.azione_avanti = self.pagina_appunti

    # ------------------------------------------------------------------ 3. appunti
    def pagina_appunti(self):
        h = self.hw
        self.nuova_pagina(T("Appunti offline (facoltativi)", "Offline notes (optional)"),
                          T("Con un modello di intelligenza artificiale scaricato sul PC, Sbobina crea anche gli "
                            "appunti (sommario, concetti chiave, domande d'esame) senza Internet. Ti mostro solo "
                            "i modelli che questo PC regge.",
                            "With an AI model downloaded to your PC, Sbobina also writes the notes (summary, "
                            "key concepts, exam questions) without Internet. Only the models this PC can run "
                            "are available."),
                          indietro=self.mostra_analisi if SOLO_APPUNTI else self.pagina_trascrizione,
                          avanti=T("Installa", "Install"))
        righe, scelto = sm.consiglia(h["ram"], h["vram"], h["thread"], h["libero"])
        accurato = sm.consiglia_accurato(righe, scelto)
        in_uso = h["cfg"].get("ollama_modello")
        ha_attuale = bool(in_uso and in_uso in h["installati"])
        if not hasattr(self, "v_modello"):
            pre = ATTUALE if ha_attuale else (scelto["tag"] if scelto else NESSUNO)
            self.v_modello = tk.StringVar(value=pre)
        self.righe_appunti = righe

        if ha_attuale:
            ttk.Radiobutton(self.corpo, text=T(f"Tieni il modello già installato ({in_uso})",
                                               f"Keep the model already installed ({in_uso})"), value=ATTUALE,
                            variable=self.v_modello, style="Voce.TRadiobutton").pack(anchor="w", pady=(6, 0))
            self._adatto_limiti(info_appunti(in_uso))
        if accurato:
            m_acc = next(r for r in righe if r[0] is accurato)
            ttk.Label(self.corpo, foreground=BLU, wraplength=640, justify="left",
                      text=T(f"💡 Se vuoi appunti più accurati e puoi aspettare di più, questo PC regge anche "
                             f"{accurato['tag']} (circa {m_acc[3]:.0f} min per 1 ora di lezione invece di "
                             f"{next(r for r in righe if r[0] is scelto)[3]:.0f}).",
                             f"💡 If you want more accurate notes and can wait longer, this PC can also run "
                             f"{accurato['tag']} (about {m_acc[3]:.0f} min per hour of lecture instead of "
                             f"{next(r for r in righe if r[0] is scelto)[3]:.0f}).")
                      ).pack(anchor="w", pady=(6, 0))
        for m, ok, vel, minuti in righe:
            note = []
            if m is scelto:
                note.append(T("CONSIGLIATO", "RECOMMENDED"))
            if m is accurato:
                note.append(T("PIÙ ACCURATO, più lento", "MORE ACCURATE, slower"))
            if m["tag"] in h["installati"]:
                note.append(T("già installato", "already installed"))
            titolo = (f"{m['tag']}  - " + T(f"appunti {m['qualita']}", f"{campo(m, 'qualita')} notes")
                      + ("   ★ " + ", ".join(note) if note else ""))
            rb = ttk.Radiobutton(self.corpo, text=titolo, value=m["tag"], variable=self.v_modello,
                                 style="Voce.TRadiobutton")
            rb.pack(anchor="w", pady=(8, 0))
            if ok:
                dett = T(f"Download {m['gb']} GB · {vel} · 1 ora di lezione in circa {minuti:.0f} min",
                         f"{m['gb']} GB download · {vel} · 1 hour of lecture in about {minuti:.0f} min")
            else:
                dett = T(f"Non adatto a questo PC: {vel}", f"Not suitable for this PC: {vel}")
                rb.configure(state="disabled")
            nota = campo(m, "nota")
            if nota:
                dett += f"\n{nota[0].upper()}{nota[1:]}"
            ttk.Label(self.corpo, text=dett, foreground=GRIGIO, wraplength=600,
                      justify="left").pack(anchor="w", padx=24)
            rtx = sm.scheda_consigliata(m)
            if rtx and h["vram"] < rtx[0] - 0.5:  # con questa scheda il modello andrebbe tutto in VRAM
                ttk.Label(self.corpo, foreground="#5a4a9c", wraplength=600, justify="left",
                          text=T(f"🎮 Veloce con una NVIDIA da {rtx[0]} GB o più: {rtx[1]}",
                                 f"🎮 Fast with an NVIDIA card of {rtx[0]} GB or more: {rtx[1]}")
                          ).pack(anchor="w", padx=24)
            self._adatto_limiti(info_appunti(m["tag"]))

        # modelli già presenti nel PC ma fuori dal catalogo (es. usati da altri programmi)
        catalogo = {m["tag"] for m in sm.MODELLI} | {m["tag"] + ":latest" for m in sm.MODELLI}
        altri = [a for a in h["altri"] if a[0] not in catalogo and not (ha_attuale and a[0] in (in_uso, in_uso + ":latest"))]
        if altri:
            ttk.Label(self.corpo, text=T("Altri modelli già installati su questo PC (niente da scaricare):",
                                         "Other models already on this PC (nothing to download):"),
                      font=("Segoe UI", 10, "bold"), foreground=BLU).pack(anchor="w", pady=(14, 0))
            for nome, gb, capacita in altri:
                ttk.Radiobutton(self.corpo, text=nome, value=nome, variable=self.v_modello).pack(anchor="w", pady=(4, 0))
                nota = f"{gb:.1f} GB · " + T("la velocità viene misurata dopo la scelta",
                                             "its speed is measured after you choose it")
                if "coder" in nome.lower():
                    nota += T(" · specializzato nel codice: negli appunti in italiano rende meno",
                              " · specialised in code: weaker for lecture notes")
                elif "vision" in capacita and gb < 2.5:
                    nota += T(" · pensato per le immagini: poco adatto agli appunti",
                              " · made for images: not well suited to notes")
                ttk.Label(self.corpo, text=nota, foreground=GRIGIO).pack(anchor="w", padx=24)
                self._adatto_limiti(info_appunti(nome))
        ttk.Label(self.corpo, foreground=GRIGIO, wraplength=640, justify="left",
                  text=T("\nℹ Vale per tutti i modelli: ", "\nℹ Applies to every model: ") + LIMITI_APPUNTI
                  ).pack(anchor="w")
        ttk.Radiobutton(self.corpo, text=T("No, solo la trascrizione", "No, transcription only"), value=NESSUNO,
                        variable=self.v_modello, style="Voce.TRadiobutton").pack(anchor="w", pady=(12, 0))
        ttk.Label(self.corpo, foreground=GRIGIO, wraplength=620,
                  text=T("Il file della trascrizione (.md) potrai caricarlo tu nella chat di Gemini o ChatGPT.",
                         "You can upload the transcription file (.md) to a Gemini or ChatGPT chat yourself.")
                  ).pack(anchor="w", padx=24)
        if not h["ollama"]:
            ttk.Label(self.corpo, foreground=GRIGIO, wraplength=640,
                      text=T("\nPer gli appunti offline verrà installato anche Ollama, il programma che fa "
                             "funzionare il modello (circa 1 GB).",
                             "\nFor offline notes, Ollama will also be installed: the program that runs "
                             "the model (about 1 GB).")).pack(anchor="w")
        if not scelto:
            ttk.Label(self.corpo, foreground="#b35c00", wraplength=640,
                      text=T("\nQuesto PC non ha abbastanza memoria o spazio per un modello locale adatto.",
                             "\nThis PC does not have enough memory or disk space for a suitable local model.")
                      ).pack(anchor="w")
        ttk.Label(self.corpo, foreground=GRIGIO, wraplength=640,
                  text=T(f"\nModelli consigliati: {sm.fonte_catalogo()}. Tempi stimati: dopo il download "
                         f"la velocità viene misurata davvero.",
                         f"\nRecommended models: {sm.fonte_catalogo()}. Times are estimates: after the "
                         f"download the real speed is measured.")).pack(anchor="w")
        self.azione_avanti = self.pagina_installazione

    # ------------------------------------------------------------------ 4. installazione
    def pagina_installazione(self):
        self.nuova_pagina(T("Installazione in corso", "Installing"),
                          T("Scarico e preparo i modelli scelti. Può richiedere un po', dipende dalla connessione.",
                            "Downloading and preparing the chosen models. It can take a while, depending on "
                            "your connection."), avanti_ok=False)
        self.l_stato = ttk.Label(self.corpo, text=T("Inizio...", "Starting..."), wraplength=640)
        self.l_stato.pack(anchor="w")
        self.barra = ttk.Progressbar(self.corpo, mode="determinate", maximum=100)
        self.barra.pack(fill="x", pady=(8, 14))
        self.lista = tk.Listbox(self.corpo, height=10, borderwidth=0, highlightthickness=0,
                                font=("Segoe UI", 10), foreground="#333", background=self.root.cget("bg"))
        self.lista.pack(fill="both", expand=True)
        whisper = None if SOLO_APPUNTI else self.v_whisper.get()
        self.in_background(self._installa, whisper, self.v_modello.get())

    def _fatto(self, testo):
        self.q.put(("fatto", testo))
        print("OK:", testo, flush=True)

    def _installa(self, whisper, modello):
        riepilogo = {}
        if whisper:
            self._installa_whisper(whisper)
            riepilogo["whisper"] = whisper
        if modello == ATTUALE:
            riepilogo["appunti"] = self.hw["cfg"].get("ollama_modello")
            self._fatto(T(f"Appunti offline: tengo {riepilogo['appunti']}",
                          f"Offline notes: keeping {riepilogo['appunti']}"))
        elif modello != NESSUNO:
            riepilogo["appunti"] = self._installa_appunti(modello)
        if not SOLO_APPUNTI:
            if MAC:
                self.stato(T("Creo l'app Sbobina sulla Scrivania...", "Creating the Sbobina app on the Desktop..."))
                self._collegamento()
                self._fatto(T("App 'Sbobina' creata sulla Scrivania", "'Sbobina' app created on the Desktop"))
            else:
                self.stato(T("Creo il collegamento sul desktop...", "Creating the desktop shortcut..."))
                self._collegamento()
                self._fatto(T("Collegamento 'Sbobina' creato sul desktop", "'Sbobina' shortcut created on the desktop"))
        self.stato(T("Fatto!", "Done!"), 1.0)
        self.q.put(("finito", riepilogo))

    # --- Whisper --------------------------------------------------------------------
    def _installa_whisper(self, nome):
        w = next(x for x in sm.WHISPER if x["nome"] == nome)
        cfg = sm.leggi_cfg()
        cfg["qualita"] = w["qualita"]
        sm.CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        if nome in self.hw["whisper_ok"]:
            self._fatto(T(f"Modello di trascrizione {nome}: già scaricato",
                          f"Transcription model {nome}: already downloaded"))
            return
        from faster_whisper.utils import download_model
        cartella = Path(os.environ["HF_HOME"])
        cartella.mkdir(parents=True, exist_ok=True)
        inizio, atteso = dimensione(cartella), w["gb"] * 1e9
        fine = threading.Event()
        errore = []

        def scarica():
            try:
                download_model(nome)
            except Exception as e:
                errore.append(e)
            fine.set()

        threading.Thread(target=scarica, daemon=True).start()
        while not fine.wait(0.7):
            fatto = dimensione(cartella) - inizio
            self.stato(T(f"Scarico il modello di trascrizione {nome}: {fatto / 1e9:.1f} di ~{w['gb']} GB",
                         f"Downloading the transcription model {nome}: {fatto / 1e9:.1f} of ~{w['gb']} GB"),
                       min(fatto / atteso, 0.99))
        if errore:
            raise RuntimeError(T("Download del modello di trascrizione non riuscito: ",
                                 "Transcription model download failed: ") + str(errore[0]))
        self._fatto(T(f"Modello di trascrizione {nome} scaricato", f"Transcription model {nome} downloaded"))

    # --- Ollama e modello per gli appunti -------------------------------------------
    def _installa_ollama_mac(self):
        """Mac: scarica Ollama.app e la mette in Applicazioni (o in ~/Applicazioni se non si può)."""
        dest = Path(tempfile.gettempdir()) / "Ollama-darwin.zip"
        self.stato(T("Scarico Ollama...", "Downloading Ollama..."), 0)
        try:
            with urllib.request.urlopen(URL_OLLAMA_MAC, timeout=60) as r, open(dest, "wb") as f:
                tot, fatto = int(r.headers.get("Content-Length") or 0), 0
                while blocco := r.read(1 << 20):
                    f.write(blocco)
                    fatto += len(blocco)
                    if tot:
                        self.stato(T(f"Scarico Ollama: {fatto / 1e6:.0f} di {tot / 1e6:.0f} MB",
                                     f"Downloading Ollama: {fatto / 1e6:.0f} of {tot / 1e6:.0f} MB"), fatto / tot)
            self.stato(T("Installo Ollama...", "Installing Ollama..."))
            for app in (Path("/Applications"), Path.home() / "Applications"):
                try:
                    app.mkdir(exist_ok=True)
                    # ditto conserva permessi e firma dell'app (unzip di Python no)
                    if subprocess.run(["ditto", "-x", "-k", str(dest), str(app)]).returncode == 0 \
                            and (app / "Ollama.app").exists():
                        break
                except OSError as e:
                    print("Ollama non copiato in", app, e, flush=True)
        except Exception as e:
            print("Download di Ollama non riuscito:", e, flush=True)
        finally:
            dest.unlink(missing_ok=True)

    def _prepara_ollama(self):
        exe = trova_ollama()
        if exe:
            self._fatto(T("Ollama: già installato", "Ollama: already installed"))
        elif MAC:
            self._installa_ollama_mac()
            exe = trova_ollama()
            if not exe:
                raise RuntimeError(T("Installazione di Ollama non riuscita. Scaricalo da https://ollama.com/download "
                                     "(versione per Mac), aprilo una volta e poi rilancia l'installazione.",
                                     "Ollama could not be installed. Download it from https://ollama.com/download "
                                     "(Mac version), open it once and then run the setup again."))
            self._fatto(T("Ollama installato", "Ollama installed"))
        else:
            dest = Path(tempfile.gettempdir()) / "OllamaSetup.exe"
            self.stato(T("Scarico Ollama...", "Downloading Ollama..."), 0)
            try:
                with urllib.request.urlopen(URL_OLLAMA, timeout=60) as r, open(dest, "wb") as f:
                    tot, fatto = int(r.headers.get("Content-Length") or 0), 0
                    while blocco := r.read(1 << 20):
                        f.write(blocco)
                        fatto += len(blocco)
                        if tot:
                            self.stato(T(f"Scarico Ollama: {fatto / 1e6:.0f} di {tot / 1e6:.0f} MB",
                                         f"Downloading Ollama: {fatto / 1e6:.0f} of {tot / 1e6:.0f} MB"), fatto / tot)
                self.stato(T("Installo Ollama...", "Installing Ollama..."))
                subprocess.run([str(dest), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                               creationflags=sm.NO_WINDOW)
            except Exception as e:
                print("Installer di Ollama non riuscito, provo con winget:", e, flush=True)
                self.stato(T("Installo Ollama...", "Installing Ollama..."))
                subprocess.run(["winget", "install", "-e", "--id", "Ollama.Ollama", "--silent",
                                "--accept-package-agreements", "--accept-source-agreements"],
                               creationflags=sm.NO_WINDOW)
            finally:
                dest.unlink(missing_ok=True)
            exe = trova_ollama()
            if not exe:
                raise RuntimeError(T("Installazione di Ollama non riuscita. Puoi installarlo da https://ollama.com "
                                     "e poi rilanciare l'installazione.",
                                     "Ollama could not be installed. You can install it from https://ollama.com "
                                     "and then run the setup again."))
            self._fatto(T("Ollama installato", "Ollama installed"))
        if not sm.ollama_attivo():
            self.stato(T("Avvio Ollama...", "Starting Ollama..."))
            subprocess.Popen([exe, "serve"], creationflags=sm.NO_WINDOW,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(40):
                time.sleep(1)
                if sm.ollama_attivo():
                    break
            else:
                raise RuntimeError(T("Ollama non si avvia. Aprilo dalla cartella Applicazioni e rilancia "
                                     "l'installazione." if MAC else
                                     "Ollama non si avvia. Riavvia il PC e rilancia l'installazione.",
                                     "Ollama does not start. Open it from the Applications folder and run the "
                                     "setup again." if MAC else
                                     "Ollama does not start. Restart the PC and run the setup again."))
        return exe

    def _scarica_modello(self, tag, gb):
        req = urllib.request.Request(f"{sm.HOST}/api/pull", data=json.dumps({"model": tag}).encode(),
                                     headers={"Content-Type": "application/json"})
        parti = {}
        with urllib.request.urlopen(req, timeout=3600) as r:
            for riga in r:
                d = json.loads(riga or b"{}")
                if d.get("error"):
                    errore = d["error"]
                    if "newer version" in errore.lower() or "requires" in errore.lower():
                        errore += T(" (aggiorna Ollama da https://ollama.com e riprova)",
                                    " (update Ollama from https://ollama.com and try again)")
                    raise RuntimeError(T(f"Download di {tag} non riuscito: ", f"Download of {tag} failed: ") + errore)
                if d.get("total"):
                    parti[d.get("digest", "")] = (d.get("completed", 0), d["total"])
                    fatto = sum(c for c, _ in parti.values())
                    tot = max(sum(t for _, t in parti.values()), gb * 1e9)
                    self.stato(T(f"Scarico il modello per gli appunti {tag}: {fatto / 1e9:.1f} di ~{tot / 1e9:.1f} GB",
                                 f"Downloading the notes model {tag}: {fatto / 1e9:.1f} of ~{tot / 1e9:.1f} GB"),
                               fatto / tot)
                elif d.get("status") not in (None, "success"):
                    self.stato(f"{tag}: {d['status']}...")

    def _installa_appunti(self, tag):
        self._prepara_ollama()
        righe = self.righe_appunti
        gia = T("Modello per gli appunti {}: già installato", "Notes model {}: already installed")
        misuro = T("Misuro la velocità reale di {} su questo PC (1-3 minuti)...",
                   "Measuring the real speed of {} on this PC (1-3 minutes)...")
        misurata = T("Velocità misurata: appunti di 1 ora di lezione in circa {:.0f} min",
                     "Measured speed: notes for 1 hour of lecture in about {:.0f} min")
        if not any(r[0]["tag"] == tag for r in righe):  # modello già installato, fuori catalogo
            self._fatto(gia.format(tag))
            vel = sm.leggi_cfg().get("velocita") or {}
            if vel.get("modello") == tag:
                sm.salva_modello(tag)
                return tag
            self.stato(misuro.format(tag))
            try:
                lettura, scrittura = sm.misura_velocita(tag)
                sm.salva_modello(tag, lettura, scrittura)
                self._fatto(misurata.format(stima_minuti(scrittura, lettura)))
            except Exception as e:
                print("Misura non riuscita:", e, flush=True)
                sm.salva_modello(tag)
            return tag
        while True:
            m = next(r[0] for r in righe if r[0]["tag"] == tag)
            if tag in sm.modelli_installati():
                self._fatto(gia.format(tag))
                vel = sm.leggi_cfg().get("velocita") or {}
                if vel.get("modello") == tag:
                    sm.salva_modello(tag)
                    return tag
            else:
                self._scarica_modello(tag, m["gb"])
                self._fatto(T(f"Modello per gli appunti {tag} scaricato", f"Notes model {tag} downloaded"))
            self.stato(misuro.format(tag))
            try:
                lettura, scrittura = sm.misura_velocita(tag)
            except Exception as e:
                print("Misura non riuscita:", e, flush=True)
                sm.salva_modello(tag)
                return tag
            minuti = stima_minuti(scrittura, lettura)
            sm.salva_modello(tag, lettura, scrittura)
            self._fatto(misurata.format(minuti))
            idx = next(i for i, r in enumerate(righe) if r[0]["tag"] == tag)
            leggero = next((r[0] for r in righe[idx + 1:] if r[1]), None)
            if minuti <= sm.LIMITE_MINUTI or not leggero:
                return tag
            if not self.chiedi(T("Modello lento", "Slow model"),
                               T(f"Su questo PC {tag} impiega circa {minuti:.0f} minuti per gli appunti di 1 ora "
                                 f"di lezione.\n\nVuoi passare a {leggero['tag']} ({leggero['gb']} GB)? Fa appunti "
                                 f"un po' meno accurati ma in molto meno tempo.",
                                 f"On this PC {tag} takes about {minuti:.0f} minutes for the notes of 1 hour of "
                                 f"lecture.\n\nSwitch to {leggero['tag']} ({leggero['gb']} GB)? Its notes are a "
                                 f"little less accurate but take much less time.")):
                return tag
            if self.chiedi(T("Liberare spazio", "Free up space"),
                           T(f"Rimuovo {tag} per liberare {m['gb']} GB?", f"Remove {tag} to free {m['gb']} GB?")):
                subprocess.run([trova_ollama(), "rm", tag], creationflags=sm.NO_WINDOW)
            tag = leggero["tag"]

    # --- collegamento ------------------------------------------------------------------
    def _collegamento(self):
        if MAC:
            self._collegamento_mac()
            return

        def q(p):
            return "'" + str(p).replace("'", "''") + "'"
        pyw = CARTELLA / ".venv" / "Scripts" / "pythonw.exe"
        if not pyw.exists():
            pyw = Path(sys.executable).with_name("pythonw.exe")
        script = (
            "$d = [Environment]::GetFolderPath('Desktop'); "
            "$l = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Sbobina.lnk')); "
            f"$l.TargetPath = {q(pyw)}; "
            f"$l.Arguments = '\"' + {q(CARTELLA / 'app.py')} + '\"'; "
            f"$l.WorkingDirectory = {q(CARTELLA)}; "
            f"$l.IconLocation = {q(CARTELLA / 'risorse' / 'icona.ico')}; "
            "$l.Description = 'Sbobina - dalle lezioni agli appunti (di @ov.dimitri)'; $l.Save()"
        )
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, text=True, creationflags=sm.NO_WINDOW)
        if r.returncode != 0:
            print("Collegamento non creato:", r.stderr, flush=True)

    def _collegamento_mac(self):
        """Mac: crea sulla Scrivania una piccola app "Sbobina.app" che apre Sbobina con il Python privato.
        Creata qui (non scaricata), il Mac la apre senza gli avvisi di Gatekeeper."""
        import plistlib
        import shlex

        app = Path.home() / "Desktop" / "Sbobina.app"
        try:
            (app / "Contents" / "MacOS").mkdir(parents=True, exist_ok=True)
            (app / "Contents" / "Resources").mkdir(parents=True, exist_ok=True)
            avvio = app / "Contents" / "MacOS" / "Sbobina"
            avvio.write_text("#!/bin/bash\n"
                             f"cd {shlex.quote(str(CARTELLA))} || exit 1\n"
                             f"exec {shlex.quote(str(python_finestra()))} app.py \"$@\" >> app.log 2>&1\n", encoding="utf-8")
            avvio.chmod(0o755)
            icona = CARTELLA / "risorse" / "icona.png"
            if icona.exists():  # sips (incluso nel Mac) converte l'icona PNG nel formato delle app
                subprocess.run(["sips", "-s", "format", "icns", str(icona), "--out",
                                str(app / "Contents" / "Resources" / "icona.icns")], capture_output=True)
            with open(app / "Contents" / "Info.plist", "wb") as f:
                plistlib.dump({"CFBundleName": "Sbobina", "CFBundleDisplayName": "Sbobina",
                               "CFBundleIdentifier": "io.github.dima010101.sbobina",
                               "CFBundleExecutable": "Sbobina", "CFBundleIconFile": "icona",
                               "CFBundlePackageType": "APPL", "CFBundleVersion": "1.0",
                               "LSMinimumSystemVersion": "11.0", "NSHighResolutionCapable": True}, f)
            subprocess.run(["touch", str(app)])  # il Finder aggiorna l'icona
        except Exception as e:
            print("Collegamento non creato:", e, flush=True)

    # ------------------------------------------------------------------ 5. fine
    def pagina_fine(self, riepilogo):
        if SOLO_APPUNTI:
            sotto = T("Il modello per gli appunti offline è pronto.", "The offline notes model is ready.")
        else:
            sotto = T("Trascina un audio di una lezione nella finestra di Sbobina per iniziare.",
                      "Drag a lecture recording into the Sbobina window to start.")
        self.nuova_pagina(T("Sbobina è pronto!", "Sbobina is ready!"), sotto, avanti=T("Fine", "Finish"))
        self.b_annulla.pack_forget()
        if "whisper" in riepilogo:
            self.testo(self.corpo, T("✔  Trascrizione: ", "✔  Transcription: ") + riepilogo["whisper"])
        if riepilogo.get("appunti"):
            vel = sm.leggi_cfg().get("velocita") or {}
            extra = ""
            if vel.get("modello") == riepilogo["appunti"]:
                minuti = stima_minuti(vel["scrittura"], vel["lettura"])
                extra = T(f"  (1 ora di lezione in circa {minuti:.0f} min)",
                          f"  (1 hour of lecture in about {minuti:.0f} min)")
            self.testo(self.corpo, T("✔  Appunti offline: ", "✔  Offline notes: ") + riepilogo["appunti"] + extra)
        elif not SOLO_APPUNTI:
            self.testo(self.corpo, T("✖  Appunti offline: non installati (potrai aggiungerli dall'app, "
                                     "con il pulsante 'Scegli / installa modello...')",
                                     "✖  Offline notes: not installed (you can add them later from the app, "
                                     "with the 'Scegli / installa modello...' button)"))
        if not SOLO_APPUNTI:
            self.testo(self.corpo, T("✔  App 'Sbobina' sulla Scrivania", "✔  'Sbobina' app on the Desktop") if MAC
                       else T("✔  Collegamento 'Sbobina' sul desktop", "✔  'Sbobina' shortcut on the desktop"))
            if EN:
                self.testo(self.corpo, "ℹ  The Sbobina app itself is in Italian for now; transcription is set "
                                       "for Italian lectures.", foreground=GRIGIO)
            self.v_apri = tk.BooleanVar(value=True)
            ttk.Checkbutton(self.corpo, text=T("Apri Sbobina adesso", "Open Sbobina now"),
                            variable=self.v_apri).pack(anchor="w", pady=(18, 0))
        self.azione_avanti = self.chiudi

    def chiudi(self):
        if not SOLO_APPUNTI and self.v_apri.get():
            subprocess.Popen([str(python_finestra()), str(CARTELLA / "app.py")], cwd=str(CARTELLA))
        self.root.destroy()


def main():
    if sys.platform != "darwin":
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
            windll.shell32.SetCurrentProcessExplicitAppUserModelID("Sbobina.Installazione")
        except Exception:
            pass
    root = tk.Tk()
    try:
        if sys.platform == "darwin":
            root.tk.call("tk", "scaling", 4 / 3)  # testi grandi come su Windows (96 punti per pollice)
            root.iconphoto(True, tk.PhotoImage(file=str(CARTELLA / "risorse" / "icona.png")))
        else:
            root.iconbitmap(default=str(CARTELLA / "risorse" / "icona.ico"))
    except tk.TclError:
        pass
    Procedura(root)
    if sys.platform == "darwin":  # aperta dal Terminale: portala davanti
        root.after(300, lambda: (root.lift(), root.focus_force()))
    root.mainloop()


if __name__ == "__main__":
    main()
