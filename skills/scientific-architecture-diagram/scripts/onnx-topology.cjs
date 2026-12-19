'use strict';
// Strict named, single-operator mapping. Abstract modules require a separate contract.
function verifyTopology(nodes,edges,graph){
 const ops=new Map();
 for(const op of graph.nodes){
  if(!op.id||ops.has(op.id))throw Error('ONNX topology requires unique named operators');
  ops.set(op.id,op);
 }
 const ports=new Map();
 for(const n of nodes.values())for(const p of n.ports||[])ports.set(p.id,{owner:n.id,port:p});
 const seen=new Set();
 for(const n of nodes.values()){
  if(!n.shapeRule&&!n.operation&&!ops.has(n.id))continue;
  const op=ops.get(n.id);
  if(!op)throw Error('Missing ONNX operator '+n.id);
  if(op.domain&&op.domain!=='ai.onnx')throw Error('Unsupported ONNX domain '+op.domain);
  if((n.shapeRule?.op??n.operation)!==op.op)throw Error('ONNX operator mismatch '+n.id);
  if(op.unsupportedAttributes?.length)throw Error('Unsupported ONNX attributes '+n.id);
  const attrs=op.attributes??{};
  for(const key of Object.keys(attrs)){
   if(!['axis','perm'].includes(key)||!n.shapeRule||JSON.stringify(n.shapeRule[key])!==JSON.stringify(attrs[key]))throw Error('ONNX attribute mismatch '+n.id+' '+key);
  }
  for(const key of ['axis','perm'])if(n.shapeRule?.[key]!==undefined&&!Object.hasOwn(attrs,key))throw Error('Unverified ONNX attribute '+n.id+' '+key);
  seen.add(n.id);
  const incoming=edges.filter(e=>(ports.get(e.targets[0])?.owner??e.targets[0])===n.id);
  const expected=op.inputs.map((v,i)=>[v,i]).filter(([v])=>v!=='');
  if(incoming.length!==expected.length)throw Error('ONNX input count mismatch '+n.id);
  for(const [v,i] of expected){
   const matches=incoming.filter(e=>(e.inputIndex??(incoming.length===1?0:-1))===i);
   if(matches.length!==1)throw Error('ONNX input index mismatch '+n.id);
   const src=matches[0].sources[0];
   const owner=ports.get(src)?.owner??src;
   const producer=ops.get(owner);
   const value=producer&&!ports.has(src)&&producer.outputs.length===1?producer.outputs[0]:src;
   if(value!==v||producer&&!producer.outputs.includes(value))throw Error('ONNX input identity mismatch '+n.id+' input '+i);
   if(!producer&&graph.nodes.some(o=>o.outputs.includes(value)))throw Error('Missing ONNX producer '+value);
  }
  const outputs=(n.ports||[]).filter(p=>p.direction==='output').map(p=>p.id);
  if(outputs.length&&JSON.stringify(outputs)!==JSON.stringify(op.outputs.filter(Boolean)))throw Error('ONNX output identity mismatch '+n.id);
  if(!outputs.length&&op.outputs.filter(Boolean).length!==1)throw Error('Explicit ONNX output ports required '+n.id);
 }
 if(seen.size!==ops.size||!seen.size)throw Error('Incomplete ONNX operator coverage');
 return seen.size;
}
module.exports={verifyTopology};
