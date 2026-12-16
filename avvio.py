"""Intestazione di Sbobina e animazione d'apertura, nella stessa finestra dell'app.

All'avvio l'intestazione copre tutta la finestra: l'icona compare con un'onda, le lettere di
"Sbobina" salgono una alla volta e un riflesso le attraversa, poi compare la firma. Alla fine logo e
nome si rimpiccioliscono e salgono al loro posto nell'intestazione, mentre lo sfondo scuro si ritira
verso l'alto e scopre la finestra: un solo movimento continuo, senza finestre in più."""
import math
import time
import tkinter as tk
from pathlib import Path

from interfaccia import Pulsante, ease_out

CARTELLA = Path(__file__).resolve().parent
SFONDO = (16, 18, 34)
TESTO = (255, 255, 255)
LUCE = (150, 200, 255)
FIRMA = (170, 176, 200)
PUNTI = ["#3b82f6", "#8b5cf6", "#ec4899", "#22d3ee"]
T_PASSAGGIO, T_FINE = 2.2, 2.85   # inizio del passaggio all'intestazione e fine dell'animazione


def _hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in c)


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _ease_back(t):
    t = max(0.0, min(1.0, t))
    return 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2


def _ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


class Intestazione:
    ALTEZZA = 78
    # posizioni finali nell'intestazione
    ICONA = (42, 39)
    TITOLO = (76, 29)
    FIRMA_XY = (78, 54)

    def __init__(self, root, firma, versione, pulsanti):
        self.root, self.firma, self.versione = root, firma, versione
        self.cv = tk.Canvas(root, bg=_hex(SFONDO), highlightthickness=0, bd=0)
        self.cv.place(x=0, y=0, relwidth=1, height=self.ALTEZZA)
        self.icone = {}
        try:
            base = tk.PhotoImage(file=str(CARTELLA / "risorse" / "icona.png"))  # 512 px
            self.icone = {k: base.subsample(k) for k in range(4, 12)}       # da 128 a 46 px
        except tk.TclError:
            pass
        self.pulsanti = [Pulsante(self.cv, t, c, stile="scuro", font=("Segoe UI", 9), padx=12, pady=5)
                         for t, c in pulsanti]
        self.animazione = False
        self.cv.bind("<Configure>", lambda e: self._disponi())
        self._finale()

    # --- intestazione ferma ------------------------------------------------------
    def _finale(self):
        cv = self.cv
        cv.delete("all")
        self.animazione = False
        cv.place_configure(height=self.ALTEZZA)
        self._sopra()
        if self.icone:
            cv.create_image(*self.ICONA, image=self.icone[11])
        t = cv.create_text(*self.TITOLO, text="Sbobina", anchor="w", fill="white", font=("Segoe UI Semibold", 19))
        x2 = cv.bbox(t)[2]
        cv.create_text(x2 + 8, self.TITOLO[1] + 4, text=f"v{self.versione}", anchor="w", fill="#7d84a3",
                       font=("Segoe UI", 9))
        cv.create_text(*self.FIRMA_XY, text=f"by {self.firma}", anchor="w", fill=_hex(FIRMA), font=("Segoe UI", 9))
        for p in self.pulsanti:
            cv.create_window(0, 0, window=p, anchor="e", tags="pulsante")
        self._disponi()

    def _sopra(self):
        """L'intestazione resta sopra al resto della finestra."""
        self.cv.tk.call("raise", self.cv._w)

    def _disponi(self):
        if self.animazione:
            return
        w = self.cv.winfo_width()
        self.cv.delete("riga")
        # sottile linea colorata alla base, con i colori dell'icona
        n = 48
        for i in range(n):
            c = _mix((59, 130, 246), (139, 92, 246), i / n) if i < n / 2 else _mix((139, 92, 246), (236, 72, 153), i / n)
            self.cv.create_line(i * w / n, self.ALTEZZA - 1, (i + 1) * w / n + 1, self.ALTEZZA - 1,
                                fill=_hex(c), width=2, tags="riga")
        x = w - 16
        for item, p in reversed(list(zip(self.cv.find_withtag("pulsante"), self.pulsanti))):
            self.cv.coords(item, x, self.ALTEZZA / 2)
            x -= p.winfo_reqwidth() + 8

    # --- animazione d'apertura ---------------------------------------------------
    def apertura(self, alla_fine=None):
        root, cv = self.root, self.cv
        root.update_idletasks()
        W, H = max(root.winfo_width(), 400), max(root.winfo_height(), 400)
        self.animazione = True
        cv.delete("all")
        cv.place_configure(height=H)
        self._sopra()
        sf = _hex(SFONDO)
        cx, cy = W / 2, H / 2 - 95
        y_parola, y_firma, y_punti = cy + 112, cy + 160, cy + 212

        onde = [cv.create_oval(0, 0, 0, 0, outline=sf, width=3) for _ in range(2)]
        img = cv.create_image(cx, cy, image="")
        font = ("Segoe UI Semibold", 40)
        lettere, larghezze = [], []
        for ch in "Sbobina":
            t = cv.create_text(0, 0, text=ch, font=font, fill=sf, anchor="w")
            bb = cv.bbox(t)
            larghezze.append(bb[2] - bb[0] - 2)
            lettere.append(t)
        x0 = cx - sum(larghezze) / 2
        pos = [x0 + sum(larghezze[:i]) for i in range(len(lettere))]
        firma = cv.create_text(cx, y_firma, text=f"by {self.firma}", font=("Segoe UI", 13), fill=sf)
        punti = [cv.create_oval(0, 0, 0, 0, fill=sf, outline="") for _ in PUNTI]
        st = {"t0": time.perf_counter(), "fase": 1, "finito": False}

        def salta(_=None):  # un clic porta subito al passaggio finale
            if st["fase"] == 1:
                st["t0"] = time.perf_counter() - T_PASSAGGIO

        cv.bind("<Button-1>", salta)

        def inizia_passaggio():
            st["fase"] = 2
            for it in onde + punti + lettere:
                cv.delete(it)
            st["tit"] = cv.create_text(x0, y_parola, text="Sbobina", anchor="w", fill="white", font=font)
            bb = cv.bbox(firma)
            cv.delete(firma)
            st["firma"] = cv.create_text(bb[0], y_firma, text=f"by {self.firma}", anchor="w",
                                         fill=_hex(FIRMA), font=("Segoe UI", 13))
            st["xf"] = bb[0]

        def fine():
            if st["finito"]:
                return
            st["finito"] = True
            cv.unbind("<Button-1>")
            self._finale()
            try:
                root.attributes("-alpha", 1.0)
            except tk.TclError:
                pass
            if alla_fine:
                alla_fine()

        def fotogramma():
            if st["finito"]:
                return
            t = time.perf_counter() - st["t0"]
            try:
                root.attributes("-alpha", min(1.0, t / 0.25))
            except tk.TclError:
                pass
            if t < T_PASSAGGIO:
                for i, o in enumerate(onde):  # onde circolari dall'icona
                    p = (t - 0.05 - i * 0.22) / 0.9
                    if 0 <= p <= 1:
                        r = 30 + 95 * ease_out(p)
                        cv.coords(o, cx - r, cy - r, cx + r, cy + r)
                        cv.itemconfigure(o, outline=_hex(_mix((99, 102, 241), SFONDO, p)))
                    else:
                        cv.coords(o, 0, 0, 0, 0)
                if self.icone and t > 0.05:  # l'icona cresce oltre misura e si assesta
                    seq = [8, 7, 6, 5, 4, 5]
                    cv.itemconfigure(img, image=self.icone[seq[int(ease_out((t - 0.05) / 0.45) * (len(seq) - 1))]])
                luce_x = -200 + (t - 1.3) / 0.8 * (W + 400)
                for i, (lt, px) in enumerate(zip(lettere, pos)):
                    q = (t - 0.45 - i * 0.07)
                    col = _mix(SFONDO, TESTO, q / 0.3)
                    col = _mix(col, LUCE, 0.9 * max(0.0, 1 - abs(px + larghezze[i] / 2 - luce_x) / 90))
                    cv.coords(lt, px, y_parola + 22 * (1 - _ease_back(q / 0.45)))
                    cv.itemconfigure(lt, fill=_hex(col))
                cv.itemconfigure(firma, fill=_hex(_mix(SFONDO, FIRMA, (t - 1.2) / 0.5)))
                for i, (pt, colore) in enumerate(zip(punti, PUNTI)):  # puntini che pulsano
                    if t < 0.9:
                        continue
                    fase = (t - 0.9) * 2 * math.pi / 1.1 - i * 0.7
                    s, dy = 4 + 2.2 * max(0.0, math.sin(fase)), -6 * max(0.0, math.sin(fase))
                    px = cx - 33 + i * 22
                    cv.coords(pt, px - s, y_punti + dy - s, px + s, y_punti + dy + s)
                    cv.itemconfigure(pt, fill=colore)
            else:
                if st["fase"] == 1:
                    inizia_passaggio()
                e = _ease_in_out((t - T_PASSAGGIO) / (T_FINE - T_PASSAGGIO))
                cv.place_configure(height=int(H + (self.ALTEZZA - H) * e))  # il sipario sale
                if self.icone:
                    cv.itemconfigure(img, image=self.icone[int(round(5 + 6 * e))])
                cv.coords(img, cx + (self.ICONA[0] - cx) * e, cy + (self.ICONA[1] - cy) * e)
                cv.coords(st["tit"], x0 + (self.TITOLO[0] - x0) * e, y_parola + (self.TITOLO[1] - y_parola) * e)
                cv.itemconfigure(st["tit"], font=("Segoe UI Semibold", int(round(40 + (19 - 40) * e))))
                cv.coords(st["firma"], st["xf"] + (self.FIRMA_XY[0] - st["xf"]) * e,
                          y_firma + (self.FIRMA_XY[1] - y_firma) * e)
                cv.itemconfigure(st["firma"], font=("Segoe UI", int(round(13 + (9 - 13) * e))))
                if t >= T_FINE:
                    fine()
                    return
            cv.after(15, fotogramma)

        cv.after(10, fotogramma)
        root.after(int(T_FINE * 1000) + 3000, fine)  # sicurezza: l'app compare comunque
