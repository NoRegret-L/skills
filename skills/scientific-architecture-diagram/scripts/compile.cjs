'use strict';
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const Ajv = require('ajv');
const {Box, Segment, Point} = require('@flatten-js/core');
const schema = require('../ir.schema.json');
const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
const [input,output,preview] = process.argv.slice(2);
if (!input || !output) throw Error('Usage: node compile.cjs ir.json final.svg [preview.png]');
const ir = JSON.parse(fs.readFileSync(input,'utf8'));
const validate = new Ajv({allErrors:true}).compile(schema);
if (!validate(ir)) throw Error(JSON.stringify(validate.errors));
const ids = new Set(), endpoints = new Set(), edges = [], originals = new Map();
function register(id){if(ids.has(id)) throw Error('Duplicate ID: '+id);ids.add(id);}
function scan(n,root=false){
  register(n.id); originals.set(n.id,n);
  if(!root) endpoints.add(n.id);
  for(const p of n.ports||[]){register(p.id);endpoints.add(p.id);}
  for(const e of n.edges||[]){register(e.id);edges.push(e);}
  for(const c of n.children||[])scan(c);
}
scan(ir,true);
for(const e of edges)for(const id of [...e.sources,...e.targets])if(!endpoints.has(id))throw Error('Unknown endpoint: '+id);
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'scientific-diagram-'));
const file=n=>path.join(tmp,n);
const run=(script,...args)=>execFileSync(process.execPath,[path.join(__dirname,script),...args],{stdio:'inherit'});
try {
  const texNodes=[...originals.values()].filter(n=>n.tex);
  fs.writeFileSync(file('tex.json'),JSON.stringify(texNodes.map(n=>n.tex)));
  run('math.cjs',file('tex.json'),file('math.json'));
  const math=new Map(JSON.parse(fs.readFileSync(file('math.json'),'utf8')).map((m,i)=>[texNodes[i].id,m]));
  function clean(n){const {label,tex,source,...rest}=n;return {...rest,...(n.children?{children:n.children.map(clean)}:{}),...(n.edges?{edges:n.edges.map(({source,...e})=>e)}:{})};}
  fs.writeFileSync(file('graph.json'),JSON.stringify(clean(ir)));
  run('layout.cjs',file('graph.json'),file('layout.json'));
  const layout=JSON.parse(fs.readFileSync(file('layout.json'),'utf8'));
  const boxes=[], routes=[], backgrounds=[], labels=[], problems=[];
  function walk(n,ox=0,oy=0,anc=[]){
    const x=ox+(n.x||0),y=oy+(n.y||0),root=anc.length===0;
    if(!root){
      const w=n.width,h=n.height,orig=originals.get(n.id);
      if(![x,y,w,h].every(Number.isFinite)||w<=0||h<=0)throw Error('Invalid geometry '+n.id);
      const box=new Box(x,y,x+w,y+h);
      boxes.push({id:n.id,box,anc,ports:(n.ports||[]).map(p=>p.id)});
      backgrounds.push('<rect id="'+esc('node-'+n.id)+'" x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="4" fill="'+(n.children?.length?'#f5f7fa':'#ffffff')+'" stroke="#344054"/>');
      const m=math.get(n.id);
      if(m){
        // MathJax SVG paths are local; reject IDs/references rather than silently collide.
        if(/\bid\s*=|\b(?:href|xlink:href)\s*=|url\s*\(/i.test(m.svg))throw Error('Formula requires reference-aware embedding: '+n.id);
        const vb=m.viewBox.split(/\s+/).map(Number);
        if(vb.length!==4||!vb.every(Number.isFinite)||vb[2]<=0||vb[3]<=0)throw Error('Invalid formula viewBox');
        const body=m.svg.replace(/^<svg\b[^>]*>/,'').replace(/<\/svg>\s*$/,'');
        const fw=w-12,fh=h-28;
        if(fw<=0||fh<=0)throw Error('Formula container too small '+n.id);
        labels.push('<svg x="'+(x+6)+'" y="'+(y+22)+'" width="'+fw+'" height="'+fh+'" viewBox="'+esc(m.viewBox)+'" data-tex="'+esc(m.tex)+'" color="#101828">'+body+'</svg>');
      }
      labels.push('<text x="'+(x+w/2)+'" y="'+(n.children?.length||m?y+15:y+h/2)+'" text-anchor="middle" dominant-baseline="middle" font-family="sans-serif" font-size="12" fill="#101828">'+esc(orig.label)+'</text>');
    }
    for(const e of n.edges||[]){
      if(!e.sections?.length)throw Error('Missing edge sections '+e.id);
      for(const s of e.sections){
        const pts=[s.startPoint,...(s.bendPoints||[]),s.endPoint].map(p=>({x:x+p.x,y:y+p.y}));
        routes.push({id:e.id,pts,sources:e.sources,targets:e.targets});
      }
    }
    for(const c of n.children||[])walk(c,x,y,[...anc,n.id]);
  }
  walk(layout);
  for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){
    const a=boxes[i],b=boxes[j],A=a.box,B=b.box;
    if(a.anc.includes(b.id)||b.anc.includes(a.id)){
      const [inner,outer]=a.anc.includes(b.id)?[A,B]:[B,A];
      if(inner.xmin<outer.xmin||inner.ymin<outer.ymin||inner.xmax>outer.xmax||inner.ymax>outer.ymax)problems.push('Containment: '+a.id+' / '+b.id);
    }else if(Math.max(A.xmin,B.xmin)<Math.min(A.xmax,B.xmax)&&Math.max(A.ymin,B.ymin)<Math.min(A.ymax,B.ymax))problems.push('Node overlap: '+a.id+' / '+b.id);
  }
  for(const r of routes)for(const b of boxes){
    const ends=[...r.sources,...r.targets];
    // Ancestors and endpoint boxes require port-aware clipping; explicitly excluded from this coarse check.
    if(ends.includes(b.id)||b.ports.some(p=>ends.includes(p))||boxes.some(c=>c.anc.includes(b.id)&&(ends.includes(c.id)||c.ports.some(p=>ends.includes(p)))))continue;
    for(let i=1;i<r.pts.length;i++){
      const a=r.pts[i-1],z=r.pts[i];
      const seg=new Segment(new Point(a.x,a.y),new Point(z.x,z.y));
      const B=b.box;
      if(B.contains(seg.start)||B.contains(seg.end)||B.toSegments().some(side=>seg.intersect(side).length)) {problems.push('Route intersects node: '+r.id+' / '+b.id);break;}
    }
  }
  if(problems.length)throw Error(problems.join('\n'));
  const w=layout.width,h=layout.height;
  if(![w,h].every(v=>Number.isFinite(v)&&v>0))throw Error('Invalid canvas');
  const lines=routes.map(r=>'<polyline fill="none" stroke="#344054" marker-end="url(#diagram-arrow)" points="'+r.pts.map(p=>p.x+','+p.y).join(' ')+'"/>');
  const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="0 0 '+w+' '+h+'"><metadata>'+esc(JSON.stringify(ir))+'</metadata><defs><marker id="diagram-arrow" markerWidth="7" markerHeight="7" refX="7" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7 Z" fill="#344054"/></marker></defs>'+backgrounds.join('')+lines.join('')+labels.join('')+'</svg>';
  fs.writeFileSync(output,svg);
  if(preview)run('render.cjs',output,preview);
  console.error('Coarse geometry checks completed; text, marker, endpoint clipping and scientific correctness require separate review.');
} finally {fs.rmSync(tmp,{recursive:true,force:true});}
