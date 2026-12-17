#!/bin/bash
# Installazione di Sbobina su Mac - fase 1 (come Installa.bat + setup.ps1 su Windows).
# Prepara un Python privato dentro questa cartella (con uv), installa i componenti
# e poi apre la procedura guidata grafica (installa_gui.py) per la scelta dei modelli.
# Non installa nulla nel sistema: per disinstallare basta cancellare la cartella
# (e l'app "Sbobina" sulla Scrivania).
# Avvio: doppio clic su Installa.command (la prima volta: clic destro > Apri, vedi README).

CARTELLA="$(cd "$(dirname "$0")" && pwd)"
cd "$CARTELLA" || exit 1

avviso() {  # finestra con un messaggio: avviso "testo" [critical|warning|informational]
    osascript -e "display alert \"Sbobina\" message \"$1\" as ${2:-warning}" >/dev/null 2>&1
}

# Se Installa.command è stato aperto senza estrarre lo ZIP, accanto non ci sono gli altri file
if [ ! -f "$CARTELLA/installa_gui.py" ] || [ ! -f "$CARTELLA/requisiti.txt" ]; then
    avviso "Prima estrai lo ZIP (doppio clic sul file ZIP) e poi apri Installa.command dalla cartella estratta.\n\nExtract the ZIP first (double-click the ZIP file), then open Installa.command from the extracted folder."
    exit 1
fi

LOG="$CARTELLA/installazione.log"
UV="$CARTELLA/strumenti/uv"
PY="$CARTELLA/.venv/bin/python"
export UV_PYTHON_INSTALL_DIR="$CARTELLA/python"   # Python privato di Sbobina
export UV_CACHE_DIR="$CARTELLA/.uv-cache"
export UV_PYTHON_PREFERENCE="only-managed"        # ignora eventuali altri Python del Mac
echo "=== Installazione $(date) ===" > "$LOG"

# --- scelta della lingua (Italiano / English) ---------------------------------------
# proposta: quella già scelta in passato, altrimenti la lingua del Mac
LINGUA=en
case "$(defaults read -g AppleLocale 2>/dev/null)" in it*) LINGUA=it ;; esac
if [ -f config.json ]; then
    salvata=$(grep -o '"lingua": *"[a-z]*"' config.json | grep -o '"[a-z]*"$' | tr -d '"')
    case "$salvata" in it|en) LINGUA="$salvata" ;; esac
fi
if [ "$LINGUA" = it ]; then PREDEFINITO=Italiano; else PREDEFINITO=English; fi
SCELTA=$(osascript -e "button returned of (display dialog \"Scegli la lingua dell'installazione\nChoose the setup language\" buttons {\"Italiano\", \"English\"} default button \"$PREDEFINITO\" with title \"Sbobina\")" 2>/dev/null)
case "$SCELTA" in
    Italiano) LINGUA=it ;;
    English) LINGUA=en ;;
    *) exit 0 ;;  # finestra chiusa: niente installazione
esac
echo "Lingua: $LINGUA" >> "$LOG"
L() { if [ "$LINGUA" = en ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

passo() { echo; echo "  ... $1"; echo "--> $1" >> "$LOG"; }
fatto() { echo "  ✔ $1"; echo "OK: $1" >> "$LOG"; }
errore() {
    echo "ERRORE: $1" >> "$LOG"
    echo; echo "  ✖ $1"
    avviso "$(L "Installazione non riuscita:\n$1\n\nControlla la connessione a Internet e riprova.\nDettagli in installazione.log." \
                 "Setup failed:\n$1\n\nCheck your Internet connection and try again.\nDetails in installazione.log.")" critical
    exit 1
}

clear
echo
echo "  $(L "Preparazione di Sbobina" "Preparing Sbobina")"
echo "  $(L "Preparo i componenti necessari. Non serve fare nulla: ci vuole qualche minuto." \
              "Preparing the components it needs. Nothing to do: it takes a few minutes.")"

# --- 1. uv: lo strumento che porta con sé il Python privato --------------------------
if [ -x "$UV" ]; then
    fatto "$(L "Strumento di installazione già presente" "Setup tool already present")"
else
    passo "$(L "Scarico lo strumento di installazione (uv)..." "Downloading the setup tool (uv)...")"
    # chip Apple (M1, M2...) o Intel: sysctl lo dice anche se il Terminale gira con Rosetta
    if [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then ARCH=aarch64; else ARCH=x86_64; fi
    TMP=$(mktemp -d)
    curl -fL --progress-bar -o "$TMP/uv.tar.gz" \
        "https://github.com/astral-sh/uv/releases/latest/download/uv-$ARCH-apple-darwin.tar.gz" \
        || errore "$(L "Download di uv non riuscito" "uv download failed")"
    tar -xzf "$TMP/uv.tar.gz" -C "$TMP" || errore "$(L "Archivio di uv danneggiato" "uv archive damaged")"
    mkdir -p "$CARTELLA/strumenti"
    mv "$TMP"/uv-*/uv "$UV" && chmod +x "$UV" || errore "$(L "uv non trovato nell'archivio" "uv not found in the archive")"
    rm -rf "$TMP"
    fatto "$(L "Strumento di installazione scaricato" "Setup tool downloaded")"
fi

# --- 2. Python privato + ambiente dell'app -------------------------------------------
if [ -x "$PY" ] && "$PY" -c "import tkinter" >> "$LOG" 2>&1; then
    fatto "$(L "Python privato già presente" "Private Python already present")"
else
    rm -rf "$CARTELLA/.venv"  # cartella spostata o danneggiata
    passo "$(L "Preparo il Python privato di Sbobina (circa 25 MB)..." "Preparing Sbobina's private Python (about 25 MB)...")"
    "$UV" venv "$CARTELLA/.venv" --python 3.12 >> "$LOG" 2>&1 \
        || errore "$(L "Preparazione di Python non riuscita" "Python setup failed")"
    [ -x "$PY" ] || errore "$(L "Python privato non trovato dopo la preparazione" "Private Python not found after setup")"
    fatto "$(L "Python privato pronto" "Private Python ready")"
fi

# --- 3. componenti dell'app ------------------------------------------------------------
if "$PY" -c "import faster_whisper, tkinterdnd2, markdown" >> "$LOG" 2>&1; then
    fatto "$(L "Componenti di Sbobina già installati" "Sbobina components already installed")"
else
    passo "$(L "Installo i componenti di Sbobina (trascrizione, finestra, PDF)..." \
               "Installing Sbobina's components (transcription, window, PDF)...")"
    "$UV" pip install --python "$PY" -r "$CARTELLA/requisiti.txt" >> "$LOG" 2>&1 \
        || errore "$(L "Installazione dei componenti non riuscita" "Component installation failed")"
    fatto "$(L "Componenti di Sbobina installati" "Sbobina components installed")"
fi
# (niente scheda NVIDIA sui Mac: la trascrizione usa il processore, gli appunti la GPU del chip Apple)

# --- 4. pulizia dei file temporanei di installazione -------------------------------------
[ -d "$UV_CACHE_DIR" ] && "$UV" cache clean >> "$LOG" 2>&1

# --- 5. procedura guidata (finestra) -----------------------------------------------------
echo
echo "  $(L "Pronto! Apro la procedura guidata..." "Ready! Opening the setup wizard...")"
nohup "$PY" "$CARTELLA/installa_gui.py" --lingua "$LINGUA" >> "$LOG" 2>&1 &
disown
echo "  $(L "Puoi chiudere questa finestra del Terminale." "You can close this Terminal window.")"
echo
