#!/usr/bin/env bash
# Reproduce the lab's TLC runs with pinned tool versions (see LAB.md, "Pinned tools").
#
#   lab/run-tlc.sh e1  [seconds] [cfg]       BFS model checking of MCetcdraft (default 1200 s, tla/MCetcdraft.cfg)
#   lab/run-tlc.sh sim [seconds]             random simulation of MCetcdraft, depth 100, seed 1 (default 600 s)
#   lab/run-tlc.sh e2  [max_lines] [cfg]     trace validation of tla/example.ndjson (optional prefix and config)
#   lab/run-tlc.sh e7  [max_lines]           as e2, with lab/e7/cache-bootstrap-indices.patch applied to a copy
#
# cfg is relative to the repo root, e.g. lab/cfg/MCetcdraft-small.cfg or lab/cfg/no-both.cfg.
# TOOLS must point at a folder holding the two pinned jars. Run from the repo root.
set -euo pipefail

TOOLS="${TOOLS:-../tools/tla}"
TOOLS="$(cd "${TOOLS}" && pwd)"
TLA2TOOLS="${TOOLS}/tla2tools-1.8.0.jar"
CM="${TOOLS}/CommunityModules-deps-202611060952.jar"
SEP=":"; case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) SEP=";";; esac
CP="${TLA2TOOLS}${SEP}${CM}"
ROOT="$(pwd)"
LAB="${ROOT}/lab"
mkdir -p "${LAB}/results" "${LAB}/tmp"

abs_cfg() { case "$1" in /*) echo "$1";; *) echo "${ROOT}/$1";; esac; }

prepare_trace() {
  # Same preprocessing as tla/validate.sh, applied to a copy (validate.sh edits traces in place).
  cp tla/example.ndjson "${LAB}/tmp/example.ndjson"
  sed -i -E 's/^[^{]+//' "${LAB}/tmp/example.ndjson"
  sort -t":" -k 3 "${LAB}/tmp/example.ndjson" -o "${LAB}/tmp/example.sorted.ndjson"
}

validate() {  # $1 = spec dir, $2 = cfg, $3 = log name, $4 = max lines (optional)
  ( cd "$1"
    if [ -n "${4:-}" ]; then export MAX_TRACE="$4"; fi
    JSON="${LAB}/tmp/example.sorted.ndjson" java -XX:+UseParallelGC -cp "${CP}" tlc2.TLC \
      -config "$2" Traceetcdraft.tla -lncheck final \
      -metadir "${LAB}/tmp/states-e2" -fpmem 0.5 -workers 1 \
      > "${LAB}/results/$3.log" 2>&1 || true )
}

case "${1:-}" in
  e1)
    secs="${2:-1200}"; cfg="$(abs_cfg "${3:-tla/MCetcdraft.cfg}")"
    ( cd tla
      timeout "${secs}" java -XX:+UseParallelGC -Xmx8g -cp "${CP}" tlc2.TLC \
        -config "${cfg}" MCetcdraft.tla -lncheck final \
        -metadir "${LAB}/tmp/states-e1" -fpmem 0.4 -workers 16 \
        > "${LAB}/results/E1-$(basename "${cfg}" .cfg).log" 2>&1 || true )
    ;;
  sim)
    secs="${2:-600}"
    ( cd tla
      timeout "${secs}" java -XX:+UseParallelGC -Xmx8g -cp "${CP}" tlc2.TLC \
        -config MCetcdraft.cfg MCetcdraft.tla -simulate -depth 100 -seed 1 \
        -metadir "${LAB}/tmp/states-sim" -workers 16 \
        > "${LAB}/results/E1c-simulate.log" 2>&1 || true )
    ;;
  e2)
    prepare_trace
    cfg="$(abs_cfg "${3:-tla/Traceetcdraft.cfg}")"
    validate tla "${cfg}" "E2-$(basename "${cfg}" .cfg)${2:+-prefix$2}" "${2:-}"
    ;;
  e7)
    prepare_trace
    rm -rf "${LAB}/tmp/e7" && mkdir -p "${LAB}/tmp/e7/tla"
    cp tla/etcdraft.tla tla/Traceetcdraft.tla tla/Traceetcdraft.cfg "${LAB}/tmp/e7/tla/"
    git apply --directory=lab/tmp/e7 --unsafe-paths "${LAB}/e7/cache-bootstrap-indices.patch"
    validate "${LAB}/tmp/e7/tla" Traceetcdraft.cfg "E7-cached${2:+-prefix$2}" "${2:-}"
    ;;
  *)
    sed -n '2,10p' "$0"; exit 1;;
esac
