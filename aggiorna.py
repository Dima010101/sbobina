"""
Aggiornamento di Sbobina da GitHub.

Controlla se su GitHub c'è una versione più recente (versione.json) e, se l'utente vuole,
scarica il programma aggiornato e sostituisce solo i suoi file: impostazioni (config.json),
modelli già scaricati, Python privato e audio restano dove sono.
"""
import io
import json
import os
import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

from motore import NO_WINDOW, REPO_GITHUB

CARTELLA = Path(__file__).resolve().parent
URL_VERSIONE = f"https://raw.githubusercontent.com/{REPO_GITHUB}/main/versione.json"
URL_ZIP = f"https://github.com/{REPO_GITHUB}/archive/refs/heads/main.zip"
DA_NON_TOCCARE = {"config.json"}  # file dell'utente: un aggiornamento non li sovrascrive mai


def _numeri(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", str(v))) or (0,)


def versione_locale() -> str:
    try:
        return json.loads((CARTELLA / "versione.json").read_text(encoding="utf-8"))["versione"]
    except Exception:
        return "0"


def controlla(timeout=6):
    """Restituisce i dati della versione nuova (dict) se su GitHub ce n'è una più recente, altrimenti None."""
    if "UTENTE" in REPO_GITHUB:
        return None
    try:
        with urllib.request.urlopen(URL_VERSIONE, timeout=timeout) as r:
            dati = json.load(r)
        if _numeri(dati["versione"]) > _numeri(versione_locale()):
            return dati
    except Exception:
        pass
    return None


def aggiorna(avanzamento=lambda testo: None, url_zip=URL_ZIP) -> int:
    """Scarica e installa l'ultima versione. Restituisce il numero di file aggiornati."""
    avanzamento("Scarico la nuova versione...")
    with urllib.request.urlopen(url_zip, timeout=120) as r:
        dati = r.read()
    avanzamento("Installo la nuova versione...")
    cartella = CARTELLA.resolve()
    n = 0
    with zipfile.ZipFile(io.BytesIO(dati)) as z:
        for voce in z.infolist():
            parti = voce.filename.split("/", 1)  # GitHub mette tutto in "sbobina-main/"
            if len(parti) < 2 or not parti[1] or voce.is_dir() or parti[1] in DA_NON_TOCCARE:
                continue
            dest = (cartella / parti[1]).resolve()
            if cartella not in dest.parents:  # sicurezza: niente file fuori dalla cartella
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(voce))
            permessi = (voce.external_attr >> 16) & 0o777
            if os.name != "nt" and permessi & 0o111:  # Mac: Installa.command resta eseguibile
                os.chmod(dest, permessi)
            n += 1
    # se la nuova versione richiede componenti nuovi, li installa (se ci sono già non fa nulla)
    if sys.platform == "darwin":
        uv = cartella / "strumenti" / "uv"
        py = cartella / ".venv" / "bin" / "python"
    else:
        uv = cartella / "strumenti" / "uv.exe"
        py = cartella / ".venv" / "Scripts" / "python.exe"
    if uv.exists() and py.exists() and (cartella / "requisiti.txt").exists():
        avanzamento("Controllo i componenti...")
        subprocess.run([str(uv), "pip", "install", "--python", str(py), "-r", str(cartella / "requisiti.txt")],
                       cwd=str(cartella), capture_output=True, creationflags=NO_WINDOW)
    return n
