'use strict';
// Concrete positive dimensions only; ONNX operator semantics, not ONNX Runtime.
const equal=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
function broadcast(a,b){const out=[];for(let i=1;i<=Math.max(a.length,b.length);i++){const x=a[a.length-i]??1,y=b[b.length-i]??1;if(x!==y&&x!==1&&y!==1)throw Error('Broadcast mismatch');out.unshift(Math.max(x,y));}return out;}
function infer(r,ss,target){
 const a=ss[0],b=ss[1];const arity=n=>{if(ss.length!==n)throw Error('Invalid input count');};
 switch(r.op){
 case 'Add':case 'Mul':arity(2);return broadcast(a,b);
 case 'MatMul':{arity(2);const x=a.length===1?[1,...a]:a,y=b.length===1?[...b,1]:b;if(x.at(-1)!==y.at(-2))throw Error('MatMul contraction mismatch');return [...broadcast(x.slice(0,-2),y.slice(0,-2)),...(a.length===1?[]:[x.at(-2)]),...(b.length===1?[]:[y.at(-1)])];}
 case 'Reshape':arity(1);if(!target||a.reduce((x,y)=>x*BigInt(y),1n)!==target.reduce((x,y)=>x*BigInt(y),1n))throw Error('Reshape element count mismatch');return target;
 case 'Transpose':{arity(1);const p=r.perm??a.map((_,i)=>a.length-i-1);if(p.length!==a.length||new Set(p).size!==a.length||p.some(i=>i<0||i>=a.length))throw Error('Invalid permutation');return p.map(i=>a[i]);}
 case 'Concat':{const axis=r.axis<0?r.axis+a.length:r.axis;if(!Number.isInteger(axis)||axis<0||axis>=a.length)throw Error('Invalid concat axis');const out=[...a];out[axis]=0;for(const s of ss){if(s.length!==a.length||s.some((v,i)=>i!==axis&&v!==a[i]))throw Error('Concat mismatch');out[axis]+=s[axis];}return out;}
 default:throw Error('Unsupported shape rule');
 }
}
function validateShapes(nodes,edges,owners=new Map()){
 const owner=id=>owners.get(id)||id;
 const ports=new Map();
 for(const n of nodes.values())for(const p of n.ports||[]){ports.set(p.id,p);if(p.valueAxes&&(!p.valueShape||p.valueAxes.length!==p.valueShape.length))throw Error('Value axis mismatch '+p.id);if(p.valueShape&&p.direction!=='output')throw Error('Value shape requires output port '+p.id);if(p.valueShape&&n.shapeRule)throw Error('Multi-output shape inference not supported '+n.id);}
 const incoming=new Map();
 for(const e of edges){if(ports.get(e.sources[0])?.direction==='input'||ports.get(e.targets[0])?.direction==='output')throw Error('Invalid port direction '+e.id);const target=owner(e.targets[0]);const list=incoming.get(target)||[];list.push(e);incoming.set(target,list);}
 const active=new Set(),done=new Set();
 function visit(id){
  if(done.has(id))return;
  if(active.has(id))throw Error('Cyclic shape dependency '+id);
  const n=nodes.get(id);if(!n?.shapeRule)return;
  active.add(id);
  const es=incoming.get(id)||[];
  if(!es.length)throw Error('Missing dataflow inputs '+id);
  let ordered;
  if(es.length===1&&es[0].inputIndex===undefined)ordered=es;
  else {ordered=[...es].sort((a,b)=>a.inputIndex-b.inputIndex);if(ordered.some((e,i)=>e.inputIndex!==i))throw Error('Explicit contiguous inputIndex required '+id);}
  const inputs=ordered.map(e=>owner(e.sources[0]));
  if(n.shapeRule.inputs&&!equal(inputs,n.shapeRule.inputs))throw Error('Legacy shape inputs disagree with edges '+id);
  const ss=inputs.map((src,i)=>{visit(src);const port=ports.get(ordered[i].sources[0]);const n=nodes.get(src);if(n?.ports?.some(p=>p.valueShape)&&!port?.valueShape)throw Error('Explicit output Value required '+src);const shape=port?.valueShape??n?.shape;if(!shape)throw Error('Missing input shape '+src);return shape;});
  const out=infer(n.shapeRule,ss,n.shape);
  if(!n.shape||!equal(out,n.shape))throw Error('Output shape mismatch '+id+': '+out.join('x'));
  active.delete(id);done.add(id);
 }
 for(const id of nodes.keys())visit(id);
}
function scales(nodes){const groups=new Map(),out=new Map();for(const n of nodes.values()){if(!n.comparisonGroup)continue;if(!['matrix','tensor','feature-map'].includes(n.kind)||!n.shape||![2,3].includes(n.shape.length)||!n.axes||n.axes.length!==n.shape.length)throw Error('Comparison group requires explicit 2D/3D axes '+n.id);const group=groups.get(n.comparisonGroup)||[];if(group.length&&(!equal(group[0].axes,n.axes)||group[0].kind!==n.kind))throw Error('Incompatible comparison group '+n.comparisonGroup);group.push(n);groups.set(n.comparisonGroup,group);}
 for(const group of groups.values()){const max=Math.max(...group.flatMap(n=>n.shape));const s=48/max;const min=Math.min(...group.flatMap(n=>n.shape));for(const n of group)out.set(n.id,s*min>=1?s:0);}return out;}
module.exports={infer,validateShapes,scales};
