# AGENTS.md — pw-ia

Protocolo para IAs constructoras (Codex, Antigravity) que trabajen en ESTE repo o que
necesiten revisar una UI en cualquier otro repo.

## Qué es

`pw-ia` es un CLI de Playwright para revisar páginas: captura (escritorio y móvil 390px),
volcado de consola/errores JS, y flujos con login por pasos JSON.

## Cómo usarlo para revisar una UI

```bash
pw-ia shot <url> --both --console --out out        # escritorio + móvil + consola
pw-ia console <url> --out out/consola.log           # solo consola/errores
pw-ia flow pasos.json --out out/flujo               # login y navegación
```

- Credenciales SIEMPRE por variables de entorno (`${PW_USER}`, `${PW_PASS}`…), nunca
  escritas en el JSON de pasos ni commiteadas.
- La salida (PNG y `.console.log`) va a `out/` (ignorada por git).

## Si editas este repo

- Escribe archivos solo con la herramienta de parches (UTF-8 sin BOM, LF). No uses
  comandos de shell para crear archivos.
- `bin/pw-ia.mjs` es ESM (Node ≥ 18, usa `node:util` parseArgs). Una sentencia por línea,
  imita el estilo del archivo.
- No agregues dependencias salvo que se pida; la única es `playwright`.
- Prueba con `node bin/pw-ia.mjs --help` y una captura real contra `https://example.com`.
