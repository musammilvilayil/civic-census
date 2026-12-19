# Checks this computer, installs whatever is missing, then runs the platform.
# Started by setup.bat. Safe to run again: finished steps are skipped.
param([switch]$CheckOnly)

$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
$venv = Join-Path $root 'backend\.venv'
$venvPython = Join-Path $venv 'Scripts\python.exe'

function Write-Step($text) { Write-Host ''; Write-Host "== $text" -ForegroundColor Cyan }
function Write-Ok($text) { Write-Host "   OK  $text" -ForegroundColor Green }
function Stop-Setup($text) { Write-Host ''; Write-Host "SETUP STOPPED: $text" -ForegroundColor Red; exit 1 }

# A program installed a moment ago is not on this window's PATH until it is re-read.
function Update-SessionPath {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

function Install-WithWinget($id, $name, $manual) {
    if ($CheckOnly) { Write-Host "   MISSING  $name" -ForegroundColor Yellow; return }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Stop-Setup "$name is missing. Install it from $manual and run setup.bat again." }
    Write-Host "   Installing $name. Answer Y or Yes if Windows asks." -ForegroundColor Yellow
    winget install --id $id --exact --source winget
    Update-SessionPath
}

function Find-Python {
    $candidates = @()
    foreach ($v in '3.12', '3.13', '3.11', '3.10') {
        if (Get-Command py -ErrorAction SilentlyContinue) { $candidates += , @('py', "-$v") }
    }
    $candidates += , @('python')
    foreach ($v in '312', '313', '311', '310') {
        $candidates += , @("$env:LOCALAPPDATA\Programs\Python\Python$v\python.exe")
    }
    foreach ($c in $candidates) {
        $exe = $c[0]
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $pre = @($c | Select-Object -Skip 1)
        # prints the real path only for 64-bit Python 3.10 to 3.13
        $found = & $exe @pre -c "import sys; print(sys.executable) if (3,10) <= sys.version_info[:2] <= (3,13) and sys.maxsize > 2**32 else None" 2>$null
        if ($LASTEXITCODE -eq 0 -and $found -and (Test-Path $found)) { return $found }
    }
}

function Test-Node {
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { return $false }
    $v = [version]((node -v).TrimStart('v'))
    return ($v.Major -eq 20 -and $v.Minor -ge 19) -or ($v.Major -eq 22 -and $v.Minor -ge 12) -or ($v.Major -ge 23)
}

function Test-VcRuntime {
    (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue).Installed -eq 1
}

# The website is rebuilt when it is missing or older than its source (after an update).
function Test-SiteBuilt {
    $built = Join-Path $root 'frontend\dist\index.html'
    if (-not (Test-Path $built)) { return $false }
    $sources = @(Get-ChildItem (Join-Path $root 'frontend\src') -Recurse -File) + (Get-Item (Join-Path $root 'frontend\index.html'), (Join-Path $root 'frontend\package-lock.json'))
    $newest = ($sources | Measure-Object LastWriteTimeUtc -Maximum).Maximum
    return (Get-Item $built).LastWriteTimeUtc -ge $newest
}

Update-SessionPath
$env:PYTHONWARNINGS = 'ignore::FutureWarning'
Write-Host 'Civic Intelligence Platform - setup and run' -ForegroundColor White

Write-Step '1/5  Python'
$python = Find-Python
if (-not $python) {
    Install-WithWinget 'Python.Python.3.12' 'Python 3.12' 'https://www.python.org/downloads/'
    $python = Find-Python
}
if ($python) { Write-Ok $python } elseif (-not $CheckOnly) { Stop-Setup 'Python 3.12 is still not found. Restart the computer and run setup.bat again.' }

Write-Step '2/5  Microsoft Visual C++ runtime (needed by the AI)'
if (-not (Test-VcRuntime)) { Install-WithWinget 'Microsoft.VCRedist.2015+.x64' 'Visual C++ runtime' 'https://aka.ms/vs/17/release/vc_redist.x64.exe' }
if (Test-VcRuntime) { Write-Ok 'installed' } elseif (-not $CheckOnly) { Stop-Setup 'The Visual C++ runtime did not install.' }

Write-Step '3/5  Python packages (first time: large download, 5 to 15 minutes)'
$requirements = Join-Path $root 'backend\requirements.txt'
$marker = Join-Path $venv '.ready'
$wanted = (Get-FileHash $requirements -Algorithm SHA256).Hash
$works = $false
if (Test-Path $venvPython) {
    & $venvPython -c "import sys" 2>$null
    $works = $LASTEXITCODE -eq 0
}
if ($works -and (Test-Path $marker) -and ((Get-Content $marker -Raw).Trim() -eq $wanted)) {
    Write-Ok 'already installed'
} elseif ($CheckOnly) {
    Write-Host '   MISSING  Python packages' -ForegroundColor Yellow
} else {
    # A .venv copied from another computer does not run, so it is made again.
    if ((Test-Path $venv) -and -not $works) { Remove-Item $venv -Recurse -Force }
    if (-not (Test-Path $venvPython)) { & $python -m venv $venv }
    if (-not (Test-Path $venvPython)) { Stop-Setup 'Could not create the Python environment.' }
    & $venvPython -m pip install --disable-pip-version-check -r $requirements
    if ($LASTEXITCODE -ne 0) { Stop-Setup 'Package install failed. Check the internet connection and run setup.bat again.' }
    Set-Content $marker $wanted
    Write-Ok 'installed'
}

Write-Step '4/5  Website'
if (Test-SiteBuilt) {
    Write-Ok 'already built'
} else {
    if (-not (Test-Node)) { Install-WithWinget 'OpenJS.NodeJS.LTS' 'Node.js' 'https://nodejs.org/' }
    if (-not $CheckOnly) {
        if (-not (Test-Node)) { Stop-Setup 'Node.js 22 or newer is needed. Update it from https://nodejs.org/ and run setup.bat again.' }
        Push-Location (Join-Path $root 'frontend')
        npm.cmd ci --no-audit --no-fund
        if ($LASTEXITCODE -eq 0) { npm.cmd run build }
        $failed = $LASTEXITCODE -ne 0
        Pop-Location
        if ($failed) { Stop-Setup 'The website did not build. Read the message above.' }
        Write-Ok 'built'
    }
}

if ($CheckOnly) { Write-Host ''; Write-Host 'Check finished. Nothing was changed.'; exit 0 }

Write-Step '5/5  AI models (first time: about 630 MB)'
Push-Location (Join-Path $root 'backend')
$mode = & $venvPython -c "from app import ai; print(ai.load())" | Select-Object -Last 1
if ($mode -eq 'off' -or -not $mode) {
    Write-Host '   The AI models did not load. The platform still runs; reports go to manual review.' -ForegroundColor Yellow
} else {
    Write-Ok "ready ($mode)"
}

& $venvPython run.py
$code = $LASTEXITCODE
Pop-Location
exit $code
