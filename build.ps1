$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw "Python was not found in PATH."
}

& $python.Source -m PyInstaller --version *> $null
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller is not installed. Run: python -m pip install pyinstaller"
}

& $python.Source -m PyInstaller --noconfirm --clean QuickResize.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

$exe = Join-Path $PSScriptRoot "dist\QuickResize.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "Build finished but $exe was not found."
}

$sizeMb = [math]::Round((Get-Item -LiteralPath $exe).Length / 1MB, 2)
Write-Host "Built: $exe ($sizeMb MB)"
