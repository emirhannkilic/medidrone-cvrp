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
"$PANDOC" "${META[@]}" "${CHAPTERS[@]}" --number-sections --resource-path=".${SEP}.." \
  --pdf-engine="$TECTONIC" -o build/report.pdf
todo=$(cat "${CHAPTERS[@]}" metadata.yaml | grep -o "TODO" | wc -l | tr -d ' ')
echo "build/report.pdf written; $todo TODO markers left"
