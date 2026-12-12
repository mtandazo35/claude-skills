# Skills para Claude Code

Una *skill* es una carpeta con instrucciones que enseñan a Claude Code a hacer un tipo de
trabajo. Aquí están las que uso yo, en español, y el programa que necesita una de ellas.

| Skill | Para qué sirve | Necesita |
|---|---|---|
| [`orquestar`](skills/orquestar/) | Claude planifica y revisa; Codex o Antigravity escriben el código | Python 3.10+, Git y al menos uno: Codex con su [plugin para Claude Code](https://github.com/openai/codex-plugin-cc), o Antigravity (`agy`) |
| [`claude-constructor`](skills/claude-constructor/) | Lo mismo, pero solo con modelos de Claude | Git |
| [`playwright-cli`](skills/playwright-cli/) | Ver una página web: capturas, errores y pruebas con login | Node.js 18+ y el programa [`pw-ia`](playwright-cli/) |

## Qué hace cada una

### orquestar

Sirve para trabajos grandes. Claude no escribe el código: lo reparte y lo controla.

1. Comprueba que todo esté listo: repo limpio, sesiones iniciadas y cuota disponible (`preflight.py`).
2. Divide el trabajo en tareas pequeñas y espera tu aprobación.
3. Encarga cada tarea a Codex o a Antigravity con todos los datos que necesita.
4. Revisa cada entrega y corre sus pruebas. Solo Claude puede darla por buena.
5. Guarda el avance, para poder retomarlo si se corta la sesión.
6. Trabaja en paralelo: mientras Codex construye una tarea, Claude revisa la anterior, y las tareas que no
   dependen entre sí van a la vez en worktrees separados. Avisa si otra sesión ya está gastando la misma cuota.
7. Al cerrar, `metricas.py` resume intentos y fallos de tus orquestaciones para ver dónde se pierde el tiempo.
8. Los constructores saben el estado del proyecto por `docs/estado.md` (sección «Estado actual», sin datos privados),
   que el `AGENTS.md` del repo les manda leer; el cierre de cada orquestación lo pone al día.

Los modelos permitidos están en `model-policy.json`. **Cámbialos por los que tengas en tu cuenta.**
Ese archivo no bloquea nada por sí solo: Claude lo sigue como instrucción.

Se usa así: `/orquestar agrega exportación a CSV en el módulo de reportes`

**Script de comprobación.** Antigravity no puede usar la terminal, salvo los comandos que le permitas.
Para que corra sus propias pruebas, copia
[`verificar-constructor.sh`](skills/orquestar/plantillas/verificar-constructor.sh) a la carpeta `scripts/`
de tu proyecto. Corre las pruebas de un módulo en Python, Go o Node:

```bash
bash scripts/verificar-constructor.sh calc
```

- Termina con `0` si las pruebas pasan, con `2` si no corrió ninguna y con otro número si fallan.
- En Windows necesita Git Bash.
- **No es una jaula de seguridad:** ejecuta en tu equipo las pruebas que escribió la IA. Úsalo en un
  equipo de desarrollo y no dejes que la IA modifique el script ni `package.json`.

### claude-constructor

Reparte el trabajo entre tres modelos de Claude:

- **Opus** planifica, revisa y hace los commits.
- **Haiku** (agente `explorador`) busca en el código y no modifica nada.
- **Sonnet** (agente `implementer`) escribe las tareas que tú aprobaste.

La primera vez copia los dos agentes a `.claude/agents/` del proyecto y agrega una sección a su `CLAUDE.md`.

Se usa así: `/claude-constructor corrige la validación del formulario de clientes`

### playwright-cli

Permite que Claude vea una página antes de decir que un cambio visual está listo. Usa el programa
`pw-ia`, que está en la carpeta [`playwright-cli/`](playwright-cli/):

| Comando | Qué hace |
|---|---|
| `pw-ia shot <url>` | Toma capturas en PC, tablet o teléfono |
| `pw-ia console <url>` | Muestra los errores y mensajes de la consola |
| `pw-ia flow <pasos.json>` | Sigue unos pasos: entrar, escribir, hacer clic, capturar |
| `pw-ia qc <pasos.json>` | Repite esos pasos en PC, tablet y teléfono |

Dos advertencias:

- Los usuarios y contraseñas van en variables de entorno, nunca dentro del archivo de pasos.
- `pw-ia` acepta certificados HTTPS no válidos, para poder revisar páginas de prueba. No lo uses
  con contraseñas reales en redes en las que no confíes.

Codex y Antigravity también pueden usar `pw-ia`: ver [`AGENTS.md`](playwright-cli/AGENTS.md).

## Instalación

Descarga el repositorio:

```bash
git clone https://github.com/mtandazo35/claude-skills.git
cd claude-skills
```

Copia las skills. Si ya tienes una con el mismo nombre, guárdala antes: se sobrescribe.

```bash
# Linux, macOS o Git Bash
mkdir -p ~/.claude/skills
cp -r skills/* ~/.claude/skills/
```

```powershell
# Windows (PowerShell)
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force skills\* "$HOME\.claude\skills\"
```

Para usar `playwright-cli`, instala también `pw-ia` (descarga Chromium):

```bash
cd playwright-cli
./install.sh      # Windows: ./install.ps1
```

Abre una sesión nueva de Claude Code y escribe `/` para ver las skills.

## Antes de usarlas

Son instrucciones pensadas para mi forma de trabajar: textos en español, nada se construye sobre
`main` y todo plan se aprueba antes de empezar. Léelas y ajústalas a la tuya.

## Licencia

[MIT](LICENSE)
