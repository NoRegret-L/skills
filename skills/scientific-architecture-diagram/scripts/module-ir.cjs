'use strict';
function verifyModuleIR(nodes,edges,modules){
 const byId=new Map(),ports=new Map(),expected=new Set(),actual=new Set();
 for(const m of modules){
  if(!m.id||byId.has(m.id)||!nodes.has(m.id))throw Error('Invalid module ID');
  byId.set(m.id,m);
  const n=nodes.get(m.id);
  if(n.children?.length)throw Error('Module contract requires leaf abstraction '+m.id);
  for(const direction of ['input','output']){
   const ps=(n.ports||[]).filter(p=>p.direction===direction);
   const vs=m[direction+'s'];
   if(ps.length!==vs.length)throw Error('Module port count mismatch '+m.id);
   ps.forEach((p,i)=>ports.set(p.id,{module:m.id,direction,value:vs[i]}));
  }
 }
 for(const a of ports.values())for(const z of ports.values())
  if(a.direction==='output'&&z.direction==='input'&&a.value===z.value)expected.add(JSON.stringify([a.module,z.module,a.value]));
 for(const e of edges){
  const a=ports.get(e.sources[0]),z=ports.get(e.targets[0]);
  if(!a||!z||a.direction!=='output'||z.direction!=='input'||a.value!==z.value)throw Error('Module edge identity mismatch '+e.id);
  const k=JSON.stringify([a.module,z.module,a.value]);
  if(actual.has(k))throw Error('Duplicate module edge '+e.id);
  actual.add(k);
 }
 if(actual.size!==expected.size||[...expected].some(k=>!actual.has(k)))throw Error('Missing module edge');
 for(const n of nodes.values())if(!n.children?.length&&!byId.has(n.id))throw Error('Unmapped leaf '+n.id);
 return true;
}
module.exports={verifyModuleIR};
