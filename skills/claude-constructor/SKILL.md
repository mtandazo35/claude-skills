---
name: claude-constructor
description: Construir SOLO con Claude, sin Codex ni Antigravity. Opus planifica y revisa, el subagente `explorador` (Haiku) localiza y el subagente `implementer` (Sonnet) escribe el plan aprobado. Úsala cuando el user diga "/claude-constructor", "solo Claude", "que lo haga Claude" o "sin Codex ni agy".
argument-hint: "[qué construir]"
---

# /claude-constructor — Opus planifica y revisa; Haiku localiza; Sonnet construye

Alternativa a `/orquestar` para cuando el user quiere trabajar **solo con Claude**. No se lanza Codex ni agy.
Todo el texto visible al user va en español.

Petición del user: $ARGUMENTS

## Reparto

| Rol | Quién | Hace | No hace |
|---|---|---|---|
| Orquestador | hilo principal (Opus) | analiza, planifica, decide, escribe los encargos, revisa el diff, commitea y hace push | escribir el código de las tareas |
| Localizar | subagente `explorador` (Haiku) | buscar archivos, referencias, estructura, historial git | auditar, calificar severidad, editar |
| Construir | subagente `implementer` (Sonnet) | aplicar UNA tarea aprobada sobre archivos autorizados | commit, push, SSH, tocar archivos no autorizados |

Lecturas de uno o dos archivos conocidos: las hace el orquestador directamente (delegarlas cuesta más).
Auditorías y revisiones de seguridad: las hace el orquestador leyendo completo; el `explorador` solo localiza.

## 0. Precondiciones (si una falla: parar y decirlo)

1. El cwd es un repo de código, no uno de solo documentación.
2. `git status --porcelain` vacío. Si hay cambios sin commitear: parar y preguntar.
3. Crear rama de trabajo `cc/<tema-corto>` desde la rama actual. Nunca construir sobre `main`.
4. **Instalar los agentes en el repo si faltan** (las plantillas están junto a este SKILL.md, en `plantillas/`):
   - `.claude/agents/explorador.md` ← `plantillas/explorador.md`
   - `.claude/agents/implementer.md` ← `plantillas/implementer.md`
   - Si existen pero difieren de la plantilla: mostrar la diferencia y preguntar; no pisarlos.
   - `CLAUDE.md` del repo: si no tiene la sección `## Orquestación de Modelos y Subagentes`, añadir al final
     `plantillas/claude-md-seccion.md` sin borrar nada. Si no existe `CLAUDE.md`, crearlo con esa sección.
   - Si el repo lleva scripts y no tiene `.gitattributes` con `* text=auto eol=lf`: avisar.
   - Comprobar que el frontmatter YAML de los dos agentes abre y cierra con `---` y tiene `name`, `description`,
     `tools`, `model`. Mostrar `git status` al user.
   - Los agentes nuevos los carga Claude Code al iniciar la sesión: si se acaban de crear, la sesión actual puede
     no verlos todavía. En ese caso usar `subagent_type: general-purpose` con `model: haiku` / `model: sonnet` y el
     cuerpo de la plantilla pegado al inicio del encargo, y decirle al user que en la próxima sesión ya estarán.
5. Clasificar el cambio por riesgo, de N1 (trivial) a N4 (crítico: datos o producción). N3 y N4
   exigen respaldo verificado y autorización humana antes de aplicar; N4 además autorización del dueño.

## 1. Localizar (explorador)

Lanzar `explorador` con preguntas concretas: qué archivos tocan X, dónde se llama Y, qué patrón usa el módulo Z,
qué cambió en los últimos commits. Varias preguntas independientes → varios `explorador` en paralelo en un solo mensaje.
Con lo que devuelvan, el orquestador **lee él mismo** los archivos que va a cambiar: el resumen de Haiku orienta, no basta.

Buscar también en la memoria del proyecto (`project_<repo>.md`) y en `docs/` del repo las **trampas conocidas** del módulo.

## 2. Plan → aprobación del user

Partir el trabajo en **tareas pequeñas y verificables**:

```
T<n> — <título>
Archivos autorizados: <lista exacta>
Patrón a imitar: <archivo:líneas>
Qué cambia: <descripción concreta>
Verificación: <comando estático / prueba del cambio>
Depende de: <T? | nada>
```

Presentar el plan, el nivel N1-N4 y el rollback (para N2+). **Parar y esperar aprobación.** No se lanza nada sin ella.

## 3. Construir (implementer)

Cada tarea aprobada → un `implementer`. El encargo lleva siempre:
- la tarea tal como se aprobó (archivos autorizados, patrón con líneas exactas, qué cambia, verificación);
- **«Trampas conocidas — no repetir»** copiadas de la memoria: el subagente no ve la memoria; lo que no va en el
  encargo no existe para él;
- las decisiones del user que apliquen (notificaciones como modales, no añadir paneles no pedidos, nombres genéricos…).

Tareas sin dependencias y con archivos **disjuntos** → en paralelo en un solo mensaje. Si dos tareas tocan el mismo
archivo, van en serie.

## 4. Revisar (orquestador)

Por cada informe:
1. Primera línea `ESTADO: COMPLETO`. Si dice INCOMPLETO o no la trae: no se acepta.
2. `git diff` completo y leerlo. Comprobar que solo tocó los archivos autorizados.
3. Correr la verificación del plan. Pruebas: solo las del cambio; la suite completa una sola vez al final y, si el
   proyecto lo exige, en un servidor de pruebas.
4. Finales de línea LF, sin BOM, sin nombres ni IPs reales, sin credenciales.
5. Si falla: un nuevo encargo al `implementer` con el fallo concreto y la salida. Máximo 3 intentos por tarea;
   al tercero, parar y explicar al user. Solo si falla por capacidad (no por un encargo incompleto) se puede proponer
   al user hacerlo el orquestador directamente.

## 5. Cerrar

1. Revisión final de todo el diff de la rama (independencia: el que revisa no es el que escribió).
2. Commit con la identidad configurada en el repo. Push de la rama.
3. Actualizar la nota de memoria `project_<repo>.md` con lo hecho y lo pendiente.
4. Resumen al user: tareas, archivos, verificaciones con resultado, lo que queda.

## Prohibido en este skill

- Lanzar Codex o agy (para eso está `/orquestar`).
- Que un subagente haga commit, push o se conecte a un servidor.
- Modelos `opus` o `fable` en subagentes.
- Construir dentro de un repo de solo documentación.
