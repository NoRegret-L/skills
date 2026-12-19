'use strict';
const ELK=require('elkjs/lib/elk.bundled.js');
const assert=require('node:assert/strict');
async function main(){
 const elk=new ELK({algorithms:['layered','sporeOverlap']});
 const algorithms=await elk.knownLayoutAlgorithms();
 assert(algorithms.some(a=>a.id==='org.eclipse.elk.sporeOverlap'),'SPOrE not registered');
 const g=await elk.layout({id:'root',layoutOptions:{'elk.algorithm':'org.eclipse.elk.sporeOverlap'},children:[{id:'a',x:0,y:0,width:30,height:30},{id:'b',x:5,y:5,width:30,height:30}]});
 const [a,b]=g.children;
 assert(a.x+a.width<=b.x||b.x+b.width<=a.x||a.y+a.height<=b.y||b.y+b.height<=a.y,'SPOrE overlap remains');
 console.log('SPOrE probe passed');
}
main().catch(e=>{console.error(e);process.exitCode=1;});
