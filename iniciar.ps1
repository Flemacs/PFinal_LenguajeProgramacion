# Autor: Kevin Santiago Morales Zúñiga.
$ErrorActionPreference = 'Stop'

# El proceso de desarrollo debe servir recursos locales, aunque el entorno padre use DEBUG=release.
$env:DEBUG = 'True'
Set-Location -LiteralPath $PSScriptRoot
$pgCtl = 'C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe'

# Python y los datos locales se guardan fuera del código fuente.
$soporteLocal = Join-Path $env:LOCALAPPDATA 'PasteleriaLdP'
$datosPostgres = Join-Path $soporteLocal 'postgres'
$registroPostgres = Join-Path $soporteLocal 'runtime\postgres.log'

if (Test-Path -LiteralPath (Join-Path $datosPostgres 'PG_VERSION')) {
    & $pgCtl -D $datosPostgres status *> $null
    if ($LASTEXITCODE -ne 0) {
        & $pgCtl -D $datosPostgres -l $registroPostgres -o '-p 55432 -h 127.0.0.1' start
        if ($LASTEXITCODE -ne 0) {
            throw 'No se pudo iniciar PostgreSQL local.'
        }
    }
}

# Utiliza el entorno del proyecto o la instalación portátil disponible.
$pythonLocal = if (Test-Path '.venv\Scripts\python.exe') {
    '.\.venv\Scripts\python.exe'
} elseif (Test-Path (Join-Path $soporteLocal 'runtime\python\python.exe')) {
    Join-Path $soporteLocal 'runtime\python\python.exe'
} else {
    'python'
}

& $pythonLocal manage.py runserver 127.0.0.1:8000
