#!/usr/bin/env python3
"""Precondiciones de /orquestar en un solo comando (sección 0 del skill). Solo lectura: no cambia nada.

Uso (desde la raíz del repo donde se va a orquestar):
    python <carpeta-de-esta-skill>/preflight.py [--codex] [--agy] [--sin-cuota]
Sin --codex ni --agy comprueba los dos.

Salida: una línea por comprobación (OK / AVISO / FALLA) y al final «PREFLIGHT: LISTO» o «PREFLIGHT: BLOQUEADO».
Código de salida 0 = listo (puede haber avisos), 1 = alguna FALLA.

Cuotas (sin gastar créditos):
  - Codex: `codex app-server` por JSON-RPC → account/rateLimits/read (solo lectura).
  - Antigravity: `agy -p /usage --output-format json` (0 turnos, 0 tokens). Se ejecuta SIN shell: desde Git Bash
    «/usage» se convierte en ruta y agy lo manda al modelo, que sí gasta cuota.
"""
import argparse
import glob
import json
import os
import pathlib
import queue
import shutil
import subprocess
import sys
import threading
import time

AQUI = pathlib.Path(__file__).resolve().parent
POLITICA = AQUI / "model-policy.json"
HOME = pathlib.Path.home()

resultados: list[tuple[str, str, str]] = []


def anotar(nivel: str, que: str, detalle: str = "") -> None:
    resultados.append((nivel, que, detalle))


def correr(args: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except FileNotFoundError:
        return 127, "no encontrado"
    except subprocess.TimeoutExpired:
        return 124, f"sin respuesta en {timeout} s"


def cargar_politica() -> dict:
    try:
        pol = json.loads(POLITICA.read_text(encoding="utf-8"))
        anotar("OK", "política de modelos", f"{POLITICA.name} v{pol.get('version')}")
        return pol
    except Exception as e:
        anotar("FALLA", "política de modelos", f"{POLITICA} ilegible ({e})")
        return {}


# ---------- repo ----------

def revisar_repo() -> None:
    cwd = pathlib.Path.cwd().resolve()
    code, raiz = correr(["git", "rev-parse", "--show-toplevel"])
    if code != 0:
        anotar("FALLA", "repo git", f"{cwd} no es un repositorio git")
        return
    raiz = raiz.strip()
    anotar("OK", "repo git", raiz)
    _, sucio = correr(["git", "status", "--porcelain"])
    if sucio.strip():
        n = len(sucio.strip().splitlines())
        anotar("FALLA", "árbol limpio", f"{n} cambios sin commitear: parar y preguntar al user")
    else:
        anotar("OK", "árbol limpio")
    _, rama = correr(["git", "branch", "--show-current"])
    rama = rama.strip()
    if rama in ("main", "master"):
        anotar("AVISO", "rama", f"«{rama}»: tras aprobar el plan, crear orq/<tema-corto>")
    elif rama.startswith("orq/"):
        anotar("OK", "rama", rama)
    else:
        anotar("AVISO", "rama", f"«{rama}» no es orq/<tema>")
    if (pathlib.Path(raiz) / "AGENTS.md").is_file():
        anotar("OK", "AGENTS.md")
    else:
        anotar("FALLA", "AGENTS.md", "falta: crearlo antes de lanzar nada")
    revisar_estado()


def revisar_estado() -> None:
    """Estado persistente de la orquestación (punto 6): .git/orquestar/estado.json, fuera del árbol versionado."""
    code, comun = correr(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"])
    if code != 0:
        return
    ruta = pathlib.Path(comun.strip()) / "orquestar" / "estado.json"
    if not ruta.is_file():
        anotar("OK", "estado", "sin orquestación en curso")
        return
    try:
        est = json.loads(ruta.read_text(encoding="utf-8"))
        tareas = est.get("tareas", [])
        abiertas = [t for t in tareas if t.get("estado") not in ("VERIFIED", "DESCARTADA")]
        if abiertas:
            resumen = ", ".join(f"{t.get('id')}={t.get('estado')}" for t in abiertas[:6])
            anotar("AVISO", "estado", f"orquestación «{est.get('tema')}» en curso ({resumen}): retomar desde {ruta}")
        else:
            anotar("OK", "estado", f"última orquestación «{est.get('tema')}» cerrada")
    except Exception as e:
        anotar("AVISO", "estado", f"{ruta} ilegible ({e})")


# ---------- Codex ----------

def binario_codex() -> str | None:
    for nombre in ("codex.cmd", "codex.exe", "codex"):
        b = shutil.which(nombre)
        if b:
            return b
    return None


def cuota_codex(codex: str, umbral: float) -> None:
    try:
        p = subprocess.Popen([codex, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    except Exception as e:
        anotar("AVISO", "cuota Codex", f"no se pudo abrir app-server ({e}): mirar el panel de uso")
        return
    lineas: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: [lineas.put(l) for l in p.stdout], daemon=True).start()

    def pedir(id_: int, metodo: str, params) -> dict | None:
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": id_, "method": metodo, "params": params}) + "\n")
        p.stdin.flush()
        limite = time.time() + 20
        while time.time() < limite:
            try:
                msg = json.loads(lineas.get(timeout=max(0.1, limite - time.time())))
            except (queue.Empty, json.JSONDecodeError):
                continue
            if msg.get("id") == id_:
                return msg
        return None

    try:
        pedir(1, "initialize", {"clientInfo": {"name": "orquestar_preflight", "title": "orquestar preflight", "version": "1"}})
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "initialized"}) + "\n")
        p.stdin.flush()
        r = pedir(2, "account/rateLimits/read", None)
    finally:
        try:
            p.stdin.close()
            p.kill()
        except Exception:
            pass
    if not r or "result" not in r:
        anotar("AVISO", "cuota Codex", "no disponible: mirar el panel de uso antes de lanzar")
        return
    res = r["result"]
    snap = (res.get("rateLimitsByLimitId") or {}).get("codex") or res.get("rateLimits") or {}
    primaria = snap.get("primary") or {}
    semanal = snap.get("secondary") or {}
    usado = primaria.get("usedPercent")
    if usado is None:
        anotar("AVISO", "cuota Codex", "sin ventana de 5 h en la respuesta")
        return
    reinicio = primaria.get("resetsAt")
    hora = time.strftime("%H:%M", time.localtime(reinicio)) if reinicio else "?"
    texto = f"5 h {usado:.0f} % (reinicio {hora}); semanal {semanal.get('usedPercent', '?')} %"
    if usado > umbral:
        anotar("AVISO", "cuota Codex", f"{texto} > {umbral:.0f} %: bajar un escalón o esperar al reinicio y avisar al user")
    else:
        anotar("OK", "cuota Codex", texto)


def revisar_codex(pol: dict, con_cuota: bool) -> None:
    codex = binario_codex()
    if not codex:
        anotar("FALLA", "Codex", "binario no encontrado en el PATH")
        return
    code, salida = correr([codex, "login", "status"])
    if "logged in" in salida.lower() and "not logged in" not in salida.lower():
        anotar("OK", "Codex sesión", salida.strip().splitlines()[0][:80])
    else:
        anotar("FALLA", "Codex sesión", "sin sesión: pedir /codex:setup")
        return
    if con_cuota:
        cuota_codex(codex, float(pol.get("codex", {}).get("cuota_5h_max_pct", 70)))


# ---------- Antigravity ----------

def binario_agy() -> str | None:
    candidatos = [os.environ.get("AGY_PATH"), str(HOME / ".gemini" / "bin" / "agy.exe"), shutil.which("agy")]
    candidatos += glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Google.AntigravityCLI_*\agy.exe"))
    for c in candidatos:
        if c and pathlib.Path(c).is_file():
            return c
    return None


def log_agotado() -> bool:
    logs = sorted(glob.glob(str(HOME / ".gemini" / "antigravity-cli" / "log" / "cli-*.log")), key=os.path.getmtime)
    if not logs:
        return False
    try:
        return "RESOURCE_EXHAUSTED" in pathlib.Path(logs[-1]).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False


def cuota_agy(agy: str, minimo: float) -> float | None:
    """Devuelve el % restante más bajo del grupo «Gemini Models» (5 h y semanal), o None si no se pudo leer."""
    code, salida = correr([agy, "-p", "/usage", "--output-format", "json"], timeout=40)
    if code != 0:
        return None
    try:
        datos = json.loads(salida[salida.index("{"):salida.rindex("}") + 1])
    except ValueError:
        return None
    grupos = ((datos.get("command") or {}).get("data") or {}).get("groups") or []
    restos = []
    for g in grupos:
        nombre = str(g.get("name") or g.get("title") or g.get("label") or "").lower()
        if "gemini" in nombre and "argon" not in nombre:
            for b in g.get("buckets") or []:
                if isinstance(b.get("remaining_fraction"), (int, float)):
                    restos.append((b.get("window", "?"), b["remaining_fraction"] * 100))
    if not restos:
        return None
    peor = min(r for _, r in restos)
    texto = ", ".join(f"{w} {r:.0f} % libre" for w, r in restos)
    anotar("OK" if peor >= minimo else "FALLA", "cuota Antigravity (Gemini)", texto)
    return peor


def revisar_agy(pol: dict, con_cuota: bool) -> None:
    agy = binario_agy()
    if not agy:
        anotar("FALLA", "Antigravity", "agy no encontrado (AGY_PATH, ~/.gemini/bin, PATH, WinGet)")
        return
    code, salida = correr([agy, "models"], timeout=40)
    if code != 0 or "sign" in salida.lower():
        anotar("FALLA", "Antigravity sesión", "sin sesión: el user debe abrir una terminal y ejecutar «agy» una vez")
        return
    por_defecto = pol.get("agy", {}).get("por_defecto", [])
    disponibles = {l.split()[0].lower() for l in salida.splitlines() if l.strip()}
    permitidos = [m for m in por_defecto if m.lower() in disponibles]
    anotar("OK" if permitidos else "AVISO", "Antigravity sesión",
           f"modelos permitidos: {', '.join(permitidos)}" if permitidos
           else "agy models no lista ningún modelo de por_defecto: revisar model-policy.json")
    resto = cuota_agy(agy, float(pol.get("agy", {}).get("cuota_restante_min_pct", 10))) if con_cuota else None
    if log_agotado():
        if resto is not None and resto >= float(pol.get("agy", {}).get("cuota_restante_min_pct", 10)):
            anotar("AVISO", "log de agy", "el último log trae RESOURCE_EXHAUSTED, pero /usage ya muestra cuota: recargada")
        else:
            anotar("FALLA", "log de agy", "RESOURCE_EXHAUSTED en el último log: no lanzar agy (pantallas a Claude, código a Codex)")
    elif con_cuota and resto is None:
        anotar("AVISO", "cuota Antigravity", "no se pudo leer /usage: mirar el panel de uso")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--codex", action="store_true")
    ap.add_argument("--agy", action="store_true")
    ap.add_argument("--sin-cuota", action="store_true", help="no consultar cuotas (más rápido)")
    a = ap.parse_args()
    ambos = not a.codex and not a.agy
    pol = cargar_politica()
    revisar_repo()
    if a.codex or ambos:
        revisar_codex(pol, not a.sin_cuota)
    if a.agy or ambos:
        revisar_agy(pol, not a.sin_cuota)
    sys.stdout.reconfigure(encoding="utf-8")
    for nivel, que, detalle in resultados:
        print(f"{nivel:<5} {que}" + (f": {detalle}" if detalle else ""))
    bloqueado = any(n == "FALLA" for n, _, _ in resultados)
    print("PREFLIGHT: " + ("BLOQUEADO" if bloqueado else "LISTO"))
    return 1 if bloqueado else 0


if __name__ == "__main__":
    sys.exit(main())
