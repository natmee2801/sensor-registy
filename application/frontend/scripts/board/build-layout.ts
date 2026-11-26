// Usage: tsx scripts/board/build-layout.ts <board.kicad_pcb> <out.json>
import { readFileSync, writeFileSync } from 'node:fs'
import { parseKicadLayout } from './kicadLayout.ts'

const [pcbPath, outPath] = process.argv.slice(2)
if (!pcbPath || !outPath) {
  console.error('usage: build-layout <board.kicad_pcb> <out.json>')
  process.exit(2)
}

const layout = parseKicadLayout(readFileSync(pcbPath, 'utf8'))
writeFileSync(outPath, JSON.stringify(layout, null, 2) + '\n')
console.log(`layout: ${Object.keys(layout.footprints).length} footprints → ${outPath}`)
