'use strict';
const {Resvg}=require('@resvg/resvg-js');
const {svgPathBbox}=require('svg-path-bbox');
const font=12,pad=font/2;
function measure(body){
  const svg='<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" overflow="visible">'+body+'</svg>';
  const r=new Resvg(svg);
  if(typeof r.getBBox!=='function')throw Error('resvg getBBox unavailable');
  const b=r.getBBox();
  if(!b||![b.x,b.y,b.width,b.height].every(Number.isFinite))throw Error('Cannot measure content; check fonts');
  return b;
}
function prepare(n,m,esc,scale){
  if(n.axes&&(!n.shape||n.axes.length!==n.shape.length))throw Error('Axis/shape mismatch '+n.id);
  if(['tensor','matrix','feature-map'].includes(n.kind)&&!n.shape)throw Error('Missing shape '+n.id);
  if(n.kind==='matrix'&&n.shape.length!==2)throw Error('Matrix rank must be two '+n.id);
  const values=(n.ports||[]).filter(p=>p.valueShape).map(p=>p.id+' ['+p.valueShape.join(' × ')+']'+(p.valueAxes?' ('+p.valueAxes.join(', ')+')':''));
  const label=n.label+(values.length?' · '+values.join('; '):'')+(scale===0?' (schematic; not to scale)':'')+(n.operation?' · '+n.operation:'')+(n.shape?' ['+n.shape.join(' × ')+']':'')+(n.axes?' ('+n.axes.join(', ')+')':'');
  const parts=[];
  function add(body,b){parts.push({body,b});}
  if(label){const body='<text x="0" y="0" font-family="sans-serif" font-size="'+font+'" fill="#101828">'+esc(label)+'</text>';add(body,measure(body));}
  if(['tensor','matrix','feature-map'].includes(n.kind)){
    // Schematic glyph, not a quantitative mapping of dimension magnitudes.
    const w=scale?n.shape[1]*scale:font*4,h=scale?n.shape[0]*scale:font*3,d=scale&&n.shape.length===3?n.shape[2]*scale:font;
    const paths=n.kind==='matrix'||n.shape.length===2?['M0 0 H'+w+' V'+h+' H0 Z','M0 '+h/2+' H'+w,'M'+w/2+' 0 V'+h]:['M0 0 H'+w+' V'+h+' H0 Z','M0 0 L'+d+' '+(-d)+' H'+(w+d)+' L'+w+' 0','M'+w+' 0 L'+(w+d)+' '+(-d)+' V'+(h-d)+' L'+w+' '+h];
    const bounds=paths.map(svgPathBbox);
    const x=Math.min(...bounds.map(b=>b[0]))-.5,y=Math.min(...bounds.map(b=>b[1]))-.5;
    const right=Math.max(...bounds.map(b=>b[2]))+.5,bottom=Math.max(...bounds.map(b=>b[3]))+.5;
    add('<g fill="none" stroke="#344054">'+paths.map(d=>'<path d="'+d+'"/>').join('')+'</g>',{x,y,width:right-x,height:bottom-y});
  }
  if(m){
    if(/\bid\s*=|\b(?:href|xlink:href)\s*=|url\s*\(/i.test(m.svg))throw Error('Formula requires reference-aware embedding: '+n.id);
    const vb=m.viewBox.trim().split(/\s+/).map(Number);
    if(vb.length!==4||!vb.every(Number.isFinite)||vb[2]<=0||vb[3]<=0)throw Error('Invalid formula viewBox');
    // MathJax SVG uses 1000 units per em; preserve common typographic scale.
    const scale=font/1000;
    const body=m.svg.replace(/^<svg\b[^>]*>/,'').replace(/<\/svg>\s*$/,'');
    const w=vb[2]*scale,h=vb[3]*scale;
    add('<svg width="'+w+'" height="'+h+'" viewBox="'+esc(m.viewBox)+'" data-tex="'+esc(m.tex)+'" color="#101828">'+body+'</svg>',{x:0,y:0,width:w,height:h});
  }
  const width=Math.max(n.width||0,2*pad+Math.max(0,...parts.map(p=>p.b.width)));
  const height=Math.max(n.height||0,2*pad+parts.reduce((s,p)=>s+p.b.height,0)+Math.max(0,parts.length-1)*pad);
  return {width,height,pad,parts};
}
function glyph(m){let y=m.pad;return m.parts.map(p=>{const x=(m.width-p.b.width)/2-p.b.x,dy=y-p.b.y;y+=p.b.height+m.pad;return '<g transform="translate('+x+' '+dy+')">'+p.body+'</g>';}).join('');}
module.exports={prepare,glyph,measure};
