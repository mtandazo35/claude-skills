# Instala pw-ia en Windows: dependencias + Chromium + comando global.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
npm install
npx playwright install chromium
npm link
Write-Host ''
Write-Host 'pw-ia instalado. Prueba:  pw-ia shot https://example.com --out out'
Write-Host "Si 'pw-ia' no se encuentra, usa:  node `"$PSScriptRoot\bin\pw-ia.mjs`" --help"
