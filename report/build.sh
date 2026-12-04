#!/usr/bin/env bash
# Builds report/build/report.pdf from the Markdown chapters with pandoc + tectonic.
#
#   bash report/build.sh
#
# Needs pandoc (>= 3) and tectonic on PATH, or their paths in $PANDOC / $TECTONIC.
# Names, student IDs and the course code go into report/private.yaml, which is never committed (D10).
set -euo pipefail
cd "$(dirname "$0")"

PANDOC=${PANDOC:-pandoc}
TECTONIC=${TECTONIC:-tectonic}
CHAPTERS=(
  01_introduction.md
  02_complexity.md
  03_methods.md
  04_own_complexity.md
  05_experiments.md
  06_discussion.md
  07_references.md
  appendix_start.md
  appendix_a.md
  ai_usage.md
)
META=(--metadata-file=metadata.yaml)
[ -f private.yaml ] && META+=(--metadata-file=private.yaml)

SEP=":"                                       # pandoc's search-path separator: ';' on Windows
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) SEP=";" ;; esac

mkdir -p build
# include.lua pulls in tables/*.md and checks figures/*.pdf (both written by experiments/make_figures.py);
# m1/private_vars.lua fills [..]{.private key=...} spans from private.yaml (the seed digits, D10), as in the M1 report
if ! "$PANDOC" "${META[@]}" "${CHAPTERS[@]}" --number-sections --resource-path=".${SEP}.." --lua-filter=include.lua \
  --lua-filter=m1/private_vars.lua --pdf-engine="$TECTONIC" -o build/report.pdf 2> build/pandoc.log; then
  cat build/pandoc.log >&2
  exit 1
fi
grep -v "include.lua: missing" build/pandoc.log >&2 || true
todo=$( (cat "${CHAPTERS[@]}" metadata.yaml | grep -o "TODO" || true) | wc -l | tr -d ' ')
gaps=$(grep -c "include.lua: missing" build/pandoc.log || true)
echo "build/report.pdf written; $todo TODO markers left, $gaps generated tables/figures still missing"
[ -f private.yaml ] || echo "note: no report/private.yaml, so the names and the seed digits show as TODO in the PDF"
