param([string]$PythonPath = '')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    if (-not $PythonPath) {
        $candidate = Get-ChildItem "$env:LOCALAPPDATA\Python\pythoncore-*\python.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($candidate) { $PythonPath = $candidate.FullName }
        else { throw 'Python not found. Install Python, then rerun with -PythonPath pointing to python.exe.' }
    }
    & $PythonPath -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment.' }
}
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$ollamaPath = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
if (-not (Test-Path $ollamaPath)) {
    winget install --id Ollama.Ollama --exact --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw 'Ollama installation failed.' }
}
try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5 }
catch {
    Start-Process -FilePath $ollamaPath -ArgumentList 'serve' -WindowStyle Hidden
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2; $ready = $true; break } catch {}
    }
    if (-not $ready) { throw 'Ollama did not start on localhost:11434.' }
}
$config = Get-Content config.json -Raw | ConvertFrom-Json
& $ollamaPath pull $config.model
if ($LASTEXITCODE -ne 0) { throw 'Model download failed.' }
& '.\.venv\Scripts\python.exe' fortress_ai.py --check
if ($LASTEXITCODE -ne 0) { throw 'Read-only checks failed. Launch DFHack with a loaded fortress and retry Check Setup.cmd.' }
Write-Host 'Setup complete. Open Start Steward.cmd for read-only proposals.'
