"""Métricas de /orquestar: dónde se pierde el tiempo.

Lee los estados de orquestación de cada repo (<git-common-dir>/orquestar/estado*.json, el activo y los archivados)
y resume: tareas, intentos, códigos de fallo, constructor/modelo/esfuerzo y, si el estado trae horas, tiempos de
construcción y de revisión. Solo lectura: no toca ningún repo.

Uso:
  python metricas.py                       # todos los repos bajo las raíces por defecto
  python metricas.py --raiz DIR [--raiz DIR2]
  python metricas.py --repo .              # solo el repo actual (lo usa el cierre, sección 7)
  python metricas.py --detalle             # además, las notas de cada intento fallido
  python metricas.py --json                # salida en JSON
"""
import argparse
import collections
import glob
import json
import os
import statistics
import subprocess
import sys
import unicodedata
from datetime import datetime

# Carpetas que contienen repos. Cámbialas por las tuyas, o pásalas con --raiz (también ORQUESTAR_RAICES,
# separadas por os.pathsep).
RAICES_POR_DEFECTO = (
    os.environ["ORQUESTAR_RAICES"].split(os.pathsep) if os.environ.get("ORQUESTAR_RAICES")
    else [os.path.expanduser("~/Documents/GitHub"), os.path.expanduser("~/proyectos")]
)

CONSEJO = {
    "BRIEF": "faltan datos en los encargos: usar/crear el kit de brief del módulo (sección 2 ter) y añadir lo que faltó",
    "ALCANCE": "el constructor se sale de la lista: repetir «Solo puedes modificar» y «Prohibido» y partir tareas",
    "ENTORNO": "preparar dependencias, rutas y LF/BOM ANTES de lanzar; anotar el arreglo en AGENTS.md",
    "PERMISO": "ajustar la regla exacta de permissions.allow de agy o quitar ese paso del encargo",
    "CUOTA": "repartir mejor entre Codex y agy, o lanzar menos trabajos en paralelo",
    "TIMEOUT": "bloques más chicos por vuelta",
    "IMPLEMENTACION": "errores concretos con brief correcto: revisar si las pruebas numeradas del brief cubren ese caso",
    "CAPACIDAD": "ese tipo de tarea pide un escalón más desde el inicio (anotarlo en la tabla de la sección 2 bis)",
}


def normalizar(codigo):
    if not codigo:
        return None
    sin_tildes = unicodedata.normalize("NFKD", str(codigo)).encode("ascii", "ignore").decode()
    return sin_tildes.strip().upper()


def leer_hora(valor):
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor).replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None


def minutos(desde, hasta):
    a, b = leer_hora(desde), leer_hora(hasta)
    if a is None or b is None:
        return None
    if (a.tzinfo is None) != (b.tzinfo is None):
        a, b = a.replace(tzinfo=None), b.replace(tzinfo=None)
    return (b - a).total_seconds() / 60


def git_common_dir(ruta):
    try:
        salida = subprocess.run(
            ["git", "-C", ruta, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, check=True,
        )
        return salida.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def archivos_de_estado(raices, repo):
    if repo:
        comun = git_common_dir(repo)
        if not comun:
            sys.exit(f"No es un repo git: {repo}")
        nombre = os.path.basename(os.path.dirname(os.path.abspath(comun))) or repo
        return [(nombre, p) for p in sorted(glob.glob(os.path.join(comun, "orquestar", "estado*.json")))]
    encontrados = []
    for raiz in raices:
        for p in sorted(glob.glob(os.path.join(raiz, "*", ".git", "orquestar", "estado*.json"))):
            nombre = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p))))
            encontrados.append((nombre, p))
    return encontrados


def cargar(archivos):
    orquestaciones, vistos, errores = [], set(), []
    for repo, ruta in archivos:
        try:
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            errores.append(f"{repo}: {os.path.basename(ruta)} no se pudo leer ({e})")
            continue
        clave = (repo, datos.get("tema"), datos.get("aprobado"))
        if clave in vistos:  # el activo y su copia archivada
            continue
        vistos.add(clave)
        orquestaciones.append({"repo": repo, "archivo": os.path.basename(ruta), "datos": datos})
    return orquestaciones, errores


ESTADOS_FINALES = {"VERIFIED", "FALLIDA", "DESCARTADA"}


def analizar(orquestaciones):
    tareas = []
    for o in orquestaciones:
        for t in o["datos"].get("tareas", []) or []:
            intentos = [i for i in (t.get("intentos") or []) if isinstance(i, dict)]
            codigos = [normalizar(i.get("codigo")) for i in intentos]
            fallos = [c for c in codigos if c]
            # Una tarea en curso no es «limpia» todavía: solo cuentan las terminadas.
            terminada = str(t.get("estado") or "").upper() in ESTADOS_FINALES
            tareas.append({
                "repo": o["repo"],
                "tema": o["datos"].get("tema"),
                "id": t.get("id"),
                "titulo": t.get("titulo"),
                "estado": t.get("estado"),
                "constructor": t.get("constructor") or "?",
                "modelo": t.get("modelo") or "?",
                "esfuerzo": t.get("esfuerzo") or "?",
                "intentos": len(intentos),
                "sin_registro": not intentos or not terminada,
                "limpia": bool(intentos) and not fallos and len(intentos) == 1,
                "fallos": fallos,
                "notas": [(normalizar(i.get("codigo")), i.get("nota") or "") for i in intentos if i.get("codigo")],
                "min_construccion": minutos(t.get("lanzada"), t.get("entregada")),
                "min_revision": minutos(t.get("entregada"), t.get("verificada")),
                "worktree": bool(t.get("worktree")),
            })
    return tareas


def pct(a, b):
    return f"{(100 * a / b):.0f} %" if b else "—"


def mediana(valores):
    valores = [v for v in valores if v is not None]
    return (round(statistics.median(valores), 1), len(valores)) if valores else (None, 0)


def resumen(orquestaciones, tareas):
    con_registro = [t for t in tareas if not t["sin_registro"]]
    codigos = collections.Counter(c for t in tareas for c in t["fallos"])
    grupos = collections.defaultdict(list)
    for t in tareas:
        grupos[f'{t["constructor"]} {t["modelo"]} {t["esfuerzo"]}'.strip()].append(t)
    por_repo = collections.defaultdict(list)
    for t in tareas:
        por_repo[(t["repo"], t["tema"])].append(t)
    return {
        "orquestaciones": len(orquestaciones),
        "tareas": len(tareas),
        "verified": sum(t["estado"] == "VERIFIED" for t in tareas),
        "con_registro_de_intentos": len(con_registro),
        "limpias_al_primer_intento": sum(t["limpia"] for t in con_registro),
        "intentos_medios": round(statistics.mean([t["intentos"] for t in con_registro]), 2) if con_registro else None,
        "codigos": codigos.most_common(),
        "por_constructor": {
            k: {"tareas": len(v),
                "limpias": sum(t["limpia"] for t in v if not t["sin_registro"]),
                "con_registro": sum(not t["sin_registro"] for t in v),
                "fallos": dict(collections.Counter(c for t in v for c in t["fallos"]))}
            for k, v in sorted(grupos.items(), key=lambda kv: -len(kv[1]))
        },
        "por_orquestacion": [
            {"repo": r, "tema": tema, "tareas": len(v), "verified": sum(t["estado"] == "VERIFIED" for t in v),
             "intentos": sum(t["intentos"] for t in v), "fallos": sum(len(t["fallos"]) for t in v)}
            for (r, tema), v in por_repo.items()
        ],
        "mediana_min_construccion": mediana([t["min_construccion"] for t in tareas]),
        "mediana_min_revision": mediana([t["min_revision"] for t in tareas]),
        "en_worktree": sum(t["worktree"] for t in tareas),
    }


def imprimir(r, tareas, errores, detalle):
    print(f'Orquestaciones: {r["orquestaciones"]} · tareas: {r["tareas"]} · VERIFIED: {r["verified"]}')
    print(f'Con registro de intentos: {r["con_registro_de_intentos"]} · limpias al primer intento: '
          f'{r["limpias_al_primer_intento"]} ({pct(r["limpias_al_primer_intento"], r["con_registro_de_intentos"])})'
          f' · intentos medios: {r["intentos_medios"] if r["intentos_medios"] is not None else "—"}')
    sin = r["tareas"] - r["con_registro_de_intentos"]
    if sin:
        print(f"  ({sin} tareas sin intentos anotados o todavía en curso: no cuentan en los porcentajes)")

    total_fallos = sum(n for _, n in r["codigos"])
    print(f"\nFallos por código ({total_fallos}):")
    if not r["codigos"]:
        print("  ninguno anotado")
    for codigo, n in r["codigos"]:
        print(f"  {codigo:<15} {n:>3}  {pct(n, total_fallos):>5}")

    print("\nPor constructor / modelo / esfuerzo:")
    for k, v in r["por_constructor"].items():
        fallos = ", ".join(f"{c} {n}" for c, n in v["fallos"].items()) or "sin fallos"
        print(f'  {k:<40} {v["tareas"]:>3} tareas · limpias {pct(v["limpias"], v["con_registro"]):>5} · {fallos}')

    print("\nPor orquestación:")
    for o in r["por_orquestacion"]:
        print(f'  {o["repo"]:<20} {str(o["tema"]):<28} {o["verified"]}/{o["tareas"]} VERIFIED · '
              f'{o["intentos"]} intentos · {o["fallos"]} fallos')

    mc, nc = r["mediana_min_construccion"]
    mr, nr = r["mediana_min_revision"]
    print("\nTiempos (mediana):")
    if nc or nr:
        print(f"  construcción: {mc} min ({nc} tareas) · revisión: {mr} min ({nr} tareas)")
        if mc and mr:
            cuello = "la revisión de Claude" if mr > mc else "la construcción"
            print(f"  → el cuello de botella es {cuello}")
    else:
        print("  sin datos: las tareas no traen horas (campos lanzada / entregada / verificada, sección 2 sexies)")
    print(f'Tareas en worktree propio: {r["en_worktree"]}')

    if r["codigos"]:
        print("\nQué atacar primero:")
        for codigo, n in r["codigos"][:3]:
            print(f"  {codigo}: {CONSEJO.get(codigo, 'revisar las notas con --detalle')}")

    if detalle:
        print("\nNotas de los intentos con fallo:")
        for t in tareas:
            for codigo, nota in t["notas"]:
                print(f'  [{codigo}] {t["repo"]} {t["tema"]} {t["id"]}: {nota}')

    for e in errores:
        print(f"AVISO: {e}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Métricas de /orquestar (solo lectura)")
    ap.add_argument("--raiz", action="append", help="carpeta que contiene repos (repetible)")
    ap.add_argument("--repo", help="analizar solo este repo")
    ap.add_argument("--detalle", action="store_true", help="mostrar las notas de los intentos fallidos")
    ap.add_argument("--json", action="store_true", help="salida en JSON")
    a = ap.parse_args()

    raices = a.raiz or [r for r in RAICES_POR_DEFECTO if os.path.isdir(r)]
    archivos = archivos_de_estado(raices, a.repo)
    if not archivos:
        print("No hay estados de orquestación (estado*.json) en: " + (a.repo or ", ".join(raices)))
        return
    orquestaciones, errores = cargar(archivos)
    tareas = analizar(orquestaciones)
    r = resumen(orquestaciones, tareas)
    if a.json:
        r["errores"] = errores
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        imprimir(r, tareas, errores, a.detalle)


if __name__ == "__main__":
    main()
