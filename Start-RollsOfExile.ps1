# Starts Rolls of Exile (formerly PoE2 Roller). On the first launch it finds Python (or downloads it from
# python.org if the computer has none), sets up the program's libraries, and then opens the program.
# Later launches skip all of that and just open the program.

$ErrorActionPreference = "Continue"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}
Add-Type -AssemblyName System.Windows.Forms

$AppDir       = $PSScriptRoot
$Script       = Join-Path $AppDir "poe2_roller.py"
$Root         = Join-Path $env:LOCALAPPDATA "PoE2Roller"
$PyHome       = Join-Path $Root "python"
$Venv         = Join-Path $Root "venv"
$InstallerUrl = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
$Packages     = @("pyautogui", "pyperclip", "pynput")

function Show-Message($text, $icon) {
    [System.Windows.Forms.MessageBox]::Show($text, "Rolls of Exile", "OK", $icon) | Out-Null
}

# True if this python can run the program (version 3.9 or newer, and tkinter is present).
function Test-Python($exe) {
    try {
        & $exe -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

# Looks for a usable Python: our own private copy first, then one already on the computer.
function Find-Python {
    $private = Join-Path $PyHome "python.exe"
    if ((Test-Path $private) -and (Test-Python $private)) { return $private }

    $py = Get-Command "py" -ErrorAction SilentlyContinue
    if ($py) {
        # Python's new install manager is called "py", too. With no Python on the computer it would ask here whether to get one, where nobody
        # sees the question, and wait for ever. (docs.python.org/3/using/windows.html, "Configuration")
        $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = "false"
        $env:PYTHON_MANAGER_CONFIRM = "false"
        try {
            $exe = (& py -3 -c "import sys; print(sys.executable)" 2>$null | Select-Object -First 1)
            if ($exe -and (Test-Path $exe) -and (Test-Python $exe)) { return $exe }
        } catch {}
    }

    $python = Get-Command "python" -ErrorAction SilentlyContinue
    # the Microsoft Store shortcut in WindowsApps is not a real Python
    if ($python -and ($python.Source -notlike "*\WindowsApps\*")) {
        if (Test-Python $python.Source) { return $python.Source }
    }
    return $null
}

function Install-Python {
    $answer = [System.Windows.Forms.MessageBox]::Show(
        "This program needs Python, which is not installed on this computer.`n`n" +
        "Download and install it now?`n`n" +
        "It is about 26 MB from python.org, is installed only for this program, " +
        "and does not need administrator rights.",
        "Rolls of Exile", "YesNo", "Question")
    if ($answer -ne "Yes") { exit 1 }

    New-Item -ItemType Directory -Force -Path $Root | Out-Null
    $installer = Join-Path $env:TEMP "python-3.12.10-amd64.exe"

    $ProgressPreference = "SilentlyContinue"   # the progress bar makes downloads very slow in Windows PowerShell 5.1
    Write-Host "Downloading Python 3.12.10 from python.org ..."
    Invoke-WebRequest -Uri $InstallerUrl -OutFile $installer -UseBasicParsing -ErrorAction Stop

    # Only run the installer if it is signed by the Python Software Foundation.
    $sig = Get-AuthenticodeSignature $installer
    $signer = ""
    if ($sig.SignerCertificate) { $signer = $sig.SignerCertificate.Subject }
    if ($sig.Status -ne "Valid" -or $signer -notmatch "Python Software Foundation") {
        Remove-Item $installer -Force -ErrorAction SilentlyContinue
        throw "The downloaded file was not signed by the Python Software Foundation, so it was not run."
    }

    Write-Host "Installing Python (this takes a minute or two) ..."
    $installArgs = @(
        "/quiet",
        "InstallAllUsers=0",
        ('TargetDir="{0}"' -f $PyHome),
        "PrependPath=0",
        "Include_launcher=0",
        "Include_test=0",
        "Include_pip=1",
        "Include_tcltk=1",
        "Shortcuts=0",
        "AssociateFiles=0"
    )
    $proc = Start-Process -FilePath $installer -ArgumentList $installArgs -Wait -PassThru
    Remove-Item $installer -Force -ErrorAction SilentlyContinue
    if ($proc.ExitCode -ne 0) {
        throw ("The Python installer did not finish (code " + $proc.ExitCode + ").")
    }
}

# Checks whether pypi.org (where pip downloads libraries from) can be reached, and says what it found.
function Test-PyPI {
    try {
        Invoke-WebRequest -Uri "https://pypi.org/simple/pyautogui/" -UseBasicParsing -TimeoutSec 15 -ErrorAction Stop | Out-Null
        return "This computer can open pypi.org, so something is blocking the installer itself (a proxy or security software)."
    } catch {
        return ("This computer could not reach pypi.org, the site the libraries come from: " + $_.Exception.Message)
    }
}

# Makes a private environment for the program's libraries and returns the pythonw.exe to run it with.
function Initialize-Environment($python) {
    $vpy  = Join-Path $Venv "Scripts\python.exe"
    $vpyw = Join-Path $Venv "Scripts\pythonw.exe"

    if (-not (Test-Path $vpyw)) {
        Write-Host "Setting up the program (first launch only) ..."
        New-Item -ItemType Directory -Force -Path $Root | Out-Null
        & $python -m venv $Venv | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Could not create the program's Python environment." }
    }

    & $vpy -c "import pyautogui, pyperclip, pynput" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { return $vpyw }

    # 1) libraries shipped next to this launcher (works with no internet)
    $wheels = Join-Path $AppDir "wheels"
    if (Test-Path -LiteralPath $wheels) {
        Write-Host "Installing the program's libraries from the included files ..."
        & $vpy -m pip install --disable-pip-version-check --quiet --no-index --find-links $wheels @Packages | Out-Null
        if ($LASTEXITCODE -eq 0) { return $vpyw }
        Write-Host "The included files did not work. Trying the internet instead ..."
    }

    # 2) download them
    Write-Host "Downloading the program's libraries ..."
    & $vpy -m pip install --disable-pip-version-check --quiet --retries 2 --timeout 15 @Packages | Out-Null
    if ($LASTEXITCODE -eq 0) { return $vpyw }

    $found = Test-PyPI
    throw ("The program's libraries could not be downloaded.`n`n" + $found + "`n`n" +
           "What usually fixes this:`n" +
           "- turn off any VPN`n" +
           "- try another network, such as a phone hotspot`n" +
           "- allow pypi.org and files.pythonhosted.org in your antivirus (Python's own libraries come from there)`n`n" +
           "Then open the launcher again. It carries on where it stopped.`n" +
           "If it keeps failing, ask for the offline version or the single .exe, which need no downloads.")
}

# One more library, for the damage check on the Build page. The program runs without it, so a failure never stops the start.
# Not there: it's tried once a week.
function Add-DamageCheck {
    $vpy = Join-Path $Venv "Scripts\python.exe"
    & $vpy -c "import lupa" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { return }
    $tried = Join-Path $Root "lupa_tried.txt"
    if ((Test-Path $tried) -and ((Get-Date) - (Get-Item $tried).LastWriteTime).TotalDays -lt 7) { return }
    Set-Content -Path $tried -Value "tried"
    Write-Host "Getting one more library, for the damage check ..."
    $wheels = Join-Path $AppDir "wheels"
    if (Test-Path -LiteralPath $wheels) {
        & $vpy -m pip install --disable-pip-version-check --quiet --no-index --find-links $wheels lupa 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return }
    }
    & $vpy -m pip install --disable-pip-version-check --quiet --retries 1 --timeout 15 --only-binary ":all:" lupa 2>$null | Out-Null
}

try {
    if (-not (Test-Path -LiteralPath $Script)) {
        throw "poe2_roller.py must be in the same folder as this launcher."
    }

    $pythonExe = Find-Python
    if (-not $pythonExe) {
        Install-Python
        $pythonExe = Find-Python
    }
    if (-not $pythonExe) { throw "Python could not be set up on this computer." }

    $pythonw = Initialize-Environment $pythonExe
    try { Add-DamageCheck } catch { }
    # Start-Process takes [ and ] in a folder's name for a search pattern. The program finds its files without starting in its folder.
    $startIn = $AppDir
    if ($startIn -match '[\[\]]') { $startIn = $Root }
    Start-Process -FilePath $pythonw -ArgumentList ('"{0}"' -f $Script) -WorkingDirectory $startIn
}
catch {
    Show-Message ("Could not start the program.`n`n" + $_.Exception.Message) "Error"
    exit 1
}
