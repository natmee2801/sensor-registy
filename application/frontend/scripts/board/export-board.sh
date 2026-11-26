#!/usr/bin/env bash
# Regenerate the 3D board assets in public/models from the KiCad project.
# Run from application/frontend:  npm run board:export
set -euo pipefail
cd "$(dirname "$0")/../.."

PCB="../../hardware/wallbox-2ch/wallbox-2ch.kicad_pcb"
OUT="public/models"
KCLI="${KICAD_CLI:-${LOCALAPPDATA:-}/Programs/KiCad/10.0/bin/kicad-cli.exe}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$OUT"

"$KCLI" pcb export glb --subst-models --include-tracks --include-pads --include-zones \
  --include-silkscreen --include-soldermask -o "$TMP/raw.glb" "$PCB"

"$KCLI" pcb render --side top --quality high --width 1600 --height 900 \
  --background transparent --rotate '-35,0,0' --perspective -o "$OUT/wallbox.png" "$PCB"

# keep the node tree: K1/K2/J2/… are animated by name
npx gltf-transform optimize "$TMP/raw.glb" "$OUT/wallbox.glb" \
  --compress meshopt --texture-compress false \
  --flatten false --join false --instance false --palette false

npx tsx scripts/board/build-layout.ts "$PCB" "$OUT/wallbox-layout.json"

ls -la "$OUT"
