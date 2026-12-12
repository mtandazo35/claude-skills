---
name: orquestar
description: Claude orquesta y delega la construcción a Codex (plugin codex) o a Antigravity (agy, modelos Gemini y otros). Úsala cuando el user diga "/orquestar", "que Codex lo construya", "Claude orquesta", "reparte el trabajo entre Codex y Antigravity" o pida implementar algo grande por tareas.
argument-hint: "[qué construir] [--builder codex|agy|auto] [--model <modelo>] [--effort <nivel>]"
---

# /orquestar — Claude planifica y revisa; Codex y Antigravity construyen

Claude **no escribe el código de las tareas**: lo diseña, lo reparte, lo revisa, lo prueba y lo commitea.
Los constructores escriben. Todo el texto visible al user va en español.

Petición del user: $ARGUMENTS

## 0. Precondiciones (si una falla: parar y decirlo)

**Primero, un solo comando** desde la raíz del repo (solo lectura, no gasta créditos):

```
python <carpeta-de-esta-skill>/preflight.py [--codex] [--agy] [--sin-cuota]
```

Comprueba los puntos 1, 2, 4 y 5 de abajo, la cuota de Codex (ventana de 5 h contra el umbral de `model-policy.json`), la
cuota de Gemini (`agy /usage`, 0 turnos), `RESOURCE_EXHAUSTED` en el último log de agy, si hay una orquestación a medias
(§ 2 sexies), los trabajos de Codex que ya corren en este u otros árboles (§2 bis-c), si `docs/estado.md` falta o
quedó viejo y si existen las reglas globales de los constructores (§0.4). `PREFLIGHT: BLOQUEADO` = alguna FALLA: parar y decirla. Los AVISO se le cuentan al user en una línea.
Lo que el script ya comprobó no se vuelve a comprobar a mano.

1. El cwd es un repo de código, no uno de solo documentación.
2. `git status --porcelain` vacío. Si hay cambios sin commitear: parar y preguntar.
3. Crear rama de trabajo `orq/<tema-corto>` desde la rama actual. Nunca construir sobre `main`.
4. **El repo tiene `AGENTS.md` con el protocolo de trabajo de los constructores.** Codex lo lee solo al iniciar cada sesión
   (por eso cada bloque nuevo va con `--fresh` si el protocolo cambió); a Antigravity se le dice en el brief «lee AGENTS.md».
   Si falta, crearlo ANTES de lanzar nada con, como mínimo:
   - **primera regla:** «Antes de empezar, lee la sección *Estado actual* de `docs/estado.md` y, si existe, `docs/mapa.md`»
     (el preflight avisa si falta; ver §2 ter, «Estado del proyecto»);
   - escribir archivos SOLO con la herramienta de parches, nunca con comandos de PowerShell (BOM, CRLF y tildes → `?`);
   - UTF-8 sin BOM y LF, y la comprobación con `bash -c "… | xargs file"` + búsqueda de tildes perdidas antes de entregar;
   - estilo (una sentencia por línea, formato del lenguaje, comentarios, mensajes concretos, imitar el archivo modelo);
   - leer las firmas reales antes de llamar, buscar que un nombre no exista ya (incluidos los `_test`);
   - límites: solo los archivos permitidos, sin git, sin dependencias, sin bases reales ni Docker;
   - todas las pruebas pedidas en la misma vuelta; formato del informe con el **estado en la primera línea**
     (`ESTADO: COMPLETED | INCOMPLETE | FAILED | BLOCKED | QUOTA_EXCEEDED | TIMEOUT`, ver §5);
   - el constructor nunca escribe «VERIFIED»: eso solo lo declara Claude tras su revisión (§6).
   Cada fallo nuevo de un constructor se añade a `AGENTS.md` (no solo al brief): así no se repite en la siguiente sesión.
   **Reglas globales:** además del `AGENTS.md` del repo, Codex lee `~/.codex/AGENTS.md` y Antigravity `~/.gemini/AGENTS.md`
   en cada sesión. Pon ahí tus reglas generales para constructores (estilo, codificación, datos de ejemplo, pruebas,
   interfaz), sin servidores, IPs ni clientes: se envían a OpenAI y a Google. Una regla general nueva para los
   constructores se agrega ahí, no en cada repo. Lo que esos archivos ya dicen, el brief no lo repite.
5. Constructores disponibles (comprobar solo los que se vayan a usar):
   - **Codex**: `codex login status` → debe decir `Logged in`. Si no: pedir `/codex:setup`.
   - **Antigravity**: localizar el binario (ver §4) y correr `agy models`. Si pide sign-in: decir
     al user que abra una terminal y ejecute `agy` una vez para iniciar sesión. Sin sesión, no hay agy.

## 1. Plan (Claude) → aprobación del user

Leer el código necesario y partir el trabajo en **tareas pequeñas y verificables**. Cada tarea:

```
T<n> — <título>
Constructor: codex | agy:<modelo> | claude      (ver §2)
Archivos: <lista exacta que puede tocar>
Depende de: <T<m>, … | ninguna>                 (ver §3 bis)
Árbol: principal | worktree propio               (ver §3 bis)
Hacer: <qué, con criterio concreto>
NO tocar: <archivos/zonas prohibidas>
Aceptación: <comando de prueba o comprobación observable>
```

Al final del plan, una línea con las **oleadas**: grupos de tareas que pueden ir a la vez porque no dependen entre sí
y sus listas de `Archivos` no se cruzan (p. ej. `Oleada 1: T1 ∥ T2 ∥ T3 · Oleada 2: T4 · Oleada 3: T5 ∥ T6`).

Presentar el plan completo y **esperar aprobación**. No lanzar ningún constructor antes.

## 2. Elegir constructor por tarea (`--builder auto`, por defecto)

| Tarea | Constructor |
|---|---|
| Cambio de 1-2 líneas, renombre, ajuste trivial | **claude** (delegar cuesta más que hacerlo) |
| Implementación acotada, lógica, bugs, tests, refactor en pocos archivos | **codex** |
| Diseño UX/UI, especificaciones de pantallas y componentes, revisión visual | **agy** con `gemini-4-hydrogen-medium`; en prueba, también Neon/Carbon/Orchestrator `medium` (§2 quater) |
| Tarea mecánica y rápida | **codex** con `gpt-6-luna` + `low`, o **agy** con `gemini-4-hydrogen-low` |

- Si el user fija `--builder` o `--model`, se respeta tal cual.
- Los nombres de modelo de agy **se leen de `agy models` en cada sesión**; no inventarlos ni fijarlos.
- `--effort` NUNCA por encima de `medium`.
  Nunca usar `--dangerously-skip-permissions`, `--dangerously-bypass-approvals-and-sandbox` ni `--yolo`.
- **Fuente única de la política: `model-policy.json`, en la carpeta de esta skill** (modelos, esfuerzos, escalera, umbrales de
  cuota, flags prohibidos). La lee `preflight.py`. Si cambia la política, se cambia
  ese archivo y después estas tablas.

## 2 bis. Modelo y esfuerzo de Codex (OBLIGATORIO elegirlos según el uso)

**Regla: el modelo se ajusta al uso; no se usa el más potente porque la cuota se acaba.**
**Medir la TAREA, no el riesgo del negocio**: el riesgo lo
cubren el brief cerrado, la revisión y las pruebas de Claude; el modelo se elige por lo que Codex tiene que RESOLVER con el
encargo armado (rutas, ramas de lógica, concurrencia, archivos). Calibrar empezando por la tarea más simple con el modelo más
bajo y anotar modelo/esfuerzo/vueltas/causa de cada una. Empezar por el modelo y esfuerzo MÁS BAJOS que puedan con la tarea; subir un escalón solo si esa vuelta falló por falta de
capacidad (no por un brief incompleto). Antes de lanzar, mirar la cuota: `codex app-server` → `account/rateLimits/read`. Con la ventana de 5 h por encima del 70 %: bajar un escalón o esperar al reinicio y decírselo al user.

Modelos de la cuenta (ver `~/.codex/models_cache.json`): `gpt-6-luna` (rápido, barato), `gpt-6.1-terra`,
`gpt-6.2-astra` (EN PRUEBA, solo `low`), `gpt-6.1-sol` y `gpt-6-astra` (estos dos PROHIBIDOS).

**Política vigente:**
Codex usa **solo `gpt-6-luna` y `gpt-6.1-terra`**, con esfuerzo **`low` o `medium`, nunca más**. Luna es la primera opción;
Terra solo para un problema complejo y delimitado, o cuando Luna falló con un brief correcto. Si Terra no alcanza: partir la
tarea en bloques más chicos o que Claude haga una subtarea delimitada. **Nunca `sol` ni `astra` como respaldo.**

| Tarea | `--model` | `--effort` |
|---|---|---|
| Ediciones sencillas, repetitivas o una corrección ya diagnosticada | `gpt-6-luna` | `low` |
| Implementación normal con patrón y datos pegados: pantallas, CRUD, una ruta, pruebas, refactor acotado | `gpt-6-luna` | `medium` |
| **Prueba Astra ligero (desde 2026-12-11):** la implementación normal y lo complejo y delimitado van primero a Astra | `gpt-6.2-astra` | `low` (obligatorio) |
| Problema complejo y delimitado (varias piezas que interactúan, concurrencia), o lo que Luna no resolvió con un buen brief | `gpt-6.1-terra` | `medium` |
| Lo que Terra no resuelve | partir en bloques chicos o subtarea delimitada de Claude | — |
| Mecánico (renombrar, mover, formato) | lo hace Claude | — |

Bucle de errores: 1.er fallo → leer el error; 2.º fallo equivalente → cambiar de estrategia (brief, bloque más chico); 3.º →
parar y diagnosticar Claude. Nunca reintentar lo mismo ni subir de modelo sin conocer la causa. Antes de cada reintento,
**clasificar el fallo** (§ 2 quinquies): solo `CAPACIDAD` permite subir un escalón de modelo.

Al reanudar (`--resume-last`) se vuelven a pasar `--model` y `--effort` (no se heredan con seguridad).

**Reglas de la prueba Astra ligero (desde 2026-12-11; si no la quieres, vacía `codex.exigen_effort_low` y quita
`gpt-6.2-astra` de `codex.modelos_ok` en `model-policy.json`):**
- Solo `gpt-6.2-astra` y solo con `--effort low` explícito: sin el flag Codex tomaría el esfuerzo por defecto de
  `~/.codex/config.toml`. `gpt-6-astra` (sin .2) sigue prohibido, igual que sol.
- Mientras dura la prueba, las tareas de las filas «implementación normal» y «complejo y delimitado» se lanzan
  primero con Astra low. Las sencillas siguen con Luna low. Si Astra low falla por `CAPACIDAD`, el siguiente
  escalón es Terra medium; nunca Astra medium.
- Gasta más cuota que Luna: mirar la ventana de 5 h antes de cada lanzamiento y respetar los topes de
  `model-policy.json` (70 % solo, 50 % en paralelo).
- Anotar en `estado.json` modelo y esfuerzo de cada tarea; tras unas 10 tareas, comparar con `metricas.py`
  (limpias a la primera, vueltas, causa) contra Luna medium y llevarle el resultado al user.

## 2 bis-a. Reparto vigente

- **Codex** (Luna primero, Terra si hace falta; `medium` como máximo): API, servidor, lógica, pruebas, bugs. Es el constructor
  principal.
- **Gemini Hydrogen** (`gemini-4-hydrogen-low` / `-medium`): pantallas, UX/UI, accesibilidad, responsive y especificaciones de
  componentes. Para pantallas nuevas o importantes, Hydrogen hace antes una especificación UX corta; Codex Luna puede implementarla.
- **Claude**: plan, encargos, revisión (diff, pruebas, navegador a 390 px y escritorio), commits y lo trivial.
- Si Antigravity vuelve a mostrar `RESOURCE_EXHAUSTED`: las pantallas pasan a Claude y nunca se suple con Argon.
- **Prueba opcional:** Neon, Carbon y Orchestrator en `medium` entran en el
  reparto de pantallas junto a Hydrogen. Reglas de la prueba en §2 quater.

## 2 bis-b. Modelo de los subagentes de Claude

Los subagentes que lanza el orquestador (Agent) usan `model: "sonnet"` para revisión, búsqueda y respaldo, y `"haiku"` para
búsquedas mecánicas. Opus o Fable solo con autorización expresa del user. El modelo de la sesión principal lo elige el user
con `/model`: no se cambia por cuenta propia.

## 2 bis-c. Varias sesiones orquestando a la vez (la cuota es una sola)

Todas las sesiones (otras ventanas, otras máquinas con la misma cuenta, otros repos) gastan **la misma ventana de 5 h de Codex**. La tubería (§3) y las
oleadas (§3 bis) la consumen más rápido, y con varias sesiones el corte llega antes.

- `preflight.py` lista los trabajos de Codex que están corriendo (lee el registro del companion y confirma que el proceso
  siga vivo): `Codex en otro árbol` = otra sesión u otro worktree; `Codex en este árbol` = ya hay un constructor aquí, no
  lanzar otro. Repetir `preflight.py --codex` (es rápido con `--sin-cuota`) antes de cada oleada, no solo al empezar.
- Umbrales en `model-policy.json` → `codex.cuota_5h_paralelo_max_pct` (50) y `codex.trabajos_simultaneos_max` (3, sumando
  todas las sesiones).
- Con trabajos en otros árboles y la ventana de 5 h por encima del 50 %: **en esta sesión, un solo Codex a la vez** (sin
  tubería ni oleadas con Codex), y repartir:
  - mecánico o corrección ya diagnosticada → `gpt-6-luna` `low` o lo hace Claude;
  - pantallas y especificaciones UX → Hydrogen (si su cuota lo permite);
  - lo demás espera su turno. Decírselo al user en una línea («hay otra sesión usando Codex; voy de a una tarea»).
- Con 3 trabajos de Codex corriendo en total: no lanzar otro hasta que acabe uno; mientras, revisar, preparar briefs
  o hacer las tareas `claude`.
- Por encima del 70 % rige §2 bis (bajar un escalón o esperar el reinicio), haya o no otras sesiones.

## 2 ter. Cargar los datos en el encargo (no mandarlo a buscar)

Codex gasta su turno leyendo y corta a los ~60 s con el trabajo a medias. El brief lleva los datos YA extraídos por Claude:
1. **Objetivo en 2 líneas** y la lista exacta de archivos que puede crear/editar.
2. **Contrato pegado** (no «lee la sección 6»): las rutas, el JSON exacto de entrada y salida, los códigos de error y cuándo sale cada uno,
   copiados de la especificación/OpenAPI.
3. **Firmas reales pegadas** de lo que debe llamar (funciones, tipos, constantes) con su archivo, sacadas con `grep -n`.
4. **El fragmento del patrón a imitar pegado** (las 20-60 líneas clave), además de archivo:líneas.
5. Decisiones del user y trampas conocidas (memoria + `AGENTS.md`).
6. **Pruebas como lista numerada cerrada** (cada una con su entrada y su resultado esperado): el informe debe marcar cada número.
7. Criterio de «hecho»: los comandos que deben pasar.

### Kit de brief por módulo (para no investigar dos veces)

Los puntos 2 a 5 son lo que más cuesta armar, y casi siempre son los mismos para un módulo. Se guardan en el repo como
**kit de brief**, que dice *cómo sacar* los datos, no los datos copiados (el código copiado envejecería):

- Dónde: si el repo tiene `docs/mapa.md` → sección `## Kit de brief` al final de `docs/mapa/<grupo>.md` de ese módulo
  (así se actualiza junto con el mapa). Si no tiene mapa → `docs/agentes/kit-<modulo>.md`.
- Contenido, en este orden:
  1. **Contrato**: archivo de la especificación/OpenAPI y la sección o las rutas del módulo.
  2. **Firmas a pegar**: comandos listos, uno por línea, p. ej. `grep -n "^func (s \*Store)" api/internal/clientes/store.go`.
  3. **Patrón a imitar**: archivo + nombre de la función o el componente (no números de línea: cambian), y qué copiar de él.
  4. **Trampas del módulo**: las de la memoria y de `AGENTS.md` que aplican aquí (una línea cada una, con su porqué).
  5. **Pruebas**: el comando que prueba solo este módulo y qué corre en el sandbox del constructor y qué no.
  6. **Tamaño de bloque** que ha funcionado (p. ej. «una ruta + sus pruebas por vuelta; la capa SSH aparte»).
- Uso: antes de escribir un brief, leer el kit, correr sus comandos y pegar la salida. Sin kit: armar el brief como siempre
  y, en el mismo commit de la tarea, crear el kit con lo que se acaba de sacar (Claude ya lo tiene a mano).
- Mantenimiento: cada fallo `BRIEF` o `ENTORNO` añade la línea que faltó al kit del módulo, además de a `AGENTS.md` si es
  general. Un comando del kit que ya no devuelve nada se corrige en el acto.
- El kit es de Claude: no se manda al constructor tal cual; el brief lleva los datos ya extraídos.

### Estado del proyecto (`docs/estado.md`): lo que los constructores saben del proyecto

Los constructores no tienen la memoria de Claude. Lo que necesitan saber del proyecto para programar bien va en el repo,
en `docs/estado.md`, y su `AGENTS.md` les manda leerlo (§0.4):

- Arriba, `## Estado actual`, **~60 líneas como máximo**: qué módulos están hechos y cuáles en curso, decisiones vigentes
  del user, interruptores y lo que NO se toca, pendientes en el orden acordado. Debajo, el historial (fechado): el
  constructor lee solo la sección de arriba.
- **Nada privado:** ni IPs, ni servidores, ni clientes, ni credenciales, ni dónde está desplegado; todo eso se queda en
  la nota `project_<repo>.md` de la memoria (y lo que se lee de `docs/estado.md` se envía a OpenAI y a Google).
- Lo reescribe Claude en el cierre de cada orquestación (§7), en el mismo commit. Un estado viejo engaña peor que no
  tener ninguno: el preflight avisa si hay commits en `main` posteriores a su última actualización o si falta.
- Si el repo no lo tiene, se crea en el cierre de la orquestación en curso, con lo que esa sesión sabe del proyecto.

## 2 quater. Modelo, esfuerzo y permisos de Antigravity (`agy`) (OBLIGATORIO)

Modelos (ejemplo de `agy models`, 2026-12-03): `gemini-4-hydrogen-{low,medium,high,xhigh}` (el ligero),
`gemini-4-neon-*` y `gemini-4-carbon-*` (potentes), `gemini-pro-orchestrator*`, `claude-opus-5-5-*`, `claude-sonnet-5-5-*`. El sufijo del nombre ES el nivel de razonamiento; `--effort` se pasa igual.

**Misma regla: ajustar al uso, no el más potente.** Usar siempre `high` puede agotar la cuota semanal en un día. Antes de cada lanzamiento hay que buscar `RESOURCE_EXHAUSTED` en `~/.gemini/antigravity-cli/log/` (el
último `cli-*.log`). Si sale, no lanzar agy: pasar la tarea a Codex o hacerla Claude, y decírselo al user.

| Tarea | `--model` | `--effort` |
|---|---|---|
| Tarea mecánica o pieza chica con patrón exacto y datos pegados | `gemini-4-hydrogen-low` | `low` |
| Diseño UX/UI, pantalla o componente normal con el contrato pegado | `gemini-4-hydrogen-medium` | `medium` |
| **Prueba:** pantalla compleja o importante (varios estados, formularios con validación, tablas con muchas acciones) | `gemini-4-neon-medium` | `medium` |
| **Prueba:** especificación UX de un módulo, o pantalla con lógica de interfaz delicada | `gemini-4-carbon-medium` | `medium` |
| **Prueba:** bloque de varias pantallas relacionadas que se puede repartir | `gemini-pro-orchestrator` (Carbon) o `gemini-pro-orchestrator-neon` | `medium` (**obligatorio** pasarlo: sin el nivel en el nombre, el esfuerzo por omisión no se conoce) |
| Neon/Carbon en `low`, `high` o `xhigh`; `gemini-4-argon-*`; `gemini-pro-orchestrator-argon` | bloqueados por la política | — |
| Esfuerzo `high` o `xhigh` en cualquier modelo | prohibido | — |
| No usar para construir | `claude-*` (mismo origen que el orquestador: no aporta otra mirada) | — |

Gemini es el especialista de diseño (UX/UI, accesibilidad, responsivo, especificaciones de componentes); el código de
producción lo implementa preferentemente Codex. Si la cuota de Antigravity aprieta: análisis y especificaciones a Claude,
implementación a Codex.

**Reglas de la prueba Neon/Carbon/Orchestrator:**
- Mismo brief cerrado que con Hydrogen (datos pegados, pruebas numeradas, la línea de terminal prohibida): lo que se mide
  es el modelo, no un brief distinto.
- Anotar en `estado.json` el modelo exacto de cada tarea y cada intento: `metricas.py` compara «limpias al primer intento»
  y tiempos de Neon, Carbon, Orchestrator y Hydrogen. Con ~10 tareas por modelo, informar al user y decidir si se quedan.
- Cuota: gastan más que Hydrogen. Si la ventana semanal de Gemini (`agy /usage`) baja del 50 %, volver a Hydrogen hasta el
  reinicio y avisar al user; con `RESOURCE_EXHAUSTED`, como siempre, las pantallas pasan a Claude.
- **Orchestrator** reparte el trabajo en subagentes y deja estado en `.agents/teamwork/` dentro del repo: tras su entrega,
  `git status` y borrar o revertir esa carpeta antes de revisar (no se commitea nunca). Usarlo solo en un worktree propio
  (§3 bis) y con la lista de archivos permitidos completa del bloque.

Hydrogen es el modelo ligero: compensarlo con un brief más cerrado (datos pegados y pruebas numeradas), no con un modelo más
caro. Un encargo grande se parte en bloques chicos: cada vuelta larga de 20-30 min con `high` es la que agota la cuota.

**Que se compruebe solo:** `agy` sin TTY deniega todo comando que no esté en `permissions.allow`, y un comando denegado ANULA
toda la respuesta. Las reglas son de **coincidencia exacta** (`command(git)` no vale; `command(git status --short)` sí). Por eso
el repo tiene UN script de comprobación y se permite solo esa línea, por sesión, sin tocar la config global:

```bash
"$AGY" -p "Lee $BRIEF y ejecuta la tarea dentro de este repositorio. Empieza leyendo AGENTS.md de la raíz y la sección Estado actual de docs/estado.md." \
  --add-dir "$(dirname "$BRIEF")" --mode accept-edits --model <modelo de la tabla> --effort <nivel de la tabla> \
  --settings '{"permissions":{"allow":["command(bash <WORKTREE_ABS>/scripts/verificar-constructor.sh <modulo>)"]}}' \
  --output-format text --print-timeout 30m
```
**Ruta ABSOLUTA del worktree con barras `/`**
(p. ej. `bash C:/ruta/al/repo/.claude/worktrees/agy-x/scripts/verificar-constructor.sh clientes`):
la terminal de agy arranca en el `--add-dir` (el scratchpad), no en el repo, y la regla exacta no admite `cd`; el script se ubica
solo por su propia ruta. El brief le da ESA línea literal. Nunca `--dangerously-skip-permissions`.
Riesgo a vigilar: que `trustedWorkspaces` en `~/.gemini/antigravity-cli/settings.json` no abarque todo el perfil del usuario.

**Script de comprobación:** si el repo no tiene `scripts/verificar-constructor.sh`, copiarlo de
`plantillas/verificar-constructor.sh` (junto a este SKILL.md) y commitearlo antes de lanzar. Corre las pruebas de un módulo en
Python, Go o Node. El script y `package.json` NUNCA van en la lista de archivos que el constructor puede tocar: si los cambia,
podría ejecutar cualquier cosa con el permiso dado; en ese caso se rechaza la entrega. Código de salida 2 = NO CORRIDA.

**Cuota sin gastar:** `agy -p /usage --output-format json` da la cuota oficial con 0 turnos y 0 tokens (lo usa `preflight.py`).
Trampa: desde Git Bash `"/usage"` se convierte en ruta de Windows y agy lo manda AL MODELO (gasta cuota): usar
`MSYS_NO_PATHCONV=1` o el preflight, que lo ejecuta sin shell.

**Datos en el encargo:** lo mismo que §2 ter (contrato pegado con JSON y mensajes exactos, firmas, patrón, pruebas numeradas).
Gemini lee bien, pero cada archivo que tiene que buscar le cuesta minutos (17 min en un bloque mandado a leer contra 4 min en uno
con los datos pegados).

## 2 quinquies. Clasificar cada fallo antes de reintentar (ahorra créditos)

La mayoría de las vueltas fallidas no son falta de modelo: son un brief incompleto o un problema del entorno. Pagar un
modelo más caro no arregla ninguna de esas. Cada fallo se anota con UN código y se actúa según la tabla:

| Código | Qué pasó | Qué hacer | ¿Subir modelo? |
|---|---|---|---|
| `BRIEF` | Faltaba un dato, una firma, el contrato o una trampa; o el brief se contradecía | Completar el brief con lo que faltó y relanzar con el MISMO modelo | No |
| `ALCANCE` | Tocó archivos fuera de la lista, o hizo cosas no pedidas | Revertir esos archivos; repetir la lista y el «Prohibido» en el brief | No |
| `ENTORNO` | Faltan dependencias, el sandbox no tiene red o Docker, la ruta está mal, CRLF/BOM | Lo arregla Claude (instalar antes, corregir la ruta); relanzar igual | No |
| `PERMISO` | agy o Codex denegó un comando (salida vacía con exit 0, «denied») | Ajustar la regla exacta de `permissions.allow` o quitar ese paso del encargo | No |
| `CUOTA` / `TIMEOUT` | `RESOURCE_EXHAUSTED`, cuota de 5 h, corte por tiempo | CUOTA: pasar a otro constructor o esperar al reinicio y avisar. TIMEOUT: ver qué dejó hecho, partir el bloque | No |
| `IMPLEMENTACIÓN` | Con un brief correcto, el código tiene un error concreto | Corrección concreta al mismo constructor (`--resume` / `-c`) | No |
| `CAPACIDAD` | Con brief correcto y entorno sano, falló dos veces en la misma lógica | Subir UN escalón de la escalera de `model-policy.json` (luna low → luna medium → terra medium); en la cima, partir la tarea o que la haga Claude | **Sí, un escalón** |

- **Máximo 3 intentos de construcción por tarea** (1 inicial + 2 correcciones). Cambiar de constructor o renombrar la tarea
  NO reinicia el contador. Al tercer fallo: parar, guardar el diff como evidencia (`git diff > <scratchpad>/T<n>-fallo.diff`),
  revertir solo los archivos de la tarea y reportar al user con los códigos de cada intento.
- Los fallos de `ENTORNO`, `PERMISO` y `CUOTA` detectados antes de que el constructor trabaje no gastan intento.
- Salida vacía con exit 0 no es éxito ni fallo: es indeterminado hasta mirar `git status` y el log.

## 2 sexies. Estado persistente (retomar sin volver a planificar)

Releer el código y volver a planificar es lo que más tokens gasta después de una compactación del contexto o un corte de
sesión. Por eso, al aprobarse el plan, Claude escribe el estado en **`<git-common-dir>/orquestar/estado.json`** (dentro de
`.git`: no se versiona y el sandbox de Codex no puede tocarlo; ruta con `git rev-parse --path-format=absolute --git-common-dir`)
y lo actualiza tras cada cambio de estado de una tarea:

```json
{
  "tema": "<tema-corto>", "rama": "orq/<tema-corto>", "base": "<rama de origen>@<sha>",
  "aprobado": "AAAA-MM-DD HH:MM",
  "tareas": [
    {"id": "T1", "titulo": "...", "constructor": "codex", "modelo": "gpt-6-luna", "esfuerzo": "low",
     "depende_de": [], "oleada": 1, "worktree": null, "job": null,
     "lanzada": null, "entregada": null, "verificada": null,
     "estado": "PENDIENTE", "intentos": [{"n": 1, "codigo": null, "nota": ""}], "commit": null}
  ]
}
```

Estados de una tarea: `PENDIENTE` → `EN_CURSO` → `ENTREGADA` → `VERIFIED` (solo Claude) | `FALLIDA` | `DESCARTADA`.
`worktree` = ruta absoluta del worktree si la tarea va en uno propio (§3 bis), `null` si va en el árbol principal.
`job` = id del trabajo de Codex en segundo plano (§3), para `status`/`result` tras un corte de sesión.
**Horas** (ISO con zona horaria, `AAAA-MM-DDTHH:MM±HH:MM`): `lanzada` al lanzar el primer intento, `entregada` cuando el
constructor termina el último intento, `verificada` al declarar `VERIFIED`. Son lo que permite medir si el cuello de
botella es construir o revisar (§7). **Cada intento** se anota siempre, también el bueno (`"codigo": null`) y también si
lo hizo Claude (`"nota": "lo hizo Claude"`): una tarea con `intentos: []` no cuenta en las métricas.
Al retomar: `preflight.py` avisa si hay tareas abiertas; leer el JSON y seguir por la primera que no esté `VERIFIED`, sin
volver a planificar lo aprobado. Una tarea `EN_CURSO` con `job`: consultar `codex-companion.mjs status <job> --cwd <árbol>`
antes de relanzar nada (puede haber terminado mientras la sesión estaba cortada).
Al cerrar (§7) todas quedan en `VERIFIED` o `DESCARTADA`, y el archivo se **archiva** renombrándolo a
`estado-<tema>.json` en la misma carpeta (nunca se borra ni se sobrescribe: es el historial que lee `metricas.py`). Si al
empezar una orquestación nueva ya hay un `estado.json` cerrado, se archiva primero.

## 3. Construir con Codex

Lanzarlo siempre con modelo y esfuerzo elegidos (§2 bis). En repos con worktrees por constructor, desde el worktree:
`node <plugin>/scripts/codex-companion.mjs task --write --model <m> --effort <e> [--fresh|--resume-last] --cwd <worktree> --prompt-file <brief>`.
O el subagente del plugin (una tarea, en primer plano):

```
Agent(subagent_type: "codex:codex-rescue",
      prompt: "--write [--model X] [--effort Y]\n<brief de la tarea>")
```

Primera tarea de la sesión: añadir `--fresh`. Correcciones de la misma tarea: `--resume`.
El subagente devuelve la salida de Codex tal cual; Claude no la reenvía al user sin revisar.

### Por defecto: Codex en segundo plano mientras Claude revisa (tubería)

Claude no se queda esperando a Codex ni Codex a Claude. Se lanza con `--background` y se trabaja en paralelo:

```bash
CC=$(ls -d "$HOME"/.claude/plugins/cache/openai-codex/codex/*/scripts/codex-companion.mjs | tail -1)
node "$CC" task --background --write --model <m> --effort <e> [--fresh|--resume-last] --cwd <árbol> --prompt-file <brief>
#  → imprime el job-id: guardarlo en estado.json (campo "job") y poner la tarea EN_CURSO
node "$CC" status <job-id> --cwd <árbol> --json     # ¿terminó?
node "$CC" result <job-id> --cwd <árbol>            # informe del constructor (empieza por ESTADO:)
node "$CC" cancel <job-id> --cwd <árbol>            # solo si hay que abortar
```

Ciclo:
1. Lanzar T(n+1) en segundo plano **antes** de empezar a revisar T(n).
2. Mientras corre: revisar T(n) (§6), probarla, commit y push; después escribir el brief de T(n+2).
3. Para saber si terminó, una llamada `status` al acabar cada paso propio. Nada de bucles con `sleep`: si no hay nada que
   hacer, esperar con `Monitor` hasta que `status` deje de decir `running`/`queued`.
4. Al terminar: `result` → leer la línea `ESTADO` → revisión §6.

Condiciones (si una falla, esa tarea va en primer plano o espera):
- T(n+1) **no depende** de T(n) (campo `Depende de`). Si depende, espera a que T(n) quede `VERIFIED`.
- Si T(n+1) va en el **mismo árbol** que T(n), sus `Archivos` no se cruzan, y la revisión de T(n) se hace con
  `git status --porcelain -- <archivos de T(n)>` y `git diff -- <archivos de T(n)>` (nunca sobre todo el árbol: ahí también
  están los cambios a medias de T(n+1)). El commit de T(n) lleva **solo sus archivos** (`git add -- <lista>`), jamás `git add -A`.
  La prueba de aceptación de T(n) solo cuenta si no se ve afectada por los archivos a medias de T(n+1); si podría estarlo
  (misma suite, mismo paquete que compila junto), T(n+1) va en un worktree propio (§3 bis).
- Como máximo **un** trabajo en segundo plano por árbol. Las correcciones (`--resume-last`) van al árbol de su tarea.
- Cuota: con la ventana de 5 h de Codex por encima del 50 %, nada de dos trabajos de Codex a la vez (en paralelo se gasta
  el doble de rápido); por encima del 70 %, la regla de §2 bis. Si otras sesiones también usan Codex: §2 bis-c.

## 3 bis. Tareas independientes en worktrees propios (oleadas)

«Un constructor por árbol» no impide trabajar en paralelo: cada tarea independiente de una oleada (§1) puede ir en su propio
worktree. Ejemplo típico: Codex con la API en uno y Hydrogen con la pantalla en otro, a la vez.

```bash
RAIZ=$(git rev-parse --show-toplevel)
git worktree add "$RAIZ/.claude/worktrees/<tema>-T2" -b orq/<tema>-T2 orq/<tema>
```

- Ruta: `.claude/worktrees/<tema>-T<n>` dentro del repo (ya ignorada en los repos que la usan; si no, comprobar con
  `git check-ignore` y añadirla al `.gitignore` antes). Se guarda en `estado.json` (`worktree`).
- Las dependencias ya instaladas no se heredan: si la prueba necesita `node_modules`, venv, etc., Claude las prepara en el
  worktree ANTES de lanzar (el sandbox de Codex no tiene red). Si eso cuesta más que lo que se gana, la tarea va en el árbol
  principal en tubería (§3).
- Codex: `--cwd <worktree>` (su sesión es por worktree, así que `--resume-last` no se cruza). agy: lanzarlo desde el
  worktree, con su ruta absoluta en la línea de `--settings`, como ya pide §2 quater.
- Máximo **3 constructores a la vez** en total (entre todos los árboles): más no se alcanza a revisar y la cuota se dispara.
- Revisión (§6) en el worktree de la tarea. Si pasa: commit en `orq/<tema>-T<n>` y luego, en el árbol principal,
  `git merge --no-ff orq/<tema>-T<n>` hacia `orq/<tema>` (nunca a `main`). Fusionar de una en una; tras cada fusión, volver a
  correr las pruebas de aceptación de las tareas ya fusionadas de esa oleada (una fusión limpia en git no garantiza que el
  conjunto compile).
- Conflicto al fusionar = el plan se equivocó al decir que no se cruzaban: no resolverlo a ciegas. Parar esa fusión
  (`git merge --abort`), anotarlo como `ALCANCE` y resolverlo Claude o en una tarea nueva.
- Al cerrar cada tarea fusionada: `git worktree remove <ruta>` (solo si está limpio) y `git branch -d orq/<tema>-T<n>`.
- Una oleada no empieza hasta que la anterior está entera `VERIFIED` y fusionada en `orq/<tema>`, y cada worktree nuevo
  se crea desde ese `orq/<tema>` actualizado.

## 4. Construir con Antigravity (agy)

Localizar el binario (el PATH del shell puede no tenerlo aún):

```bash
AGY=$(command -v agy || ls "$LOCALAPPDATA"/Microsoft/WinGet/Packages/Google.AntigravityCLI_*/agy.exe 2>/dev/null | head -1)
```

Escribir el brief en un archivo del scratchpad (no en el repo) y lanzar desde la raíz del repo:

```bash
"$AGY" -p "Lee el archivo $BRIEF y ejecuta la tarea que describe dentro de este repo. Al terminar, resume los archivos cambiados." \
  --add-dir "$(dirname "$BRIEF")" --mode accept-edits --model "<modelo de agy models>" \
  --output-format text --print-timeout 20m
```

- **Nunca** `--dangerously-skip-permissions`: sin TTY, agy deniega los comandos de shell no
  permitidos y eso es lo que queremos; las ediciones de archivos sí las hace.
- **Terminal prohibida salvo lo autorizado.** Todo brief para Antigravity lleva esta línea literal (un comando denegado anula
  la respuesta entera): «No uses la terminal ni la herramienta Bash, ni siquiera para leer o buscar (`cat`, `ls`, `grep`,
  `git`, `python`). Lee y edita solo con tus herramientas de archivos. Única excepción: <línea exacta permitida en
  `--settings`, o "ninguna">. Lo que no puedas ejecutar, márcalo NO CORRIDA; lo prueba Claude.» Sin excepción autorizada,
  el brief tampoco pide correr comprobaciones, aunque `AGENTS.md` las mencione: esta línea prevalece.
- Salida vacía con exit 0 = casi siempre agy se quedó sin permiso para algo (`PERMISO`), pero confirmarlo: mirar
  `git status` (puede haber dejado trabajo hecho) y el log antes de replantear la tarea.
- Correcciones de la misma tarea: añadir `-c` (continúa la última conversación).

## 5. Brief que recibe el constructor (mismo formato para ambos)

**Claude tiene la memoria; el constructor no.** Lo que no va en el brief no existe para él. Antes de escribir
el brief, OBLIGATORIO:

0. Leer el **kit de brief** del módulo (§2 ter) y correr sus comandos; lo que el kit ya da no se vuelve a buscar.
1. Buscar en la memoria del proyecto (`project_<repo>*.md`, notas de feedback del área) y en el diario del repo
   (`docs/estado.md` o equivalente) las trampas de esa capa y copiarlas en una sección «Trampas conocidas — no repetir».
2. Señalar el patrón a imitar con **archivo y líneas exactos**, y decir cómo se aplica (no solo «mira X»).
3. Incluir las decisiones del user ya tomadas y las reglas de feedback que apliquen (p. ej. notificaciones como modales,
   no añadir paneles no pedidos, nombres genéricos).
4. **Un bloque chico por vuelta** (Codex abandona los encargos enteros): validación pura → escritura → correcciones.
5. Decir qué puede ejecutar en su sandbox. Codex con `--write` NO tiene Docker; `npm`/`node` sí, si las dependencias ya
   están instaladas (instalarlas Claude ANTES, el sandbox no tiene red). El sandbox tampoco escribe `.git`: commitea Claude.

```
Repo: <ruta>  Rama: orq/<tema>
Tarea T<n>: <título>
Contexto: <lo mínimo que necesita saber: archivos clave, convenciones del repo>
Hacer: ...
Solo puedes modificar: <archivos>
Prohibido: commits, git push, SSH, tocar servidores, instalar paquetes globales,
           tocar archivos fuera de la lista, añadir nombres o IPs reales (usar RFC 5737).
Patrón a imitar: <archivo:líneas> — <qué copiar de ahí>
Trampas conocidas — no repetir: <lista sacada de la memoria y del diario>
Puedes ejecutar: <comandos que sí corren en su sandbox> / Lo compila y prueba Claude: <lo demás>
Aceptación: <comando/criterio>
Al terminar, el informe EMPIEZA así (sin nada antes):
  ESTADO: COMPLETED | INCOMPLETE | FAILED | BLOCKED | QUOTA_EXCEEDED | TIMEOUT
  ARCHIVOS: <creados / modificados / borrados>
  PRUEBAS: <número de cada prueba pedida> → PASÓ | FALLÓ | NO CORRIDA (con el comando)
  PENDIENTE: <lo que no hiciste y por qué, o «nada»>
  SUPUESTOS: <lo que diste por hecho sin estar en el encargo, o «ninguno»>
No escribas VERIFIED: eso lo decide quien revisa.
```

Claude lee primero la línea `ESTADO`: si no es `COMPLETED`, va directo a clasificar el fallo (§ 2 quinquies) sin leer el resto.
Si el informe no trae el formato, no se descarta la entrega: se revisa el diff igual.

## 6. Revisión de cada entrega (Claude, obligatoria)

El «COMPLETED» del constructor no es evidencia. **Solo Claude declara `VERIFIED`**, y solo si pasan los puntos 1 a 4.

1. `git status --porcelain` (no solo `git diff`: también los archivos nuevos sin seguimiento, los borrados y los renombrados):
   ¿tocó solo los archivos permitidos? Si tocó otros: revertir esos y anotar `ALCANCE`.
2. Leer el diff entero: corrección, que cumpla lo pedido, nombres reales/IPs, secretos, CRLF en `.sh`.
3. **Buscar implementaciones que solo aparentan funcionar** (rechazo directo, código `IMPLEMENTACIÓN`):
   - funciones vacías, `TODO`/`FIXME` en algo que el encargo pedía, `panic("not implemented")` o equivalentes;
   - datos fijos o simulados donde iba la lógica real; respuestas de éxito que no hicieron nada;
   - pruebas desactivadas (`t.Skip`, `.skip`, `xit`), borradas o cambiadas para que pasen; aserciones que siempre son ciertas;
   - `catch`/`except` vacíos o anchos que tapan errores; errores ignorados (`_ =` en Go sobre un `error`);
   - dependencias nuevas no pedidas.
   Atajo: `git diff | grep -nE "TODO|FIXME|not implemented|\.skip\(|t\.Skip|xit\(|except:|catch *\(\w*\) *\{ *\}"`.
4. Correr la prueba de aceptación de **esa** tarea. Si necesita Linux/servidor: la corre Claude en un
   servidor de pruebas autorizado; nunca pedirle al constructor que entre a un servidor. Una prueba que no se pudo correr NO cuenta
   como pasada: sin ella la tarea no es `VERIFIED`.
5. Resultado:
   - **Pasa** → `VERIFIED` en `estado.json` → commit con la identidad del repo, mensaje claro → push
     de la rama de trabajo.
   - **Falla** → clasificar (§ 2 quinquies) y devolver al mismo constructor una corrección concreta (`--resume` / `-c`).
     Máximo **3 intentos** en total. Si sigue fallando: parar, guardar el diff, revertir solo los archivos de la tarea y
     reportar al user.
   - Nunca commitear una entrega rechazada.
6. Siguiente tarea. **Un constructor por árbol**: nunca dos sobre el mismo árbol a la vez. Mientras se revisa una
   entrega, la siguiente ya está construyéndose (tubería, §3) o en su propio worktree (§3 bis). Lo que se revisa es siempre
   la entrega de UNA tarea: el diff y el commit se limitan a sus archivos.

**Git prohibido durante la orquestación** (ni Claude ni constructores): `git reset --hard`, `git clean -fd`/`-fdx`,
`git checkout -- .`, `git restore .` sobre todo el árbol, `git push --force`/`-f`, y merge a `main` sin aprobación.
Para revertir una tarea: `git restore -- <archivo1> <archivo2>` (y `rm` de los archivos nuevos de esa tarea), nunca sobre todo el árbol.
Tampoco `git worktree remove --force` ni `git branch -D` sobre un worktree o rama de tarea que no esté `VERIFIED` y fusionada:
una tarea fallida se deja tal cual (es la evidencia) y se reporta.

## 7. Cierre

1. Suite completa del repo una vez (en el servidor de pruebas si aplica).
2. Opcional, si el user quiere segunda opinión: `/codex:adversarial-review --base <rama-origen>`
   o `agy -p` con `--mode plan` pidiendo revisión del diff. `--mode plan` NO garantiza solo
   lectura en agy: comprobar `git status` después y revertir cualquier cambio.
3. Métricas de esta orquestación: `python <carpeta-de-esta-skill>/metricas.py --repo .` (solo lectura).
4. Informe final al user: tareas, constructor/modelo de cada una, intentos con su código de fallo,
   commits, pruebas y pendientes (sale de `estado.json`), y 2-3 líneas de las métricas: % limpias al primer intento,
   el código de fallo que más se repitió y si el cuello de botella fue construir o revisar. Proponer merge a `main`;
   no hacerlo sin aprobación.
5. Kits de brief al día (§2 ter) con lo aprendido en los fallos `BRIEF`/`ENTORNO`, y **`## Estado actual` de
   `docs/estado.md` reescrito** (qué quedó hecho, qué sigue, decisiones nuevas; ~60 líneas, sin datos privados; lo
   anterior pasa al historial), todo en el mismo commit de cierre. Si el repo no tenía `docs/estado.md`, se crea aquí, y
   su `AGENTS.md` recibe la línea de §0.4.
6. Archivar `estado.json` → `estado-<tema>.json` (§2 sexies).
7. Actualizar la nota `project_<repo>.md` de la memoria.

Visión de conjunto (cuando el user pregunte cómo va la orquestación en general, o cada ~10 orquestaciones):
`python <carpeta-de-esta-skill>/metricas.py --detalle --raiz <carpeta con tus repos>` recorre todos los repos de
esa carpeta y dice qué código de fallo atacar primero.
