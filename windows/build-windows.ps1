$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install --upgrade pip
pip install -r windows\requirements-windows.txt

pyinstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name "ClipVault-Windows" `
  --hidden-import "pystray._win32" `
  desktop\clipvault_desktop.py

Write-Host ""
Write-Host "Built dist\ClipVault-Windows.exe"
