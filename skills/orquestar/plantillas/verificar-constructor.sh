#!/usr/bin/env bash
# Corre las pruebas de UN módulo. Es el único comando que se le permite al constructor.
#
# Uso: bash <ruta-del-repo>/scripts/verificar-constructor.sh <modulo>
# Salida: 0 = pasaron, 2 = no se corrió ninguna prueba, otro valor = fallaron.
#
# Cómo busca las pruebas (debe haber una sola coincidencia):
#   Python  test_<modulo>.py en la raíz, o tests/test_<modulo>.py   -> unittest
#   Go      go.mod y carpeta <modulo>, internal/<modulo> o pkg/<modulo> -> go test
#   Node    script "test:<modulo>" en package.json                  -> npm run
# Si tu proyecto prueba de otra forma, cambia este archivo.
set -u

no_corrida() {
  echo "NO CORRIDA: $1" >&2
  exit 2
}

[ $# -eq 1 ] || no_corrida "uso: verificar-constructor.sh <modulo>"
modulo=$1
[[ $modulo =~ ^[A-Za-z0-9][A-Za-z0-9_-]*$ ]] || no_corrida "nombre de módulo no válido"
cd "$(dirname "${BASH_SOURCE[0]}")/.." || no_corrida "no se encontró el repo"

tipos=()
destinos=()
for d in . tests; do
  [ -f "$d/test_$modulo.py" ] && tipos+=(python) && destinos+=("$d")
done
if [ -f go.mod ]; then
  for d in "$modulo" "internal/$modulo" "pkg/$modulo"; do
    [ -d "$d" ] && tipos+=(go) && destinos+=("$d")
  done
fi
if [ -f package.json ] && grep -q "\"test:$modulo\"[[:space:]]*:" package.json; then
  tipos+=(node)
  destinos+=("test:$modulo")
fi

[ ${#tipos[@]} -gt 0 ] || no_corrida "no hay pruebas para «$modulo»"
[ ${#tipos[@]} -eq 1 ] || no_corrida "hay varias pruebas para «$modulo»: ${destinos[*]}"
destino=${destinos[0]}

case ${tipos[0]} in
  python)
    py=
    for p in python3 python; do
      "$p" -c '' >/dev/null 2>&1 && py=$p && break
    done
    [ -n "$py" ] || no_corrida "falta Python"
    # La raíz va en el path para importar el código del proyecto.
    salida=$(PYTHONPATH="." "$py" -B -m unittest discover -v -s "$destino" -p "test_$modulo.py" 2>&1)
    rc=$?
    ;;
  go)
    command -v go >/dev/null || no_corrida "falta Go"
    salida=$(go vet "./$destino/..." 2>&1 && go test -count=1 -v "./$destino/..." 2>&1)
    rc=$?
    ;;
  node)
    command -v npm >/dev/null || no_corrida "falta npm"
    salida=$(npm run --silent "$destino" 2>&1)
    rc=$?
    ;;
esac

printf '%s\n' "$salida"
# Sin pruebas ejecutadas no hay nada comprobado, aunque la herramienta devuelva 0.
if [ "${tipos[0]}" = python ] && grep -q '^Ran 0 tests' <<<"$salida"; then
  no_corrida "el archivo no tiene pruebas"
fi
if [ "${tipos[0]}" = go ] && [ "$rc" -eq 0 ] && ! grep -q '^--- PASS' <<<"$salida"; then
  no_corrida "no pasó ninguna prueba"
fi
echo "RESULTADO: $([ "$rc" -eq 0 ] && echo PASO || echo FALLO) ($modulo)"
exit "$rc"
