# pw-ia — Playwright CLI para las IAs

Herramienta de línea de comandos para que **cualquier IA** (Claude Code, Codex,
Antigravity/Gemini) revise páginas web sin montar un proyecto Playwright cada vez:

- **Capturas** de pantalla en **PC** (1440×900), **tablet** (820×1180) y **teléfono**
  (390×844): `--pc` / `--tablet` / `--mobile`, `--both` (pc+teléfono) o `--all` (los tres).
- **Consola y errores JS** de la página (console, pageerror, requestfailed).
- **Flujos con login**: pasos en JSON (ir, escribir, clic, esperar, capturar); las
  credenciales van por **variables de entorno**, nunca escritas en el archivo.
- **Control de calidad (`qc`)**: corre un flujo en los tres tamaños y guarda las
  capturas en una subcarpeta por tamaño.

El código es central (un repo, todas las máquinas lo clonan por git); los navegadores
de Playwright se instalan **por máquina**.

## Instalación

Clonar y ejecutar el instalador de la plataforma:

```powershell
# Windows
git clone https://github.com/mtandazo35/claude-skills.git
cd claude-skills/playwright-cli
./install.ps1
```

```bash
# Linux / VM
git clone https://github.com/mtandazo35/claude-skills.git
cd claude-skills/playwright-cli
./install.sh
```

El instalador hace `npm install`, baja Chromium (`playwright install chromium`) y crea
el comando global `pw-ia` (`npm link`). Si `pw-ia` no queda en el PATH, se usa igual con
`node <repo>/bin/pw-ia.mjs`.

## Uso

```bash
# Captura escritorio + móvil, con consola
pw-ia shot http://127.0.0.1:8088/ --both --console --out out

# Página completa (scroll) esperando a que aparezca un selector
pw-ia shot http://127.0.0.1:5173/ --full --wait "table" --out out

# Solo volcar consola y errores
pw-ia console http://127.0.0.1:8088/ --out out/consola.log

# Flujo con login (credenciales por entorno)
$env:PW_TENANT="miempresa"; $env:PW_USER="admin"; $env:PW_PASS="***"
pw-ia flow examples/login-flow.json --out out/login

# Control de calidad en PC + tablet + telefono (una carpeta por tamano)
pw-ia qc examples/qc-panel.json --out qc/panel
```

Ver todas las opciones: `pw-ia --help`.

### Pasos de `flow` (JSON)

Arreglo de pasos, o `{ "viewport": "desktop|mobile", "out": "dir", "steps": [...] }`:

| Paso | Qué hace |
|---|---|
| `{ "goto": "url" }` | navega a la URL |
| `{ "fill": "sel", "value": "x" }` | escribe en el campo; `${VAR}` = variable de entorno |
| `{ "click": "sel" }` | clic en el selector |
| `{ "press": "Enter" }` | tecla |
| `{ "wait": "sel" }` | espera un selector; un número = milisegundos |
| `{ "shot": "nombre", "full": true }` | captura a `nombre.png` |
| `{ "console": "nombre" }` | vuelca consola/errores a `nombre.console.log` |

## Para las IAs (todas)

- **Claude Code**: skill `playwright-cli` en `~/.claude/skills/` (apunta a este CLI).
- **Codex / Antigravity**: cuando se les delega una tarea de UI, el brief indica que
  usen `pw-ia` para captura y consola (ver `AGENTS.md`).

Regla de seguridad: las credenciales **siempre** por variables de entorno
(`${PW_USER}`…); nunca escritas en los archivos de pasos ni commiteadas.
