---
name: playwright-cli
description: Revisar una página web con el CLI pw-ia (Playwright) — captura de pantalla en escritorio y móvil 390px, volcado de consola/errores JS, y flujos con login. Úsalo cuando haya que ver cómo queda una UI, confirmar un cambio visual en el navegador, o recoger errores de consola de una página local o remota.
---

# playwright-cli — revisar UIs con `pw-ia`

`pw-ia` es un CLI de Playwright compartido por todas las IAs (código en la
carpeta `playwright-cli/` de este repositorio).
Evita montar Playwright a mano cada vez que hay que ver una pantalla.

## Cuándo usarlo
- El user pide ver/confirmar un cambio visual («mira cómo queda», «sácame una captura»).
- Antes de decir «listo» en un cambio de UI: mirar la captura.
- Revisar una pantalla a 390px (móvil) y escritorio.
- Recoger errores de consola / peticiones fallidas de una página.

## Uso

Comando global `pw-ia` (si no está en el PATH de la sesión, usar
`node <ruta-del-repo>/playwright-cli/bin/pw-ia.mjs`):

```
pw-ia shot <url> --all --console --out <dir>      # PC + tablet + teléfono + consola
pw-ia shot <url> --full --wait "<selector>" --out <dir>
pw-ia console <url> --out <archivo.log>           # solo consola/errores
pw-ia flow <pasos.json> --out <dir>               # login y navegación (un tamaño)
pw-ia qc <pasos.json> --out <dir>                 # control de calidad: corre el flujo en PC, tablet y teléfono
```

Tamaños: `--pc` 1440×900, `--tablet` 820×1180, `--mobile` 390×844; `--both` (pc+teléfono),
`--all` (los tres), `--viewport <pc|tablet|phone>` fija uno.
Otras opciones: `--out` (carpeta/archivo), `--name` (base del PNG), `--full` (página
completa), `--wait` (selector CSS, o un número = ms), `--console`.
`qc` guarda cada tamaño en su subcarpeta (`<out>/pc`, `<out>/tablet`, `<out>/phone`).
Salida: PNG y, con `--console`, `<name>.console.log`. Guardar en una carpeta temporal,
no en el repo. Luego leer el PNG con la herramienta Read para verlo.

## Flujos con login (`flow`)

Archivo JSON (arreglo de pasos o `{ "viewport", "out", "steps":[...] }`):

```json
{ "goto": "http://127.0.0.1:8088/" }
{ "fill": "input[name=username]", "value": "${PW_USER}" }
{ "click": "button[type=submit]" }
{ "wait": "nav" }
{ "shot": "dashboard", "full": true }
{ "console": "dashboard" }
```

**Credenciales SIEMPRE por variables de entorno** (`${PW_USER}`, `${PW_PASS}`…), nunca
escritas en el JSON ni commiteadas.

## Al delegar UI a Codex / Antigravity
Incluir en el brief que usen `pw-ia shot/console` para capturar y revisar; el repo trae
su `AGENTS.md` con el mismo contrato.

## Instalación
En la carpeta `playwright-cli/` del repositorio, correr `install.ps1` (Windows) o
`install.sh` (Linux). Se instala una vez por máquina y baja Chromium.
