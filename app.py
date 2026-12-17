"""Sbobina - finestra con drag & drop."""
import json
import os
import queue
import subprocess
import sys
import threading
import traceback
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
CONFIG = CARTELLA / "config.json"

# con pythonw.exe non c'è console: i messaggi tecnici finiscono in app.log
if sys.stdout is None or sys.stderr is None:
    _log = open(CARTELLA / "app.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND = True
except Exception:
    DND = False

import aggiorna
import avvio
import interfaccia as ui
import motore

AUDIO_EXT = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".opus", ".flac", ".wma", ".amr", ".3gp",
             ".mp4", ".mkv", ".mov", ".webm", ".mpeg", ".mpg", ".avi"}
TESTO_EXT = {".md", ".txt"}
GPU_SCELTE = {"Automatico": "auto", "Usa la GPU/VRAM": "si", "Solo CPU": "no"}
QUALITA = {"Minima (più veloce, più errori)": "veloce", "Media (consigliata)": "precisa",
           "Massima (più lenta, meno errori)": "massima"}
FORMATI = {"PDF (consigliato)": "pdf", "Markdown (.md, testo modificabile)": "md"}
DEFAULT_CFG = {"gpu": "auto", "qualita": "precisa", "cicli_revisione": 0,
               "ollama_modello": motore.OLLAMA_DEFAULT, "argomento": "", "formato": "pdf"}
CREATE_NEW_CONSOLE = 0x00000010


def carica_cfg() -> dict:
    cfg = dict(DEFAULT_CFG)
    try:
        cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


class GuiReporter(motore.Reporter):
    def __init__(self, q):
        super().__init__()
        self.q = q

    def log(self, msg):
        self.q.put(("log", msg))
        print(msg, flush=True)  # copia in app.log (o nella console)

    def progress(self, frac, testo=""):
        self.q.put(("prog", frac, testo))


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = carica_cfg()
        self.q = queue.Queue()
        self.rep = None
        self.lavoro = None
        self.ultimo_file = None
        self.offline_ok = None  # None = non ancora verificato

        root.title(f"Sbobina {aggiorna.versione_locale()} - dalle lezioni agli appunti")
        alt = min(920, root.winfo_screenheight() - 90)
        root.geometry(f"820x{alt}")
        root.minsize(700, 620)
        root.configure(bg=ui.BG)
        st = ttk.Style()
        try:
            st.theme_use("vista")
        except tk.TclError:
            pass
        st.configure("Card.TCheckbutton", background=ui.CARD, font=ui.FONT)

        # --- intestazione (con l'animazione d'apertura) -------------------------------
        self.intestazione = avvio.Intestazione(root, motore.AUTORE, aggiorna.versione_locale(), [
            ("ℹ  Modelli: punti forti e limiti", self.mostra_limiti),
            ("\U0001F4A1  Consigli", self.mostra_consigli)])
        tk.Frame(root, height=avvio.Intestazione.ALTEZZA, bg=ui.BG).pack(fill="x")  # spazio sotto l'intestazione
        tk.Label(root, text=f"Sbobina {aggiorna.versione_locale()}  ·  creato da {motore.AUTORE}",
                 bg=ui.BG, fg="#9aa1b2", font=("Segoe UI", 8)).pack(side="bottom", pady=(0, 6))

        # --- schede: 1. Trascrizione, 2. Appunti ---------------------------------------
        self.schede = ui.Schede(root, ["Trascrizione", "Appunti"], self.mostra_pagina)
        self.schede.pack(fill="x", padx=16, pady=(6, 0))
        self.contenitore = tk.Frame(root, bg=ui.BG)
        self.contenitore.pack(fill="x", padx=16, pady=(10, 0))
        self.contenitore.pack_propagate(False)
        self.pagine = [tk.Frame(self.contenitore, bg=ui.BG), tk.Frame(self.contenitore, bg=ui.BG)]
        self.pagina = 0
        root.bind("<Control-Key-1>", lambda e: self.schede.seleziona(0))
        root.bind("<Control-Key-2>", lambda e: self.schede.seleziona(1))

        # pagina 1: trascrizione
        p = self.pagine[0]
        c = self._scheda(p, "Trascrivi l'audio", "offline, sul tuo PC")
        self.zona_audio = self._zona(c, "Trascina qui gli audio delle lezioni",
                                     "oppure clicca per sceglierli  ·  anche più file insieme  ·  qualsiasi formato",
                                     "audio", self.scegli_audio, self.drop_su_audio)
        r = tk.Frame(c, bg=ui.CARD)
        r.pack(fill="x", pady=(10, 0))
        self._etichetta_campo(r, "Qualità").grid(row=0, column=0, sticky="w")
        self._etichetta_campo(r, "Materia e termini difficili").grid(row=0, column=1, sticky="w", padx=(14, 0))
        self.v_qualita = tk.StringVar(value=self._etichetta(QUALITA, self.cfg["qualita"]))
        ttk.Combobox(r, textvariable=self.v_qualita, values=list(QUALITA), state="readonly",
                     width=31).grid(row=1, column=0, sticky="w", pady=(3, 0))
        self.v_argomento = tk.StringVar(value=self.cfg["argomento"])
        ttk.Entry(r, textvariable=self.v_argomento).grid(row=1, column=1, sticky="ew", padx=(14, 0), pady=(3, 0))
        r.columnconfigure(1, weight=1)
        tk.Label(c, text="es. «Farmacologia: beta-bloccanti, ACE-inibitori, warfarin»: quei termini verranno "
                         "scritti meglio", bg=ui.CARD, fg=ui.GRIGIO, font=("Segoe UI", 9)).pack(anchor="e")
        r = tk.Frame(c, bg=ui.CARD)
        r.pack(fill="x", pady=(10, 0))
        self.b_cartella_tr = ui.Pulsante(r, "\U0001F4C2 Apri cartella trascrizioni", self.apri_cartella_trascrizioni,
                                         padx=10, pady=4)
        self.b_cartella_tr.pack(side="right", anchor="n", padx=(12, 0))
        tk.Label(r, text="Risultato: <nome>.trascrizione.md, nella stessa cartella dell'audio. Alla fine potrai "
                         "creare gli appunti con un clic, oppure caricarlo nella chat di Gemini.", bg=ui.CARD,
                 fg=ui.GRIGIO, font=("Segoe UI", 9), wraplength=520, justify="left", anchor="w"
                 ).pack(side="left", fill="x", expand=True)

        c = self._scheda(p, "Scheda video", "vale per trascrizione e appunti", spazio=0)
        r = tk.Frame(c, bg=ui.CARD)
        r.pack(fill="x")
        self.v_gpu = tk.StringVar(value=self._etichetta(GPU_SCELTE, self.cfg["gpu"]))
        ttk.Combobox(r, textvariable=self.v_gpu, values=list(GPU_SCELTE), state="readonly",
                     width=22).pack(side="left")
        self.l_gpu = tk.Label(r, text="Rilevo la scheda video...", bg=ui.CARD, fg=ui.GRIGIO, font=ui.FONT,
                              wraplength=480, justify="left")
        self.l_gpu.pack(side="left", padx=12)

        # pagina 2: appunti
        p = self.pagine[1]
        c = self._scheda(p, "Crea gli appunti", "sommario, concetti chiave, domande d'esame")
        self.l_offline = tk.Label(c, text="Controllo gli appunti offline...", bg=ui.CARD, fg=ui.GRIGIO,
                                  font=ui.FONT, wraplength=720, justify="left")
        self.l_offline.pack(anchor="w", pady=(0, 6))
        # compare quando c'è una trascrizione appena fatta, pronta per gli appunti
        self.f_pronte = tk.Frame(c, bg="#eef0fe", highlightbackground="#c7cbf7", highlightthickness=1)
        self.l_pronte = tk.Label(self.f_pronte, text="", bg="#eef0fe", fg=ui.TESTO, font=ui.FONT,
                                 anchor="w", justify="left", wraplength=480)
        self.l_pronte.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=10)
        self.b_crea = ui.Pulsante(self.f_pronte, "Crea gli appunti", self.crea_appunti_pronti, stile="primario")
        self.b_crea.pack(side="right", padx=10, pady=8)
        self.da_fare = []
        self.zona_md = self._zona(c, "Trascina qui una trascrizione .md",
                                  "oppure clicca per sceglierla  ·  anche più file insieme",
                                  "testo", self.scegli_md, self.drop_su_md, altezza=92)
        r = tk.Frame(c, bg=ui.CARD)
        r.pack(fill="x", pady=(10, 0))
        self._etichetta_campo(r, "Modello").grid(row=0, column=0, sticky="w")
        self._etichetta_campo(r, "Cicli di revisione").grid(row=0, column=2, sticky="w", padx=(18, 0))
        self._etichetta_campo(r, "Formato").grid(row=0, column=3, sticky="w", padx=(18, 0))
        self.v_ollama = tk.StringVar(value=self.cfg["ollama_modello"])
        self.cb_ollama = ttk.Combobox(r, textvariable=self.v_ollama, values=[self.cfg["ollama_modello"]], width=24)
        self.cb_ollama.grid(row=1, column=0, sticky="w", pady=(3, 0))
        self.cb_ollama.bind("<<ComboboxSelected>>", lambda e: self._aggiorna_revisione())
        self.b_modello = ui.Pulsante(r, "Scegli / installa…", self.apri_scelta_modello, padx=10, pady=3)
        self.b_modello.grid(row=1, column=1, sticky="w", padx=(6, 0), pady=(3, 0))
        self.v_cicli = tk.IntVar(value=int(self.cfg.get("cicli_revisione", 0)))
        ttk.Spinbox(r, from_=0, to=3, textvariable=self.v_cicli, width=5, state="readonly",
                    command=self._aggiorna_revisione).grid(row=1, column=2, sticky="w", padx=(18, 0), pady=(3, 0))
        self.v_formato = tk.StringVar(value=self._etichetta(FORMATI, self.cfg.get("formato", "pdf")))
        ttk.Combobox(r, textvariable=self.v_formato, values=list(FORMATI), state="readonly",
                     width=30).grid(row=1, column=3, sticky="w", padx=(18, 0), pady=(3, 0))
        # vantaggi e svantaggi della revisione, in un riquadro a righe separate
        self.box_rev = tk.Frame(c, bg="#f7f8fc", highlightbackground=ui.BORDO, highlightthickness=1)
        self.box_rev.pack(fill="x", pady=(12, 0))
        spiega = tk.Frame(c, bg=ui.CARD)
        spiega.pack(fill="x", pady=(8, 0))
        for n, (nome, testo) in enumerate((
                ("Cicli di revisione", "il modello rilegge la trascrizione e gli appunti e li corregge "
                                       "(0 = nessuna revisione)."),
                ("Formato", "PDF è comodo da leggere e stampare; .md è un testo che puoi modificare."))):
            tk.Label(spiega, text=nome, bg=ui.CARD, fg=ui.GRIGIO, font=("Segoe UI Semibold", 9), anchor="w"
                     ).grid(row=n, column=0, sticky="nw", padx=(0, 10), pady=1)
            tk.Label(spiega, text=testo, bg=ui.CARD, fg=ui.GRIGIO, font=("Segoe UI", 9), anchor="w",
                     justify="left", wraplength=600).grid(row=n, column=1, sticky="w", pady=1)
        self.pagine[0].place(x=0, y=0, relwidth=1, relheight=1)

        # --- avanzamento (comune alle due schede) ---------------------------------------
        c = self._scheda(root, None, None, espandi=True, margine=16)
        r = tk.Frame(c, bg=ui.CARD)
        r.pack(fill="x")
        self.punto = ui.Punto(r)
        self.punto.pack(side="left")
        self.l_stato = tk.Label(r, text="Pronto.", bg=ui.CARD, fg=ui.TESTO, font=ui.FONT_B, anchor="w")
        self.l_stato.pack(side="left", padx=(4, 0), fill="x", expand=True)
        self.barra = ui.Barra(c)
        self.barra.pack(fill="x", pady=(8, 10))
        r = tk.Frame(c, bg=ui.CARD)
        r.pack(fill="x", pady=(0, 8))
        self.b_apri = ui.Pulsante(r, "Apri il risultato", self.apri_risultato, stile="primario")
        self.b_apri.pack(side="left")
        self.b_cartella = ui.Pulsante(r, "Apri cartella", self.apri_cartella)
        self.b_cartella.pack(side="left", padx=8)
        # compare solo dopo una trascrizione: porta alla scheda «Appunti»
        self.b_crea_appunti = ui.Pulsante(r, "\U0001F4DD Crea appunti  →", self.vai_agli_appunti, stile="primario")
        self.b_annulla = ui.Pulsante(r, "Annulla", self.annulla)
        self.b_annulla.pack(side="right")
        for b in (self.b_apri, self.b_cartella, self.b_annulla):
            b.configure(state="disabled")
        f = tk.Frame(c, bg=ui.CARD, highlightbackground=ui.BORDO, highlightthickness=1)
        f.pack(fill="both", expand=True)
        self.t_log = tk.Text(f, height=5, wrap="word", state="disabled", font=("Consolas", 9), bg="#fbfcfe",
                             fg="#2b3240", relief="flat", padx=8, pady=6)
        sb = ttk.Scrollbar(f, command=self.t_log.yview)
        self.t_log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.t_log.pack(fill="both", expand=True)

        if not DND:
            self.scrivi_log("Trascinamento non disponibile (manca tkinterdnd2): clicca sulle zone per scegliere i file.")
        self._aggiorna_revisione()
        self._adatta_altezza()
        root.protocol("WM_DELETE_WINDOW", self.chiudi)
        root.after(100, self._leggi_coda)
        threading.Thread(target=self._rileva_gpu, daemon=True).start()
        threading.Thread(target=self._rileva_offline, daemon=True).start()
        threading.Thread(target=lambda: self.q.put(("aggiornamento", aggiorna.controlla())), daemon=True).start()

    def dopo_avvio(self):
        """Chiamata quando la finestra compare (dopo l'animazione d'apertura)."""
        if self.cfg.get("consigli_all_avvio", True):
            self.root.after(500, self.mostra_consigli)

    # --- consigli ------------------------------------------------------------------
    CONSIGLI = [
        ("\U0001F399", "Registra bene",
         "Tieni il telefono vicino a chi parla, lontano da ventole e brusio, senza coprire il microfono."),
        ("\U0001F4DA", "Scrivi la materia e i termini difficili",
         "Nel campo «Materia e termini difficili», per esempio «Farmacologia: beta-bloccanti, "
         "ACE-inibitori, warfarin»: la trascrizione sbaglia molto meno quei termini."),
        ("\U0001F3AF", "Termini difficili?",
         "Scegli la qualità «Massima»: meno errori, ma circa due volte più lenta."),
        ("✍", "Gli appunti correggono",
         "Il modello degli appunti sistema molti errori della trascrizione. I cicli di revisione "
         "rendono gli appunti più completi, ma richiedono più tempo."),
        ("⚠", "Cosa non può sapere",
         "La trascrizione non vede la lavagna o le slide: quando il professore dice «questo» o "
         "«qui» il riferimento si perde. Controlla sempre i punti importanti."),
        ("\U0001F4AC", "Appunti con Gemini (online, gratis)",
         "Sbobina può fare solo la trascrizione e lasciare gli appunti a Gemini, che spesso li scrive "
         "meglio dei modelli offline ed è molto più veloce su PC senza scheda video:\n"
         "1. apri gemini.google.com e accedi con un account Google;\n"
         "2. trascina nella chat il file .trascrizione.md;\n"
         "3. premi «Copia la richiesta per Gemini» qui sotto, incollala nella chat (Ctrl+V) e invia.\n"
         "Nota: così il testo della lezione viene caricato su internet."),
    ]

    RICHIESTA_GEMINI = (
        "Ti allego la trascrizione automatica di una lezione universitaria (può contenere errori di "
        "riconoscimento vocale). Crea degli appunti di studio completi in italiano:\n"
        "- un breve sommario iniziale;\n"
        "- tutti gli argomenti in ordine, con titoli e sottotitoli, senza tralasciare nulla;\n"
        "- definizioni, formule, valori, dosi e unità di misura esatti;\n"
        "- correggi i termini tecnici riconosciuti male (per esempio i nomi di farmaci o i termini latini), "
        "ma non inventare niente che non sia nella lezione;\n"
        "- alla fine: i concetti chiave in elenco e 5-10 possibili domande d'esame con risposta breve.")

    def copia_richiesta_gemini(self, pulsante=None):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.RICHIESTA_GEMINI)
        if pulsante is not None:
            pulsante.configure(text="✔ Copiata: incollala nella chat di Gemini")
            pulsante.after(2500, lambda: pulsante.winfo_exists() and
                           pulsante.configure(text="Copia la richiesta per Gemini"))

    def mostra_consigli(self):
        if getattr(self, "w_consigli", None) and self.w_consigli.winfo_exists():
            self.w_consigli.lift()
            return
        w = self.w_consigli = tk.Toplevel(self.root)
        w.title("Consigli per risultati migliori")
        w.transient(self.root)
        w.resizable(False, False)
        ttk.Label(w, text="Consigli per risultati migliori", font=("Segoe UI", 13, "bold"),
                  foreground="#1a4f8b").pack(anchor="w", padx=18, pady=(14, 8))
        for icona, titolo, testo in self.CONSIGLI:
            r = ttk.Frame(w)
            r.pack(fill="x", padx=18, pady=4)
            ttk.Label(r, text=icona, font=("Segoe UI Emoji", 14)).pack(side="left", anchor="n", padx=(0, 10))
            c = ttk.Frame(r)
            c.pack(side="left", fill="x")
            ttk.Label(c, text=titolo, font=("Segoe UI", 10, "bold")).pack(anchor="w")
            ttk.Label(c, text=testo, wraplength=460, justify="left", foreground="#444").pack(anchor="w")
            if "Gemini" in titolo:
                b = ttk.Button(c, text="Copia la richiesta per Gemini")
                b.configure(command=lambda b=b: self.copia_richiesta_gemini(b))
                b.pack(anchor="w", pady=(6, 0))
        v = tk.BooleanVar(value=self.cfg.get("consigli_all_avvio", True) and self.cfg.get("consigli_visti", False))
        fondo = ttk.Frame(w)
        fondo.pack(fill="x", padx=18, pady=(10, 14))
        ttk.Checkbutton(fondo, text="Mostra questi consigli a ogni avvio", variable=v).pack(side="left")

        def chiudi():
            self.cfg["consigli_all_avvio"] = v.get()
            self.cfg["consigli_visti"] = True
            self._salva_cfg()
            w.destroy()

        ttk.Button(fondo, text="Ho capito", command=chiudi).pack(side="right")
        w.protocol("WM_DELETE_WINDOW", chiudi)
        w.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w.winfo_width()) // 2
        y = self.root.winfo_rooty() + 80
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        ui.compari(w)

    # --- punti forti e limiti dei modelli -------------------------------------------
    def mostra_limiti(self):
        if getattr(self, "w_limiti", None) and self.w_limiti.winfo_exists():
            self.w_limiti.lift()
            return
        w = self.w_limiti = tk.Toplevel(self.root, bg=ui.BG)
        w.title("Modelli: punti forti e limiti")
        w.transient(self.root)
        w.geometry(f"680x{min(700, self.root.winfo_screenheight() - 120)}")
        fondo = tk.Frame(w, bg=ui.BG)
        fondo.pack(side="bottom", fill="x")
        ui.Pulsante(fondo, "Chiudi", w.destroy, stile="primario").pack(side="right", padx=16, pady=12)
        tela = tk.Canvas(w, highlightthickness=0, bg=ui.BG)
        sb = ttk.Scrollbar(w, command=tela.yview)
        tela.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tela.pack(side="left", fill="both", expand=True)
        c = tk.Frame(tela, bg=ui.BG)
        finestra = tela.create_window((0, 0), window=c, anchor="nw")
        c.bind("<Configure>", lambda e: tela.configure(scrollregion=tela.bbox("all")))
        tela.bind("<Configure>", lambda e: tela.itemconfigure(finestra, width=e.width))
        tela.bind_all("<MouseWheel>", lambda e: tela.yview_scroll(-e.delta // 120, "units")
                      if str(e.widget).startswith(str(w)) else None)
        largo = 470  # larghezza del testo dentro le schede

        def titolo(t, sotto):
            r = tk.Frame(c, bg=ui.BG)
            r.pack(fill="x", padx=18, pady=(18, 6))
            tk.Label(r, text=t, bg=ui.BG, fg=ui.TESTO, font=("Segoe UI Semibold", 14)).pack(side="left")
            tk.Label(r, text=sotto, bg=ui.BG, fg=ui.GRIGIO, font=("Segoe UI", 10)).pack(side="left", padx=10, pady=(4, 0))

        def modello(nome, dettaglio, info, stato):
            s = tk.Frame(c, bg=ui.CARD, highlightbackground=ui.BORDO, highlightthickness=1)
            s.pack(fill="x", padx=18, pady=5)
            testa = tk.Frame(s, bg=ui.CARD)
            testa.pack(fill="x", padx=14, pady=(10, 6))
            tk.Label(testa, text=nome, bg=ui.CARD, fg=ui.TESTO, font=("Segoe UI Semibold", 11)).pack(side="left")
            if dettaglio:
                tk.Label(testa, text=dettaglio, bg=ui.CARD, fg=ui.GRIGIO, font=("Segoe UI", 9)).pack(
                    side="left", padx=(8, 0), pady=(2, 0))
            in_uso = stato == "in uso"
            tk.Label(testa, text=stato.upper(), bg=ui.ACCENTO if in_uso else "#eef0f5",
                     fg="white" if in_uso else ui.GRIGIO, font=("Segoe UI Semibold", 8),
                     padx=8, pady=2).pack(side="right")
            g = tk.Frame(s, bg=ui.CARD)
            g.pack(fill="x", padx=14, pady=(0, 12))
            noto = info.get("noto", True)
            righe = (("✔  Punti forti", ui.VERDE if noto else ui.GRIGIO, info["adatto"]),
                     ("⚠  Limiti", ui.ARANCIO, info["limiti"]))
            for n, (etichetta, colore, testo) in enumerate(righe):
                tk.Label(g, text=etichetta, bg=ui.CARD, fg=colore, font=("Segoe UI Semibold", 9),
                         width=13, anchor="w").grid(row=n, column=0, sticky="nw", pady=3)
                tk.Label(g, text=testo, bg=ui.CARD, fg=ui.TESTO if noto or n else ui.GRIGIO,
                         font=("Segoe UI", 10), wraplength=largo, justify="left", anchor="w"
                         ).grid(row=n, column=1, sticky="w", pady=3)

        def comune(testo):
            s = tk.Frame(c, bg="#eef0fe", highlightbackground="#c7cbf7", highlightthickness=1)
            s.pack(fill="x", padx=18, pady=(5, 0))
            tk.Label(s, text="ℹ  Vale per tutti i modelli", bg="#eef0fe", fg=ui.ACCENTO,
                     font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=14, pady=(10, 2))
            tk.Label(s, text=testo, bg="#eef0fe", fg=ui.TESTO, font=("Segoe UI", 10), wraplength=largo + 110,
                     justify="left").pack(anchor="w", padx=14, pady=(0, 10))

        titolo("Trascrizione", "dall'audio al testo")
        in_uso = motore.MODELLI_WHISPER.get(QUALITA.get(self.v_qualita.get(), "precisa"))
        for q, nome in motore.MODELLI_WHISPER.items():
            if nome == in_uso or motore.whisper_presente(nome):
                modello("Qualità " + motore.NOMI_QUALITA.get(q, q).lower(), nome, motore.INFO_WHISPER[nome],
                        "in uso" if nome == in_uso else "scaricato")
        comune(motore.LIMITI_TRASCRIZIONE)

        titolo("Appunti", "dalla trascrizione al PDF o .md")
        attuale = self.v_ollama.get().strip()
        catalogo = motore.catalogo_locale()
        installati = [m for m in self.cb_ollama["values"] if m and m != attuale]
        if attuale and self.offline_ok:
            modello(attuale.removesuffix(":latest"), "", motore.info_appunti(attuale, catalogo), "in uso")
        for m in installati:
            modello(m.removesuffix(":latest"), "", motore.info_appunti(m, catalogo), "installato")
        if not self.offline_ok:
            tk.Label(c, text="Nessun modello per gli appunti installato.", bg=ui.BG, fg=ui.GRIGIO,
                     font=("Segoe UI", 10)).pack(anchor="w", padx=18, pady=4)
        comune(motore.LIMITI_APPUNTI)
        tk.Label(c, text="Per cambiare modello usa «Scegli / installa…» nella scheda Appunti: lì trovi anche "
                         "i modelli non ancora scaricati, con i loro punti forti e limiti.",
                 bg=ui.BG, fg=ui.GRIGIO, font=("Segoe UI", 9), wraplength=600, justify="left"
                 ).pack(anchor="w", padx=18, pady=(12, 16))
        w.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w.winfo_width()) // 2
        w.geometry(f"+{max(x, 0)}+{max(self.root.winfo_rooty() + 40, 0)}")
        ui.compari(w)

    # --- aggiornamenti -------------------------------------------------------------
    def _proponi_aggiornamento(self, dati):
        if not dati or (self.lavoro and self.lavoro.is_alive()):
            return
        if self.intestazione.animazione:  # c'è ancora l'animazione d'apertura
            self.root.after(1000, lambda: self._proponi_aggiornamento(dati))
            return
        novita = "\n".join(f"• {n}" for n in dati.get("novita", []))
        if not messagebox.askyesno(
                "Aggiornamento disponibile",
                f"È disponibile Sbobina {dati['versione']} (tu hai la {aggiorna.versione_locale()}).\n\n"
                + (f"Novità:\n{novita}\n\n" if novita else "")
                + "Aggiornare adesso? Ci vuole meno di un minuto: impostazioni e modelli già "
                  "scaricati restano.", parent=self.root):
            return
        self.scrivi_log(f"\nAggiorno Sbobina alla versione {dati['versione']}...")

        def lavoro():
            try:
                n = aggiorna.aggiorna(lambda t: self.q.put(("prog", None, t)))
                self.q.put(("aggiornato", n, None))
            except Exception as e:
                traceback.print_exc()
                self.q.put(("aggiornato", 0, str(e)))

        self.lavoro = threading.Thread(target=lavoro, daemon=True)
        self.lavoro.start()

    def _aggiornato(self, n, errore):
        self.barra.stato("pronto" if errore else "fatto")
        self.punto.imposta("errore" if errore else "fatto")
        if errore:
            self.l_stato.configure(text="Aggiornamento non riuscito.")
            messagebox.showerror("Aggiornamento non riuscito",
                                 f"{errore}\n\nSbobina continua a funzionare con la versione attuale.")
            return
        messagebox.showinfo("Sbobina aggiornata", f"Aggiornamento completato ({n} file).\n"
                                                  "Sbobina ora si riavvia.")
        subprocess.Popen([sys.executable, str(CARTELLA / "app.py")], cwd=str(CARTELLA))
        self.root.destroy()

    # --- costruzione -------------------------------------------------------------
    @staticmethod
    def _etichetta(diz, valore):
        return next((k for k, v in diz.items() if v == valore), next(iter(diz)))

    def _zona(self, parent, titolo, sottotitolo, tipo, al_click, al_drop, altezza=112):
        z = ui.ZonaDrop(parent, titolo, sottotitolo, tipo, al_click, altezza)
        z.pack(fill="x")
        if DND:
            def rilascio(e):
                if z.attiva:
                    z.conferma()
                    self.root.after(120, lambda: al_drop(self.root.tk.splitlist(e.data)))
                else:
                    z.stato(0)
                return e.action

            z.drop_target_register(DND_FILES)
            z.dnd_bind("<<DropEnter>>", lambda e: (z.stato(2), e.action)[1])
            z.dnd_bind("<<DropLeave>>", lambda e: (z.stato(0), e.action)[1])
            z.dnd_bind("<<Drop>>", rilascio)
        return z

    def _scheda(self, parent, titolo, sottotitolo, espandi=False, spazio=10, margine=0):
        """Riquadro bianco con titolo: raggruppa le impostazioni di una fase."""
        esterno = tk.Frame(parent, bg=ui.CARD, highlightbackground=ui.BORDO, highlightthickness=1)
        esterno.pack(fill="both" if espandi else "x", expand=espandi, padx=margine,
                     pady=(10 if margine else 0, spazio if not margine else 6))
        if titolo:
            t = tk.Frame(esterno, bg=ui.CARD)
            t.pack(fill="x", padx=16, pady=(12, 8))
            tk.Label(t, text=titolo, bg=ui.CARD, fg=ui.TESTO, font=ui.FONT_T).pack(side="left")
            if sottotitolo:
                tk.Label(t, text=sottotitolo, bg=ui.CARD, fg=ui.GRIGIO, font=("Segoe UI", 9)).pack(
                    side="left", padx=10, pady=(3, 0))
        corpo = tk.Frame(esterno, bg=ui.CARD)
        corpo.pack(fill="both", expand=espandi, padx=16, pady=(0 if titolo else 12, 12))
        return corpo

    @staticmethod
    def _etichetta_campo(parent, testo):
        return tk.Label(parent, text=testo, bg=ui.CARD, fg=ui.GRIGIO, font=("Segoe UI", 9))

    def _adatta_altezza(self):
        """Lo spazio delle schede è alto quanto la pagina più alta (così sotto nulla si sposta)."""
        self.root.update_idletasks()
        h = max(p.winfo_reqheight() for p in self.pagine)
        self.contenitore.configure(height=h)

    def mostra_pagina(self, i):
        """Cambio scheda: la pagina nuova entra scorrendo dal lato giusto."""
        vecchia, nuova = self.pagine[self.pagina], self.pagine[i]
        verso = 1 if i > self.pagina else -1
        self.pagina = i
        w = self.contenitore.winfo_width()
        nuova.place(x=verso * w, y=0, relwidth=1, relheight=1)
        nuova.lift()

        def f(p):
            vecchia.place_configure(x=int(-verso * w * p))
            nuova.place_configure(x=int(verso * w * (1 - p)))

        ui.Animatore(self.contenitore).avvia(0.28, f, lambda: (vecchia.place_forget(), self._adatta_altezza()))

    def _aggiorna_revisione(self):
        """Mostra vantaggi e svantaggi dei cicli di revisione, con la stima del tempo."""
        try:
            c = int(self.v_cicli.get())
        except (tk.TclError, ValueError):
            c = 0
        vel = self.cfg.get("velocita") or {}
        misurata = vel.get("modello") == self.v_ollama.get().strip()
        if misurata:
            base = motore.stima_minuti(vel["scrittura"], vel["lettura"], 0)
            tot = motore.stima_minuti(vel["scrittura"], vel["lettura"], c)
            tempo = (f"circa {tot:.0f} minuti per ogni ora di lezione invece di {base:.0f} "
                     "(misurato su questo PC)")
        else:
            fattore = motore.stima_minuti(5, 50, c) / motore.stima_minuti(5, 50, 0)
            tempo = f"circa {fattore:.1f} volte il tempo senza revisione".replace(".", ",")
        if c == 0:
            titolo = "Nessuna revisione"
            righe = [("✔  Vantaggi", ui.VERDE, "È il modo più veloce"
                      + (f": circa {base:.0f} minuti per ogni ora di lezione." if misurata else ".")),
                     ("⚠  Svantaggi", ui.ARANCIO, "Possono restare omissioni, imprecisioni o ripetizioni.")]
        else:
            titolo = f"{c} {'ciclo' if c == 1 else 'cicli'} di revisione"
            righe = [("✔  Vantaggi", ui.VERDE, "Il modello confronta gli appunti con la trascrizione, aggiunge "
                      "ciò che manca, corregge gli errori e toglie le ripetizioni."),
                     ("⚠  Svantaggi", ui.ARANCIO, f"Ci vuole più tempo: {tempo}.")]
            nota = ("Con i modelli piccoli la revisione spesso cambia poco: in quel caso Sbobina se ne accorge "
                    "e salta i cicli inutili.")
            if c >= 2:
                nota = "Oltre 1-2 cicli i miglioramenti diventano piccoli. " + nota
            righe.append(("ℹ  Nota", ui.GRIGIO, nota))
        for x in self.box_rev.winfo_children():
            x.destroy()
        bg = self.box_rev.cget("bg")
        tk.Label(self.box_rev, text=titolo, bg=bg, fg=ui.TESTO, font=("Segoe UI Semibold", 10)).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 4))
        for n, (etichetta, colore, testo) in enumerate(righe, 1):
            tk.Label(self.box_rev, text=etichetta, bg=bg, fg=colore, font=("Segoe UI Semibold", 9),
                     width=12, anchor="w").grid(row=n, column=0, sticky="nw", padx=(12, 4), pady=2)
            tk.Label(self.box_rev, text=testo, bg=bg, fg=ui.TESTO, font=("Segoe UI", 9), anchor="w",
                     justify="left", wraplength=600).grid(row=n, column=1, sticky="w", padx=(0, 12), pady=2)
        tk.Frame(self.box_rev, bg=bg, height=6).grid(row=len(righe) + 1, column=0)

    # --- rilevamento in background ---------------------------------------------------
    def _rileva_gpu(self):
        self.q.put(("gpu", motore.descrivi_gpu()))

    def _rileva_offline(self):
        if not motore.trova_ollama():
            self.q.put(("offline", None))
            return
        try:
            self.q.put(("offline", motore.ollama_avvia_se_serve(motore.Reporter())))
        except motore.Errore:
            self.q.put(("offline", []))

    def _imposta_offline(self, modelli):
        self.offline_ok = bool(modelli)
        if modelli is None:
            self.l_offline.configure(text="Gli appunti offline non sono installati: Sbobina salva solo la "
                                          "trascrizione. Per installarli clicca «Scegli / installa…».",
                                     foreground=ui.ARANCIO)
            self.schede.imposta(1, nota="non installati")
        elif not modelli:
            self.l_offline.configure(text="Nessun modello per gli appunti installato: clicca «Scegli / installa…».",
                                     foreground=ui.ARANCIO)
            self.schede.imposta(1, nota="nessun modello")
        else:
            self.cb_ollama.configure(values=modelli)
            if self.v_ollama.get() not in modelli and \
                    self.v_ollama.get() + ":latest" not in modelli:
                self.v_ollama.set(modelli[0])
            self.l_offline.configure(text=f"✔ Pronto: {len(modelli)} modelli installati.", foreground=ui.VERDE)
            self.schede.imposta(1, nota="")
        if self.da_fare:
            self._mostra_pronte(self.da_fare)
        self.zona_md.abilita(self.offline_ok and not (self.lavoro and self.lavoro.is_alive()))
        self._aggiorna_revisione()
        self._adatta_altezza()

    def apri_scelta_modello(self):
        """Apre in una finestra a parte la procedura guidata che consiglia e installa il modello."""
        py = Path(sys.executable)
        if py.name.lower() == "python.exe" and py.with_name("pythonw.exe").exists():
            py = py.with_name("pythonw.exe")
        try:
            p = subprocess.Popen([str(py), str(CARTELLA / "installa_gui.py"), "--appunti"], cwd=str(CARTELLA))
        except OSError as e:
            messagebox.showerror("Errore", f"Non riesco ad avviare la scelta del modello: {e}")
            return
        self.l_offline.configure(text="Scelta del modello in corso nella finestra a parte...", foreground="#666")

        def attendi():
            p.wait()
            self.q.put(("modello_scelto", carica_cfg().get("ollama_modello")))
            self._rileva_offline()

        threading.Thread(target=attendi, daemon=True).start()

    # --- coda messaggi dal thread di lavoro ----------------------------------------------
    def _leggi_coda(self):
        try:
            while True:
                m = self.q.get_nowait()
                tipo = m[0]
                if tipo == "log":
                    self.scrivi_log(m[1])
                elif tipo == "prog":
                    _, frac, testo = m
                    self.barra.imposta(frac)
                    self.punto.imposta("lavoro")
                    if testo:
                        self.l_stato.configure(text=testo)
                elif tipo == "fase":  # pallino sulla scheda della fase in corso
                    self.schede.imposta(0, lavoro=m[1] == "trascrizione")
                    self.schede.imposta(1, lavoro=m[1] == "appunti")
                elif tipo == "gpu":
                    self.l_gpu.configure(text="Rilevata: " + m[1])
                elif tipo == "offline":
                    self._imposta_offline(m[1])
                elif tipo == "modello_scelto":
                    if m[1]:
                        self.v_ollama.set(m[1])
                    nuovo = carica_cfg()
                    self.cfg["velocita"] = nuovo.get("velocita")
                    self.cfg["ollama_modello"] = nuovo.get("ollama_modello", self.cfg["ollama_modello"])
                elif tipo == "aggiornamento":
                    self._proponi_aggiornamento(m[1])
                elif tipo == "aggiornato":
                    self._aggiornato(m[1], m[2])
                elif tipo == "chiedi":
                    _, titolo, domanda, evento, risposta = m
                    risposta.append(messagebox.askyesno(titolo, domanda, parent=self.root))
                    evento.set()
                elif tipo == "trascritta":  # ricorda dove sono le trascrizioni
                    self.cfg["cartella_trascrizioni"] = str(Path(m[1]).resolve().parent)
                    self._salva_cfg()
                elif tipo == "fine":
                    self._fine(*m[1:])
        except queue.Empty:
            pass
        self.root.after(100, self._leggi_coda)

    def chiedi(self, titolo, domanda) -> bool:
        """Dal thread di lavoro: domanda Sì/No nella finestra, aspettando la risposta."""
        evento, risposta = threading.Event(), []
        self.q.put(("chiedi", titolo, domanda, evento, risposta))
        while not evento.wait(0.3):
            self.rep.check()  # se nel frattempo si preme Annulla
        return risposta[0]

    def scrivi_log(self, msg):
        self.t_log.configure(state="normal")
        self.t_log.insert("end", msg + "\n")
        self.t_log.see("end")
        self.t_log.configure(state="disabled")

    # --- azioni ---------------------------------------------------------------------
    def scegli_audio(self):
        if self._occupato():
            return
        files = filedialog.askopenfilenames(title="Scegli uno o più audio", filetypes=[
            ("Audio e video", " ".join("*" + e for e in sorted(AUDIO_EXT))), ("Tutti i file", "*.*")])
        if files:
            self.drop_su_audio(files)

    def scegli_md(self):
        if self._occupato():
            return
        files = filedialog.askopenfilenames(title="Scegli una o più trascrizioni", filetypes=[
            ("Trascrizioni", "*.md *.txt"), ("Tutti i file", "*.*")])
        if files:
            self.drop_su_md(files)

    def drop_su_audio(self, files):
        """Più file insieme: vengono elaborati uno dopo l'altro."""
        if self._occupato() or not files:
            return
        # qualsiasi formato va bene: se serve, il motore converte l'audio da solo
        lista = [(f, f.suffix.lower() not in TESTO_EXT) for f in map(Path, files) if f.is_file()]
        if lista:
            self.avvia(lista, appunti=False)

    def drop_su_md(self, files):
        if self._occupato() or not files:
            return
        lista = [(f, f.suffix.lower() in AUDIO_EXT) for f in map(Path, files)]
        if self.offline_ok is False and not any(tr for _, tr in lista):
            messagebox.showinfo("Appunti offline non installati",
                                "Per creare gli appunti in locale installa prima un modello con "
                                "'Scegli / installa modello...'.\n\nIn alternativa carica il file .md "
                                "nella chat di Gemini.")
            return
        self.avvia(lista, appunti=True)

    def crea_appunti_pronti(self):
        """Pulsante «Crea gli appunti» della scheda 2: usa le trascrizioni appena fatte."""
        file = [f for f in self.da_fare if f.exists()]
        if file:
            self.drop_su_md(file)

    def _mostra_pronte(self, file):
        """Mostra (o nasconde, con lista vuota) il riquadro delle trascrizioni pronte nella scheda 2."""
        self.da_fare = list(file)
        if not file:
            self.f_pronte.pack_forget()
            self.b_crea_appunti.pack_forget()
        else:
            nomi = file[0].name if len(file) == 1 else f"{len(file)} trascrizioni"
            if self.offline_ok:
                self.l_pronte.configure(text=f"\U0001F4C4 Pronta: {nomi}\nControlla le impostazioni qui "
                                             "sotto, poi premi «Crea gli appunti».")
                self.b_crea.pack(side="right", padx=10, pady=8)
            else:
                self.l_pronte.configure(text=f"\U0001F4C4 Pronta: {nomi}\nPer gli appunti offline installa un "
                                             "modello, oppure carica il file nella chat di Gemini (vedi 💡 Consigli).")
                self.b_crea.pack_forget()
            self.f_pronte.pack(fill="x", pady=(0, 8), before=self.zona_md)
            self.b_crea_appunti.pack(side="left", padx=(8, 0), before=self.b_cartella)
        self._adatta_altezza()

    def vai_agli_appunti(self):
        self.schede.seleziona(1)

    def _occupato(self):
        if self.lavoro and self.lavoro.is_alive():
            messagebox.showinfo("Attendi", "C'è già un'elaborazione in corso.")
            return True
        return False

    def _salva_cfg(self):
        try:
            cicli = int(self.v_cicli.get())
        except (tk.TclError, ValueError):
            cicli = 0
        self.cfg.update({
            "gpu": GPU_SCELTE[self.v_gpu.get()], "qualita": QUALITA[self.v_qualita.get()],
            "cicli_revisione": cicli,
            "ollama_modello": self.v_ollama.get().strip(), "argomento": self.v_argomento.get().strip(),
            "formato": FORMATI[self.v_formato.get()],
        })
        try:
            CONFIG.write_text(json.dumps(self.cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def avvia(self, lista, appunti):
        """lista = [(file, da_trascrivere), ...], elaborati in ordine.
        appunti=False: gli audio vengono solo trascritti (poi c'è il pulsante «Crea appunti»)."""
        self._salva_cfg()
        c = dict(self.cfg)
        offline = self.offline_ok is not False
        self.rep = GuiReporter(self.q)
        self.b_annulla.configure(state="normal")
        self.b_apri.configure(state="disabled")
        self._mostra_pronte([])
        self.zona_audio.abilita(False)
        self.zona_md.abilita(False)
        self.punto.imposta("lavoro")
        self.barra.imposta(None)
        self.l_stato.configure(text="Avvio...")
        if len(lista) > 1:
            self.scrivi_log(f"\nIn coda {len(lista)} file: " + ", ".join(f.name for f, _ in lista))
        if not c["argomento"] and any(tr for _, tr in lista):
            self.scrivi_log("\U0001F4A1 Consiglio: scrivi la materia e i termini più difficili nel campo "
                            "«Materia e termini difficili»: la trascrizione li sbaglierà meno.")
        if not offline and appunti:
            self.scrivi_log("Appunti offline non installati: salvo solo la trascrizione "
                            "(puoi caricarla nella chat di Gemini).")

        def lavoro():
            risultato, errori, annullato, solo_trascritte = None, [], False, []
            for n, (file, trascrivi) in enumerate(lista, 1):
                self.rep.log(f"\n=== {file.name}" + (f"  ({n}/{len(lista)})" if len(lista) > 1 else "") + " ===")
                try:
                    md = file
                    if trascrivi:
                        self.q.put(("fase", "trascrizione"))
                        md = motore.trascrivi(file, self.rep, c["qualita"], "it", c["argomento"], c["gpu"])
                        self.q.put(("trascritta", md))
                        risultato = md
                    if not (offline and (not trascrivi or appunti)):
                        if trascrivi:
                            solo_trascritte.append(md)
                    else:
                        self.q.put(("fase", "appunti"))
                        esito = motore.verifica_lezione(md, self.rep, c["ollama_modello"], c["gpu"])
                        if esito["lezione"]:
                            self.rep.log(f"Controllo: sembra una lezione ({esito['motivo']}).")
                        elif esito["lezione"] is None:
                            self.rep.log(f"Controllo lezione: non so dirlo ({esito['motivo']}). Proseguo.")
                        else:
                            self.rep.log(f"Attenzione: non sembra una lezione ({esito['motivo']}).")
                            if not self.chiedi(
                                    "Non sembra una lezione",
                                    f"'{file.name}' non sembra la registrazione di una lezione:\n"
                                    f"{esito['motivo']}.\n\nGli appunti potrebbero essere poco utili o "
                                    f"inventati. Vuoi crearli comunque?\n\n"
                                    f"(La trascrizione è già salvata in ogni caso.)"):
                                self.rep.log("Appunti saltati: resta la trascrizione.")
                                continue
                        risultato = motore.appunti_offline(md, self.rep, c["ollama_modello"], c["argomento"], c["gpu"],
                                                           cicli_revisione=c["cicli_revisione"])
                        if c["formato"] == "pdf":
                            try:
                                pdf = motore.esporta_pdf(risultato, self.rep)
                                risultato.unlink()  # resta solo il PDF
                                risultato = pdf
                            except motore.Errore as e:  # il .md resta comunque
                                self.rep.log(f"PDF non creato: {e} Gli appunti restano in {risultato.name}.")
                except motore.Annullato:
                    annullato = True
                    break
                except motore.Errore as e:
                    errori.append(f"{file.name}: {e}")
                    self.rep.log(f"ERRORE su {file.name}: {e}")
                except Exception as e:
                    traceback.print_exc()
                    errori.append(f"{file.name}: errore imprevisto: {e}")
                    self.rep.log(f"ERRORE su {file.name}: {e}")
            if annullato:
                errore = "Annullato. Se rilanci lo stesso file, le parti di appunti già fatte vengono riusate."
            else:
                errore = "\n".join(errori) or None
            self.q.put(("fine", risultato, errore, solo_trascritte))

        self.lavoro = threading.Thread(target=lavoro, daemon=True)
        self.lavoro.start()

    def _fine(self, risultato, errore, solo_trascritte=()):
        self.b_annulla.configure(state="disabled")
        self.schede.imposta(0, lavoro=False)
        self.schede.imposta(1, lavoro=False)
        self.zona_audio.abilita(True)
        self.zona_md.abilita(bool(self.offline_ok))
        if risultato:
            self.ultimo_file = Path(risultato).resolve()
            self.b_apri.configure(state="normal")
            self.b_cartella.configure(state="normal")
        if solo_trascritte:
            self._mostra_pronte([Path(f).resolve() for f in solo_trascritte])
        ui.segnala_fine(self.root)
        if errore:
            annullato = errore.startswith("Annullato")
            self.barra.stato("pronto" if annullato else "errore")
            self.punto.imposta("pronto" if annullato else "errore")
            self.l_stato.configure(text="Interrotto." if annullato else "Errore.")
            self.scrivi_log(("" if annullato else "ERRORE: ") + errore)
            if not annullato:
                messagebox.showerror("Errore", errore)
        else:
            self.barra.stato("fatto")
            self.punto.imposta("fatto")
            self.l_stato.configure(text=f"✔ Fatto! Creato {self.ultimo_file.name}"
                                   if self.ultimo_file else "✔ Fatto.")

    def annulla(self):
        if self.rep:
            self.rep.stop.set()
            self.l_stato.configure(text="Annullamento in corso...")

    def apri_risultato(self):
        if self.ultimo_file and self.ultimo_file.exists():
            motore.apri_file(self.ultimo_file)

    def apri_cartella_trascrizioni(self):
        """Apre la cartella dell'ultima trascrizione (ricordata anche dopo la chiusura dell'app)."""
        cartella = Path(self.cfg.get("cartella_trascrizioni") or ".")
        if self.cfg.get("cartella_trascrizioni") and cartella.is_dir():
            motore.apri_file(cartella)
        else:
            messagebox.showinfo("Cartella delle trascrizioni",
                                "Non c'è ancora nessuna trascrizione.\n\nOgni trascrizione viene salvata nella "
                                "stessa cartella dell'audio, con il nome <audio>.trascrizione.md: dopo la prima, "
                                "questo pulsante apre direttamente quella cartella.", parent=self.root)

    def apri_cartella(self):
        if self.ultimo_file:
            motore.apri_file(self.ultimo_file.parent)

    def chiudi(self):
        if self.lavoro and self.lavoro.is_alive():
            if not messagebox.askyesno("Esci", "C'è un'elaborazione in corso. Vuoi interromperla e uscire?"):
                return
            self.rep.stop.set()
        self._salva_cfg()
        self.root.destroy()


def main():
    if sys.platform != "darwin":
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)  # testo nitido su schermi ad alta risoluzione
            # icona propria nella barra delle applicazioni (invece di quella di Python)
            windll.shell32.SetCurrentProcessExplicitAppUserModelID("Sbobina.App")
        except Exception:
            pass
    root = TkinterDnD.Tk() if DND else tk.Tk()
    try:
        if sys.platform == "darwin":
            root.tk.call("tk", "scaling", 4 / 3)  # testi grandi come su Windows (96 punti per pollice)
        else:
            root.iconbitmap(default=str(CARTELLA / "risorse" / "icona.ico"))
        root.iconphoto(True, tk.PhotoImage(file=str(CARTELLA / "risorse" / "icona.png")))
    except tk.TclError:
        pass
    root.withdraw()  # niente finestra mezza disegnata: compare già con l'animazione
    app = App(root)
    # file passati all'avvio (es. trascinati sull'icona del desktop): partono subito
    da_avviare = [Path(x).resolve() for x in sys.argv[1:] if Path(x).exists()]

    def pronta():
        root.focus_force()
        if da_avviare:
            root.after(300, lambda: app.drop_su_audio(da_avviare))
        else:
            app.dopo_avvio()

    try:
        root.attributes("-alpha", 0.0)
    except tk.TclError:
        pass
    root.update_idletasks()
    root.geometry(f"+{max(0, (root.winfo_screenwidth() - 820) // 2)}+20")
    root.deiconify()
    try:
        app.intestazione.apertura(pronta)
    except Exception:
        traceback.print_exc()
        root.attributes("-alpha", 1.0)
        pronta()
    root.mainloop()


if __name__ == "__main__":
    main()
