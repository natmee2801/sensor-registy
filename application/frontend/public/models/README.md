# Board models

Built assets for the 3D scene. They are generated, so don't edit them by hand.

| File | What |
|---|---|
| `wallbox.glb` | The wallbox-2ch PCB, exported from KiCad and meshopt-compressed. Nodes are named by reference designator (`K1`, `K2`, `J2`, …). Gzip on the server brings ~2.4 MB down to ~0.3 MB. |
| `wallbox.png` | Static render, used when WebGL is unavailable |
| `wallbox-layout.json` | Board outline and footprint placements (mm), parsed from the `.kicad_pcb`. It covers parts with no 3D model too (`U1` NodeMCU, `J5` OLED). |

Source: `hardware/wallbox-2ch/wallbox-2ch.kicad_pcb` (branch `feat/kicad-wallbox-board`).

Regenerate with KiCad 10 installed:

```sh
npm --prefix application/frontend run board:export
# kicad-cli elsewhere?  KICAD_CLI=/path/to/kicad-cli npm run board:export
```
