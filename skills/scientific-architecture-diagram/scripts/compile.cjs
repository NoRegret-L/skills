'use strict';
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const Ajv = require('ajv');
const {Box, Segment, Point} = require('@flatten-js/core');
const {prepare, glyph} = require('./geometry.cjs');
const {validateShapes, scales} = require('./shapes.cjs');
const {repair} = require('./repair.cjs');
const {fitCanvas,validateRoutes,sceneBounds}=require('./quality.cjs');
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
const owners=new Map();
for(const n of originals.values())for(const p of n.ports||[])owners.set(p.id,n.id);
validateShapes(originals,edges,owners);
if(process.env.DIAGRAM_ONNX_VALUES)require('./onnx-values.cjs').verifyValues(originals,JSON.parse(fs.readFileSync(process.env.DIAGRAM_ONNX_VALUES,'utf8')));
if(process.env.DIAGRAM_ONNX_TOPOLOGY){
 const graph=JSON.parse(fs.readFileSync(process.env.DIAGRAM_ONNX_TOPOLOGY,'utf8'));
 require('./onnx-topology.cjs').verifyTopology(originals,edges,graph);
 const values={...graph.values};
 for(const op of graph.nodes)if(op.outputs.length===1&&Object.hasOwn(values,op.outputs[0]))values[op.id]=values[op.outputs[0]];
 require('./onnx-values.cjs').verifyValues(originals,values);
}
if(process.env.DIAGRAM_ONNX_MODULES||process.env.DIAGRAM_ONNX_MODEL){
 if(!process.env.DIAGRAM_ONNX_MODULES||!process.env.DIAGRAM_ONNX_MODEL)throw Error('Both ONNX model and module manifest required');
 const manifest=process.env.DIAGRAM_ONNX_MODULES;
 execFileSync('python3',[path.join(__dirname,'onnx_subgraphs.py'),process.env.DIAGRAM_ONNX_MODEL,manifest],{stdio:'inherit'});
 require('./module-ir.cjs').verifyModuleIR(originals,edges,JSON.parse(fs.readFileSync(manifest,'utf8')));
}
const scaleMap=scales(originals);
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'scientific-diagram-'));
const file=n=>path.join(tmp,n);
const run=(script,...args)=>execFileSync(process.execPath,[path.join(__dirname,script),...args],{stdio:'inherit'});
try {
  const texNodes=[...originals.values()].filter(n=>n.tex);
  fs.writeFileSync(file('tex.json'),JSON.stringify(texNodes.map(n=>n.tex)));
  run('math.cjs',file('tex.json'),file('math.json'));
  const math=new Map(JSON.parse(fs.readFileSync(file('math.json'),'utf8')).map((m,i)=>[texNodes[i].id,m]));
  const measured = new Map([...originals.values()].filter(n=>n!==ir).map(n=>[n.id,prepare(n,math.get(n.id),esc,scaleMap.get(n.id))]));
  function clean(n){const {label,tex,source,kind,shape,axes,operation,comparisonGroup,shapeRule,...rest}=n; const m=measured.get(n.id); if(m){rest.width=m.width;rest.height=m.height;if(n.children?.length)rest.layoutOptions={...rest.layoutOptions,'elk.padding':`[top=${m.height},left=${m.pad},bottom=${m.pad},right=${m.pad}]`};}return {...rest,...(n.ports?{ports:n.ports.map(({valueShape,valueAxes,direction,...p})=>p)}:{}),...(n.children?{children:n.children.map(clean)}:{}),...(n.edges?{edges:n.edges.map(({source,inputIndex,...e})=>e)}:{})};}
  fs.writeFileSync(file('graph.json'),JSON.stringify(clean(ir)));
  run('layout.cjs',file('graph.json'),file('layout.json'));
  const layout=JSON.parse(fs.readFileSync(file('layout.json'),'utf8'));
  repair(layout,ir);
  const boxes=[], routes=[], backgrounds=[], labels=[], problems=[];
  function walk(n,ox=0,oy=0,anc=[]){
    const x=ox+(n.x||0),y=oy+(n.y||0),root=anc.length===0;
    if(!root){
      const w=n.width,h=n.height,orig=originals.get(n.id);
      if(![x,y,w,h].every(Number.isFinite)||w<=0||h<=0)throw Error('Invalid geometry '+n.id);
      const box=new Box(x,y,x+w,y+h);
      boxes.push({id:n.id,box,anc,ports:(n.ports||[]).map(p=>p.id)});
      backgrounds.push('<rect id="'+esc('node-'+n.id)+'" x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="4" fill="'+(n.children?.length?'#f5f7fa':'#ffffff')+'" stroke="#344054"/>');
      const m=measured.get(n.id);
      if(w<m.width||h<m.height)throw Error('Layout shrank measured content: '+n.id);
      const gx=x+(w-m.width)/2,gy=y+(n.children?.length?0:(h-m.height)/2);
      labels.push('<g transform="translate('+gx+' '+gy+')">'+glyph(m)+'</g>');
      boxes[boxes.length-1].content=new Box(gx+m.pad,gy+m.pad,gx+m.width-m.pad,gy+m.height-m.pad);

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
  validateRoutes(routes);
  for(const a of boxes)for(const b of boxes){if(!b.anc.includes(a.id)||!a.content)continue;const A=a.content,B=b.box;if(Math.max(A.xmin,B.xmin)<Math.min(A.xmax,B.xmax)&&Math.max(A.ymin,B.ymin)<Math.min(A.ymax,B.ymax))problems.push('Container content overlaps child: '+a.id+' / '+b.id);}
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
  for(const r of routes)for(const b of boxes){
    if(!b.content)continue;
    for(let i=1;i<r.pts.length;i++){
      const a=r.pts[i-1],z=r.pts[i],seg=new Segment(new Point(a.x,a.y),new Point(z.x,z.y));
      if(b.content.contains(seg.start)||b.content.contains(seg.end)||b.content.toSegments().some(side=>seg.intersect(side).length)){problems.push('Route intersects content: '+r.id+' / '+b.id);break;}
    }
  }
  if(problems.length)throw Error(problems.join('\n'));
  const w=layout.width,h=layout.height;
  if(![w,h].every(v=>Number.isFinite(v)&&v>0))throw Error('Invalid canvas');
  const lines=routes.map(r=>'<polyline fill="none" stroke="#344054" stroke-linejoin="round" marker-end="url(#diagram-arrow)" points="'+r.pts.map(p=>p.x+','+p.y).join(' ')+'"/>');
  const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="0 0 '+w+' '+h+'"><metadata>'+esc(JSON.stringify(ir))+'</metadata><defs><marker id="diagram-arrow" markerWidth="7" markerHeight="7" refX="7" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7 Z" fill="#344054"/></marker></defs>'+backgrounds.join('')+lines.join('')+labels.join('')+'</svg>';
  fs.writeFileSync(output,fitCanvas(svg,w,h,sceneBounds(boxes,routes)));
  if(preview)run('render.cjs',output,preview);
  console.error('Measured content and coarse geometry checks completed; marker, stroke, exact glyph collision and scientific correctness require separate review.');
} finally {fs.rmSync(tmp,{recursive:true,force:true});}
