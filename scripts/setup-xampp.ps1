# Uso: .\scripts\setup-xampp.ps1 -XamppRoot "C:\xampp"
param([string]$XamppRoot = "C:\xampp")
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$mysql = Join-Path $XamppRoot "mysql\bin\mysql.exe"
if (-not (Test-Path $mysql)) { throw "No se encontró $mysql. Verifique -XamppRoot y que MySQL/MariaDB esté instalado." }
Write-Host "1/4 Entorno virtual Python"
python -m venv "$root\.venv"
& "$root\.venv\Scripts\pip.exe" install -r "$root\backend\requirements.txt"
if ($LASTEXITCODE) { throw "Falló pip install" }
if (-not (Test-Path "$root\.env")) {
  Copy-Item "$root\.env.example" "$root\.env"
  $app = -join ((48..57)+(97..122) | Get-Random -Count 24 | % {[char]$_})
  $sec = -join ((48..57)+(97..122) | Get-Random -Count 48 | % {[char]$_})
  (Get-Content "$root\.env") -replace "CAMBIAR_POR_UN_VALOR_LARGO_ALEATORIO",$sec -replace "paladar_app:CAMBIAR",("paladar_app:"+$app) | Set-Content "$root\.env"
  Write-Host "2/4 .env creado con secretos aleatorios (no se sube a Git)."
  $sql = "CREATE DATABASE IF NOT EXISTS paladar_inka CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; CREATE USER IF NOT EXISTS 'paladar_app'@'127.0.0.1' IDENTIFIED BY '$app'; GRANT ALL ON paladar_inka.* TO 'paladar_app'@'127.0.0.1'; FLUSH PRIVILEGES;"
  Write-Host "3/4 Creando BD y usuario (root de XAMPP sin contraseña por defecto; si tiene, se la pedirá)"
  & $mysql -u root -p -e $sql
  if ($LASTEXITCODE) { throw "No se pudo crear la BD" }
}
Write-Host "4/4 Datos demo (muestra las contraseñas una sola vez)"
Get-Content "$root\.env" | % { if ($_ -match '^([^#=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1],$matches[2]) } }
Push-Location "$root\backend"; & "$root\.venv\Scripts\python.exe" -m app.seed; Pop-Location
Write-Host "Listo. Ejecute .\scripts\start.ps1"
