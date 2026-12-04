#!/usr/bin/env bash
# Builds report/build/m1.pdf (Milestone 1: theory and data) from report/m1/m1.md with pandoc + tectonic.
#
#   bash report/m1/build.sh
#
# Same tools as report/build.sh: pandoc (>= 3) and tectonic on PATH, or their paths in $PANDOC / $TECTONIC.
# The instance plot is redrawn from the committed team instance first (into report/build/, which is not committed).
# Names and the seed digits come from report/private.yaml (never committed, D10) when it exists:
#   author: ["Name A", "Name B", "Name C"]
#   seed_digits: "1234 + 5678 + 4107"
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$(cd ../.. && pwd)

PANDOC=${PANDOC:-pandoc}
TECTONIC=${TECTONIC:-tectonic}
PY=$ROOT/.venv/bin/python
[ -x "$PY" ] || PY=$ROOT/.venv/Scripts/python.exe

mkdir -p ../build
(cd "$ROOT" && PYTHONPATH=src "$PY" -c "
from medidrone.instance import load_medidrone
from medidrone.viz import plot_instance
plot_instance(load_medidrone(), 'report/build/m1_instance.png', title='MediDrone team instance (seed 11019)')")

META=(--metadata-file=metadata.yaml)
[ -f ../private.yaml ] && META+=(--metadata-file=../private.yaml)
SEP=":"                                   # pandoc separates resource paths with ';' on Windows
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) SEP=";" ;; esac

"$PANDOC" "${META[@]}" m1.md --lua-filter=private_vars.lua --number-sections --resource-path=".${SEP}../build" \
  --pdf-engine="$TECTONIC" -o ../build/m1.pdf
echo "wrote report/build/m1.pdf"
