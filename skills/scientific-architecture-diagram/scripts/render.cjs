'use strict';
const fs = require('node:fs');
const {Resvg} = require('@resvg/resvg-js');
const [input, output, width] = process.argv.slice(2);
if (!input || !output) throw new Error('Usage: node render.cjs final.svg preview.png [width]');
const options = {};
if (width !== undefined) {
  const value = Number(width);
  if (!Number.isSafeInteger(value) || value <= 0) throw new Error('Invalid width');
  options.fitTo = {mode:'width',value};
}
fs.writeFileSync(output,new Resvg(fs.readFileSync(input),options).render().asPng());
