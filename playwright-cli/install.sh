#!/usr/bin/env bash
# Instala pw-ia en Linux/VM: dependencias + Chromium + comando global.
set -euo pipefail
cd "$(dirname "$0")"
npm install
npx playwright install --with-deps chromium
npm link 2>/dev/null || sudo npm link
echo ''
echo "pw-ia instalado. Prueba:  pw-ia shot https://example.com --out out"
echo "Si 'pw-ia' no se encuentra, usa:  node \"$(pwd)/bin/pw-ia.mjs\" --help"
