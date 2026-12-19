'use strict';
const fs = require('node:fs');
const ELK = require('elkjs/lib/elk.bundled.js');
async function main() {
  const [input, output] = process.argv.slice(2);
  if (!input || !output) throw new Error('Usage: node layout.cjs graph.json layout.json');
  const graph = JSON.parse(fs.readFileSync(input, 'utf8'));
  graph.layoutOptions = {'elk.validateGraph':'true','elk.algorithm':'layered','elk.hierarchyHandling':'INCLUDE_CHILDREN','elk.edgeRouting':'ORTHOGONAL', ...graph.layoutOptions};
  const result = await new ELK().layout(graph);
  if(process.env.DIAGRAM_ROUTER==='libavoid')await require('./routing.cjs').reroute(result);
  fs.writeFileSync(output, JSON.stringify(result, null, 2));
}
main().catch(e => { console.error(e); process.exitCode = 1; });
