# Installazione di Sbobina - fase 1 (finestra di preparazione).
# Prepara un Python privato dentro questa cartella (con uv), installa i componenti
# e poi apre la procedura guidata grafica (installa_gui.py) per la scelta dei modelli.
# Non installa nulla nel sistema: per disinstallare basta cancellare la cartella.
# Avvio: doppio clic su Installa.bat
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$cartella = $PSScriptRoot
$log      = Join-Path $cartella "installazione.log"
$uv       = Join-Path $cartella "strumenti\uv.exe"
$vpy      = Join-Path $cartella ".venv\Scripts\python.exe"
$vpyw     = Join-Path $cartella ".venv\Scripts\pythonw.exe"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $cartella "python"   # Python privato di Sbobina
$env:UV_CACHE_DIR          = Join-Path $cartella ".uv-cache"
$env:UV_PYTHON_PREFERENCE  = "only-managed"                 # ignora eventuali altri Python del PC
"=== Installazione $(Get-Date) ===" | Out-File $log -Encoding utf8

# --- finestra ------------------------------------------------------------------
$form = New-Object Windows.Forms.Form
$form.Text = "Installazione di Sbobina"
$form.Size = New-Object Drawing.Size(560, 330)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false
$form.Font = New-Object Drawing.Font("Segoe UI", 10)
$icona = Join-Path $cartella "risorse\icona.ico"
if (Test-Path $icona) { $form.Icon = New-Object Drawing.Icon($icona) }

$titolo = New-Object Windows.Forms.Label
$titolo.Text = "Preparazione di Sbobina"
$titolo.Font = New-Object Drawing.Font("Segoe UI", 15, [Drawing.FontStyle]::Bold)
$titolo.ForeColor = [Drawing.Color]::FromArgb(26, 79, 139)
$titolo.Location = New-Object Drawing.Point(24, 18); $titolo.AutoSize = $true
$form.Controls.Add($titolo)

$sotto = New-Object Windows.Forms.Label
$sotto.Text = "Preparo i componenti necessari. Non serve fare nulla: ci vuole qualche minuto."
$sotto.Location = New-Object Drawing.Point(26, 58); $sotto.Size = New-Object Drawing.Size(500, 22)
$sotto.ForeColor = [Drawing.Color]::DimGray
$form.Controls.Add($sotto)

$stato = New-Object Windows.Forms.Label
$stato.Location = New-Object Drawing.Point(26, 100); $stato.Size = New-Object Drawing.Size(500, 24)
$form.Controls.Add($stato)

$barra = New-Object Windows.Forms.ProgressBar
$barra.Location = New-Object Drawing.Point(26, 128); $barra.Size = New-Object Drawing.Size(490, 22)
$form.Controls.Add($barra)

$passi = New-Object Windows.Forms.Label
$passi.Location = New-Object Drawing.Point(26, 162); $passi.Size = New-Object Drawing.Size(500, 100)
$passi.ForeColor = [Drawing.Color]::FromArgb(60, 60, 60)
$form.Controls.Add($passi)

$fatti = New-Object System.Collections.Generic.List[string]
function Aggiorna { [System.Windows.Forms.Application]::DoEvents() }
function Scrivi-Log($t) { $t | Out-File $log -Append -Encoding utf8 }
function Passo($testo) {
    $stato.Text = $testo; $barra.Style = "Marquee"; Scrivi-Log "--> $testo"; Aggiorna
}
function Fatto($testo) {
    $fatti.Add([string][char]0x2714 + "  " + $testo)
    $passi.Text = ($fatti | Select-Object -Last 5) -join "`n"; Scrivi-Log "OK: $testo"; Aggiorna
}

# esegue un programma senza finestra, mantenendo viva l'interfaccia
function Esegui($exe, [string[]]$argomenti) {
    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = ($argomenti | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join " "
    $psi.WorkingDirectory = $cartella  # sempre la cartella di Sbobina, da dovunque si avvii
    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
    $p = [Diagnostics.Process]::Start($psi)
    $out = $p.StandardOutput.ReadToEndAsync(); $err = $p.StandardError.ReadToEndAsync()
    while (-not $p.HasExited) { Aggiorna; Start-Sleep -Milliseconds 60 }
    $p.WaitForExit()
    Scrivi-Log ($out.Result + $err.Result)
    return $p.ExitCode
}

# scarica un file a pezzi, aggiornando la barra e la finestra dopo ogni pezzo
function Scarica($url, $dest) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $risposta = [Net.WebRequest]::Create($url).GetResponse()
    $totale = $risposta.ContentLength
    $da = $risposta.GetResponseStream()
    $a = [IO.File]::Create($dest)
    try {
        $buf = New-Object byte[] 262144
        $fatto = 0
        $barra.Style = "Continuous"; $barra.Value = 0
        while (($n = $da.Read($buf, 0, $buf.Length)) -gt 0) {
            $a.Write($buf, 0, $n)
            $fatto += $n
            if ($totale -gt 0) {
                $barra.Value = [Math]::Min(100, [int](100 * $fatto / $totale))
                $stato.Text = "Scarico lo strumento di installazione (uv): {0:N1} di {1:N1} MB" -f ($fatto / 1MB), ($totale / 1MB)
            }
            Aggiorna
        }
    } finally {
        $a.Close(); $da.Close(); $risposta.Close()
    }
    if ($totale -gt 0 -and $fatto -ne $totale) { throw "Download incompleto ($fatto di $totale byte)" }
}

function Prepara {
    # 1. uv: lo strumento che porta con sé il Python privato
    if (Test-Path $uv) { Fatto "Strumento di installazione già presente" }
    else {
        Passo "Scarico lo strumento di installazione (uv)..."
        New-Item -ItemType Directory -Force (Join-Path $cartella "strumenti") | Out-Null
        $zip = Join-Path $env:TEMP "sbobina-uv.zip"
        Scarica "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" $zip
        Expand-Archive $zip (Join-Path $cartella "strumenti") -Force
        Remove-Item $zip
        Fatto "Strumento di installazione scaricato"
    }

    # 2. Python privato + ambiente dell'app
    $ok = $false
    if (Test-Path $vpy) { $ok = (Esegui $vpy @("-c", "import tkinter")) -eq 0 }
    if ($ok) { Fatto "Python privato già presente" }
    else {
        $venv = Join-Path $cartella ".venv"
        if (Test-Path $venv) { Remove-Item -Recurse -Force $venv }  # cartella spostata o danneggiata
        Passo "Preparo il Python privato di Sbobina (circa 25 MB)..."
        if ((Esegui $uv @("venv", $venv, "--python", "3.12")) -ne 0) { throw "Preparazione di Python non riuscita" }
        if (-not (Test-Path $vpy)) { throw "Python privato non trovato dopo la preparazione" }
        Fatto "Python privato pronto"
    }

    # 3. componenti dell'app
    if ((Esegui $vpy @("-c", "import faster_whisper, tkinterdnd2, markdown")) -eq 0) {
        Fatto "Componenti di Sbobina già installati"
    } else {
        Passo "Installo i componenti di Sbobina (trascrizione, finestra, PDF)..."
        if ((Esegui $uv @("pip", "install", "--python", $vpy, "-r", (Join-Path $cartella "requisiti.txt"))) -ne 0) {
            throw "Installazione dei componenti non riuscita" }
        Fatto "Componenti di Sbobina installati"
    }

    # 4. scheda video NVIDIA: librerie per usare la VRAM nella trascrizione
    if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
        if ((Esegui $vpy @("-c", "import nvidia.cublas, nvidia.cudnn")) -eq 0) {
            Fatto "Supporto scheda video NVIDIA già installato"
        } else {
            Passo "Scheda NVIDIA trovata: installo il supporto GPU (circa 1 GB, qualche minuto)..."
            if ((Esegui $uv @("pip", "install", "--python", $vpy, "nvidia-cublas-cu12", "nvidia-cudnn-cu12==9.*")) -eq 0) {
                Fatto "Supporto scheda video NVIDIA installato"
            } else { Fatto "Supporto GPU non installato: Sbobina userà il processore" }
        }
    }

    # 5. pulizia dei file temporanei di installazione
    if (Test-Path $env:UV_CACHE_DIR) { Esegui $uv @("cache", "clean") | Out-Null }
    $barra.Style = "Continuous"; $barra.Value = 100
    $stato.Text = "Pronto! Apro la procedura guidata..."; Aggiorna
    Start-Sleep -Milliseconds 800
}

$form.Add_Shown({
    try {
        Prepara
        Start-Process $vpyw -ArgumentList ('"' + (Join-Path $cartella "installa_gui.py") + '"') -WorkingDirectory $cartella
        $form.Close()
    } catch {
        Scrivi-Log "ERRORE: $_"
        [Windows.Forms.MessageBox]::Show(
            "Installazione non riuscita:`n$_`n`nControlla la connessione a Internet e riprova.`nDettagli in installazione.log.",
            "Sbobina", "OK", "Error") | Out-Null
        $form.Close()
    }
})
[void]$form.ShowDialog()
