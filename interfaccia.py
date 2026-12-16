"""Elementi grafici di Sbobina: colori, zone di trascinamento, barra di avanzamento, pulsanti.
Le animazioni sono brevi e servono solo a far capire cosa succede (nessuna libreria in più)."""
import math
import time
import tkinter as tk

BG = "#f3f5fa"
CARD = "#ffffff"
BORDO = "#e2e6ef"
TESTO = "#1d2433"
GRIGIO = "#667085"
ACCENTO = "#4f46e5"
ACCENTO_SCURO = "#3730a3"
ACCENTO_CHIARO = "#eef0ff"
VERDE = "#16a34a"
ARANCIO = "#c2410c"
ROSSO = "#dc2626"
FONT = ("Segoe UI", 10)
FONT_B = ("Segoe UI Semibold", 10)
FONT_T = ("Segoe UI Semibold", 12)


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    """Colore intermedio tra a e b (t da 0 a 1)."""
    t = max(0.0, min(1.0, t))
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def rettangolo(cv, x1, y1, x2, y2, r, **kw):
    """Rettangolo con angoli arrotondati su un Canvas."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    p = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
         x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(p, smooth=True, **kw)


class Animatore:
    """Chiama f(p) con p da 0 a 1 per 'durata' secondi. Un nuovo avvio interrompe il precedente."""

    def __init__(self, widget):
        self.w, self.id = widget, None

    def avvia(self, durata, f, fine=None):
        self.ferma()
        t0 = time.perf_counter()

        def passo():
            p = min(1.0, (time.perf_counter() - t0) / durata)
            try:
                f(ease_out(p))
            except tk.TclError:
                return
            if p < 1:
                self.id = self.w.after(15, passo)
            else:
                self.id = None
                if fine:
                    fine()

        passo()

    def ferma(self):
        if self.id:
            self.w.after_cancel(self.id)
            self.id = None


def compari(finestra, durata=0.18):
    """Le finestre secondarie compaiono con una breve dissolvenza invece che di colpo."""
    try:
        finestra.attributes("-alpha", 0.0)
    except tk.TclError:
        return
    Animatore(finestra).avvia(durata, lambda p: finestra.attributes("-alpha", p))


def segnala_fine(root):
    """Se Sbobina non è in primo piano, fa lampeggiare la sua icona nella barra delle applicazioni."""
    try:
        if root.focus_displayof() is not None:
            return
        import ctypes
        from ctypes import wintypes

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                        ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]

        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 0x3 | 0xC, 0, 0)  # finché non la si apre
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
    except Exception:
        pass


# --------------------------------------------------------------------------- #
class Pulsante(tk.Label):
    """Pulsante piatto con passaggio del mouse animato. Accetta configure(state=...)."""
    STILI = {
        "primario": (ACCENTO, ACCENTO_SCURO, "#ffffff", "#c7c9f5"),
        "secondario": ("#f1f3f9", "#e3e7f2", TESTO, "#a3a9b8"),
        "scuro": ("#252a44", "#353b60", "#dfe3ff", "#7a7f99"),
    }

    def __init__(self, parent, testo, comando, stile="secondario", **kw):
        self.normale, self.sopra, self.fg, self.fg_spento = self.STILI[stile]
        super().__init__(parent, text=testo, bg=self.normale, fg=self.fg, font=kw.pop("font", FONT_B),
                         padx=kw.pop("padx", 14), pady=kw.pop("pady", 6), cursor="hand2", **kw)
        self.comando, self.anim, self.livello = comando, Animatore(self), 0.0
        self.bind("<Enter>", lambda e: self._verso(1))
        self.bind("<Leave>", lambda e: self._verso(0))
        self.bind("<Button-1>", self._clic)

    def _attivo(self):
        return str(self.cget("state")) != "disabled"

    def _verso(self, obiettivo):
        if not self._attivo():
            return
        da = self.livello

        def f(p):
            self.livello = da + (obiettivo - da) * p
            super(Pulsante, self).configure(bg=mix(self.normale, self.sopra, self.livello))

        self.anim.avvia(0.12, f)

    def _clic(self, _):
        if self._attivo() and self.comando:
            self.comando()

    def configure(self, cnf=None, **kw):
        r = super().configure(cnf, **kw)
        if "state" in kw:
            spento = kw["state"] == "disabled"
            super().configure(bg=mix(self.normale, CARD, 0.55) if spento else self.normale,
                              disabledforeground=self.fg_spento, cursor="arrow" if spento else "hand2")
            self.livello = 0.0
        return r

    config = configure


# --------------------------------------------------------------------------- #
class ZonaDrop(tk.Canvas):
    """Zona in cui trascinare i file. Si illumina al passaggio del mouse; mentre si trascina un file
    sopra l'icona "si anima" per dire «rilascia qui»; al rilascio parte un'onda di conferma."""
    COLORI = [("#f8f9fe", "#c9cdea", GRIGIO), (ACCENTO_CHIARO, "#8f93ec", TESTO),
              ("#e2e5ff", ACCENTO, ACCENTO_SCURO)]

    def __init__(self, parent, titolo, sottotitolo, tipo, al_click, altezza=112):
        super().__init__(parent, height=altezza, bg=CARD, highlightthickness=0, cursor="hand2")
        self.titolo, self.sottotitolo, self.tipo, self.al_click = titolo, sottotitolo, tipo, al_click
        self.livello, self.obiettivo, self.attiva = 0.0, 0.0, True
        self.anim, self.t0, self.ciclo = Animatore(self), time.perf_counter(), None
        self.bind("<Configure>", lambda e: self._disegna())
        self.bind("<Enter>", lambda e: self.stato(1))
        self.bind("<Leave>", lambda e: self.stato(0))
        self.bind("<Button-1>", lambda e: self.attiva and self.al_click())

    # disegno ---------------------------------------------------------------
    def _disegna(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        self.sfondo = rettangolo(self, 2, 2, w - 2, h - 2, 14, fill="", outline="", width=2)
        self.cornice = rettangolo(self, 2, 2, w - 2, h - 2, 14, fill="", outline="", width=2, dash=(6, 4))
        self.cx, self.cy = 64, h / 2
        self.cerchio = self.create_oval(self.cx - 26, self.cy - 26, self.cx + 26, self.cy + 26, outline="")
        self.icona = []
        if self.tipo == "audio":  # onda sonora: 5 barrette
            for i in range(5):
                self.icona.append(self.create_line(0, 0, 0, 0, width=4, capstyle="round"))
        else:  # documento con righe
            self.icona.append(rettangolo(self, 0, 0, 1, 1, 3, fill="", width=2))
            for _ in range(3):
                self.icona.append(self.create_line(0, 0, 0, 0, width=2, capstyle="round"))
        self.t_tit = self.create_text(110, self.cy - 11, text=self.titolo, anchor="w", font=("Segoe UI Semibold", 12))
        self.t_sot = self.create_text(110, self.cy + 13, text=self.sottotitolo, anchor="w", font=FONT)
        self.onda = self.create_oval(0, 0, 0, 0, outline="", width=2)
        self._colora()
        self._icona()

    def _colora(self):
        l = self.livello
        a, b = (self.COLORI[0], self.COLORI[1]) if l <= 1 else (self.COLORI[1], self.COLORI[2])
        t = l if l <= 1 else l - 1
        fondo, bordo, testo = (mix(x, y, t) for x, y in zip(a, b))
        if not self.attiva:
            fondo, bordo, testo = "#f6f7f9", "#dde0e6", "#a3a9b8"
        self.itemconfigure(self.sfondo, fill=fondo)
        self.itemconfigure(self.cornice, outline=bordo)
        self.itemconfigure(self.cerchio, fill=mix(fondo, "#ffffff", 0.7))
        self.itemconfigure(self.t_tit, fill=testo if self.attiva else "#a3a9b8")
        self.itemconfigure(self.t_sot, fill=GRIGIO if self.attiva else "#b5bac6")
        for it in self.icona:
            self.itemconfigure(it, fill=bordo if self.tipo == "audio" or self.type(it) == "line" else "")
            if self.type(it) == "polygon":
                self.itemconfigure(it, outline=bordo)

    def _icona(self):
        """Posizione dell'icona: ferma, oppure in movimento mentre si trascina un file sopra."""
        if not hasattr(self, "cx"):
            return
        t = time.perf_counter() - self.t0
        mossa = max(0.0, self.livello - 1)  # si muove solo durante il trascinamento
        if self.tipo == "audio":
            base = [8, 16, 22, 14, 9]
            for i, it in enumerate(self.icona):
                a = base[i] * (1 + 0.25 * min(self.livello, 1)) + mossa * 7 * math.sin(t * 9 + i * 1.3)
                x = self.cx - 16 + i * 8
                self.coords(it, x, self.cy - a / 2, x, self.cy + a / 2)
        else:
            dy = -mossa * 4 * abs(math.sin(t * 6))
            x0, y0 = self.cx - 11, self.cy - 14 + dy
            self.delete(self.icona[0])
            self.icona[0] = rettangolo(self, x0, y0, x0 + 22, y0 + 28, 3, fill="", width=2,
                                       outline=self.itemcget(self.cornice, "outline"))
            for i, it in enumerate(self.icona[1:]):
                self.coords(it, x0 + 5, y0 + 8 + i * 6, x0 + (17 if i < 2 else 12), y0 + 8 + i * 6)
        self.tag_raise(self.t_tit)

    # stati -------------------------------------------------------------------
    def stato(self, obiettivo):
        """0 = normale, 1 = mouse sopra, 2 = file trascinato sopra."""
        if not self.attiva:
            return
        self.obiettivo = obiettivo
        da = self.livello

        def f(p):
            self.livello = da + (obiettivo - da) * p
            self._colora()
            self._icona()

        self.anim.avvia(0.16, f)
        if obiettivo == 2 and not self.ciclo:
            self._muovi()

    def _muovi(self):
        if self.obiettivo == 2 or self.livello > 1.01:
            self._icona()
            self.ciclo = self.after(30, self._muovi)
        else:
            self.ciclo = None
            self._icona()

    def conferma(self):
        """Onda che parte dall'icona: il file è stato preso."""
        self.stato(0)

        def f(p):
            r = 26 + 260 * p
            self.coords(self.onda, self.cx - r, self.cy - r, self.cx + r, self.cy + r)
            self.itemconfigure(self.onda, outline=mix(ACCENTO, self.itemcget(self.sfondo, "fill") or CARD, p))

        Animatore(self).avvia(0.5, f, lambda: self.coords(self.onda, 0, 0, 0, 0))

    def abilita(self, si):
        self.attiva = si
        self.configure(cursor="hand2" if si else "arrow")
        self.livello = 0.0
        if hasattr(self, "sfondo"):
            self._colora()
            self._icona()


# --------------------------------------------------------------------------- #
class Barra(tk.Canvas):
    """Barra di avanzamento: avanza in modo fluido, un riflesso la percorre mentre lavora,
    quando non si sa quanto manca un segmento scorre avanti e indietro. Verde a fine lavoro."""

    def __init__(self, parent):
        super().__init__(parent, height=12, bg=CARD, highlightthickness=0)
        self.valore, self.obiettivo, self.indefinito = 0.0, 0.0, False
        self.colore, self.lavora, self.id, self.t0 = ACCENTO, False, None, time.perf_counter()
        self.bind("<Configure>", lambda e: self._disegna())

    def imposta(self, frac):
        self.lavora = True
        if frac is None:
            self.indefinito = True
        else:
            self.indefinito, self.obiettivo = False, max(0.0, min(1.0, frac))
        self.colore = ACCENTO
        self._avvia()

    def stato(self, s):
        """'pronto' (vuota), 'fatto' (verde, piena), 'errore' (rossa)."""
        self.lavora, self.indefinito = False, False
        if s == "pronto":
            self.valore = self.obiettivo = 0.0
            self.colore = ACCENTO
        elif s == "fatto":
            self.obiettivo, self.colore = 1.0, VERDE
        else:
            self.colore = ROSSO
        self._avvia()

    def _avvia(self):
        if not self.id:
            self._passo()

    def _passo(self):
        self.valore += (self.obiettivo - self.valore) * 0.12
        if abs(self.obiettivo - self.valore) < 0.001:
            self.valore = self.obiettivo
        self._disegna()
        if self.lavora or self.valore != self.obiettivo:
            self.id = self.after(16, self._passo)
        else:
            self.id = None

    def _disegna(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        rettangolo(self, 0, 0, w, h, h / 2, fill="#e8ebf3", outline="")
        t = time.perf_counter() - self.t0
        if self.indefinito:
            p = (math.sin(t * 2.2) + 1) / 2
            seg = w * 0.28
            x = p * (w - seg)
            rettangolo(self, x, 0, x + seg, h, h / 2, fill=self.colore, outline="")
            return
        fw = max(h, w * self.valore) if self.valore > 0 else 0
        if fw:
            rettangolo(self, 0, 0, fw, h, h / 2, fill=self.colore, outline="")
            if self.lavora and fw > 40:  # riflesso che scorre: il lavoro è vivo anche se avanza piano
                x = ((t % 1.8) / 1.8) * (fw + 80) - 40
                for i in range(8):
                    a, b = max(0, x - 40 + i * 10), min(fw - h / 2, x - 30 + i * 10)
                    if b > a:
                        self.create_line(a, h / 2, b, h / 2, width=h - 4, capstyle="round",
                                         fill=mix(self.colore, "#ffffff", 0.35 * (1 - abs(i - 3.5) / 4)))


class Schede(tk.Canvas):
    """Barra delle schede: l'indicatore scivola sotto la scheda scelta; un pallino pulsa
    sulla scheda della fase in corso (per esempio gli appunti mentre li sta creando)."""
    LARGHEZZA = 170

    def __init__(self, parent, titoli, al_cambio):
        super().__init__(parent, height=50, bg=BG, highlightthickness=0)
        self.titoli, self.al_cambio = titoli, al_cambio
        self.attiva, self.pos = 0, 0.0
        self.lavoro = [False] * len(titoli)
        self.note = [""] * len(titoli)
        self.anim, self.id, self.t0 = Animatore(self), None, time.perf_counter()
        self.bind("<Configure>", lambda e: self._disegna())
        self.bind("<Button-1>", self._clic)
        self.bind("<Motion>", lambda e: self.configure(
            cursor="hand2" if self._indice(e.x) is not None else "arrow"))

    def _indice(self, x):
        i = int((x - 12) // self.LARGHEZZA)
        return i if 0 <= i < len(self.titoli) and x >= 12 else None

    def _clic(self, e):
        i = self._indice(e.x)
        if i is not None:
            self.seleziona(i)

    def seleziona(self, i):
        if i == self.attiva:
            return
        da, self.attiva = self.pos, i

        def f(p):
            self.pos = da + (i - da) * p
            self._disegna()

        self.anim.avvia(0.25, f)
        self.al_cambio(i)

    def imposta(self, i, lavoro=None, nota=None):
        if lavoro is not None:
            self.lavoro[i] = lavoro
        if nota is not None:
            self.note[i] = nota
        self._disegna()
        if any(self.lavoro) and not self.id:
            self._pulsa()

    def _pulsa(self):
        if not any(self.lavoro):
            self.id = None
            self._disegna()
            return
        self._disegna()
        self.id = self.after(40, self._pulsa)

    def _disegna(self):
        self.delete("all")
        w, h, L = self.winfo_width(), int(self.cget("height")), self.LARGHEZZA
        self.create_line(0, h - 1, w, h - 1, fill=BORDO)
        t = time.perf_counter() - self.t0
        for i, titolo in enumerate(self.titoli):
            x = 12 + i * L
            vicino = max(0.0, 1 - abs(self.pos - i))  # 1 sulla scheda scelta, sfuma durante il passaggio
            tt = self.create_text(x + 16, 24 if not self.note[i] else 18, text=titolo, anchor="w",
                                  fill=mix(GRIGIO, ACCENTO, vicino), font=("Segoe UI Semibold", 11))
            if self.note[i]:
                self.create_text(x + 16, 35, text=self.note[i], anchor="w", fill=GRIGIO, font=("Segoe UI", 8))
            if self.lavoro[i]:
                xb = self.bbox(tt)[2] + 12
                p = (t % 1.2) / 1.2
                r = 3.5 + 4 * p
                self.create_oval(xb - r, 18 - r, xb + r, 18 + r, outline=mix(ACCENTO, BG, p), width=2)
                self.create_oval(xb - 3.5, 14.5, xb + 3.5, 21.5, fill=ACCENTO, outline="")
        x = 12 + self.pos * L
        rettangolo(self, x + 8, h - 4, x + L - 8, h, 2, fill=ACCENTO, outline="")


class Punto(tk.Canvas):
    """Pallino di stato accanto al testo: pulsa mentre Sbobina lavora."""

    def __init__(self, parent):
        super().__init__(parent, width=16, height=16, bg=CARD, highlightthickness=0)
        self.p = self.create_oval(4, 4, 12, 12, fill="#a3a9b8", outline="")
        self.alone = self.create_oval(8, 8, 8, 8, outline="", width=2)
        self.attivo, self.id, self.t0 = False, None, time.perf_counter()

    def imposta(self, stato):
        """'lavoro', 'fatto', 'errore' o 'pronto'."""
        colori = {"lavoro": ACCENTO, "fatto": VERDE, "errore": ROSSO, "pronto": "#a3a9b8"}
        self.itemconfigure(self.p, fill=colori.get(stato, "#a3a9b8"))
        self.attivo = stato == "lavoro"
        if self.attivo and not self.id:
            self._pulsa()
        if not self.attivo:
            self.coords(self.alone, 8, 8, 8, 8)

    def _pulsa(self):
        if not self.attivo:
            self.id = None
            return
        p = ((time.perf_counter() - self.t0) % 1.4) / 1.4
        r = 4 + 4 * p
        self.coords(self.alone, 8 - r, 8 - r, 8 + r, 8 + r)
        self.itemconfigure(self.alone, outline=mix(ACCENTO, CARD, p))
        self.id = self.after(30, self._pulsa)
