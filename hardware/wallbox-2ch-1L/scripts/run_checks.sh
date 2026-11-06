#!/usr/bin/env bash
# Full verification: circuit invariants -> ERC -> schematic/design parity -> DRC (+ schematic parity).
# Run from hardware/wallbox-2ch-1L:  bash scripts/run_checks.sh
set -euo pipefail
cd "$(dirname "$0")/.."
KBIN="${LOCALAPPDATA}/Programs/KiCad/10.0/bin"
KPY="$KBIN/python.exe"; KCLI="$KBIN/kicad-cli.exe"
mkdir -p build
"$KPY" -I scripts/check_design.py
"$KCLI" sch erc --severity-error --exit-code-violations -o build/erc.rpt wallbox-2ch-1L.kicad_sch >/dev/null && echo "ERC OK"
"$KPY" -I scripts/check_parity.py
"$KPY" -I scripts/drc_summary.py 0 && echo "DRC OK (no errors)"
"$KPY" -I scripts/check_pcb.py
