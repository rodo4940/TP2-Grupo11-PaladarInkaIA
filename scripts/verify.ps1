# Verificación completa en su PC (requiere setup-xampp.ps1 hecho y venv creado)
$root = Split-Path $PSScriptRoot -Parent
& "$root\.venv\Scripts\python.exe" "$root\scripts\evidence.py"
if ($LASTEXITCODE) { Write-Host "FALLARON PRUEBAS: revise evidence\pytest_output.txt y envíelo"; exit 1 }
Write-Host "Pruebas OK. Evidencias en evidence\ (manifest.json con SHA-256)."
