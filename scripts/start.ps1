$root = Split-Path $PSScriptRoot -Parent
Get-Content "$root\.env" | % { if ($_ -match '^([^#=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1],$matches[2]) } }
Write-Host "Inicie Apache y MySQL desde el panel de XAMPP. API en http://127.0.0.1:8000  (UI directa)  |  Apache: http://localhost:8080 si activó el vhost."
Push-Location "$root\backend"
& "$root\.venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8000
Pop-Location
