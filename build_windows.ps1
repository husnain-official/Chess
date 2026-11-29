$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $python)) {
    throw "Expected the project virtual environment at: $python"
}

Push-Location $projectRoot
try {
    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --windowed `
        --name Tabiya `
        --paths . `
        --hidden-import Engine.resources `
        --hidden-import resource_paths `
        --add-data "Assets;Assets" `
        --add-data "Front_end/Assets;Front_end/Assets" `
        Game_loop/main.py
}
finally {
    Pop-Location
}
