# Builds the React frontend (if needed) and starts PROJECT ECHO as a single unified server on http://127.0.0.1:8000
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Test-Path "$root\frontend\dist\index.html")) {
    Push-Location "$root\frontend"
    npm run build
    Pop-Location
}
Set-Location "$root\backend"
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
