#!/bin/bash
# Mac: apre l'app (in alternativa all'app "Sbobina" sulla Scrivania)
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
    osascript -e 'display alert "Sbobina" message "Prima esegui Installa.command.\n\nRun Installa.command first." as warning' >/dev/null 2>&1
    exit 1
fi
nohup .venv/bin/python app.py >> app.log 2>&1 &
disown
