@echo off
rem Avvia l'installazione di Sbobina (tutta in finestre, senza console)

rem Se Installa.bat e' stato aperto da dentro lo ZIP, accanto non ci sono gli altri file:
rem Windows ha estratto solo questo in una cartella temporanea.
if not exist "%~dp0setup.ps1" (
    powershell -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; [Windows.Forms.MessageBox]::Show('Prima estrai lo ZIP: clic con il tasto destro sul file ZIP, scegli ''Estrai tutto'' e poi apri Installa.bat dalla cartella estratta.' + [char]10 + [char]10 + 'Extract the ZIP first: right-click the ZIP file, choose ''Extract All'' and then open Installa.bat from the extracted folder.', 'Sbobina', 'OK', 'Warning')" >nul
    exit /b 1
)
start "" powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0setup.ps1"
