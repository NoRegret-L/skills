'use strict';
function verifyValues(nodes,values){
 let count=0;
 for(const n of nodes.values()){
 for(const v of [n,...(n.ports||[])]){
 const shape=v.valueShape??v.shape;
 if(!shape)continue;
 if(!Object.hasOwn(values,v.id))throw Error('Missing ONNX Value ID '+v.id);
 const actual=values[v.id];
 if(!Array.isArray(actual)||actual.length!==shape.length||actual.some((d,i)=>!Number.isInteger(d)||d!==shape[i]))throw Error('ONNX shape mismatch or unresolved dimension '+v.id);
 count++;
 }
 }
 if(!count)throw Error('No matching ONNX Value IDs');
 return count;
}
module.exports={verifyValues};
