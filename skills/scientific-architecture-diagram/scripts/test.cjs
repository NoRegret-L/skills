'use strict';
const assert=require('node:assert/strict');
const {infer,scales}=require('./shapes.cjs');
const {repair}=require('./repair.cjs');
assert.deepEqual(infer({op:'MatMul'},[[64,32],[32,16]]),[64,16]);
assert.throws(()=>infer({op:'MatMul'},[[64,32],[16,64]]));
assert.deepEqual(infer({op:'Add'},[[2,1],[3]]),[2,3]);
assert.deepEqual(infer({op:'Transpose'},[[2,3]]),[3,2]);
assert.deepEqual(infer({op:'Concat',axis:-1},[[2,3],[2,4]]),[2,7]);
assert.throws(()=>infer({op:'Reshape'},[[2,3]],[5]));
const nodes=new Map([['a',{id:'a',kind:'matrix',shape:[4,8],axes:['r','c'],comparisonGroup:'g'}],['b',{id:'b',kind:'matrix',shape:[2,4],axes:['r','c'],comparisonGroup:'g'}]]);
assert.equal(scales(nodes).get('a'),scales(nodes).get('b'));
const layout={width:20,height:20,children:[{x:0,y:0,width:10,height:10},{x:2,y:2,width:10,height:10}]};
assert.equal(repair(layout,{edges:[]}),true);
const [a,b]=layout.children;assert.ok(a.x+a.width<=b.x+1e-8||b.x+b.width<=a.x+1e-8||a.y+a.height<=b.y+1e-8||b.y+b.height<=a.y+1e-8);

const {validateShapes}=require('./shapes.cjs');
const graph=new Map([['a',{shape:[2,3]}],['b',{shape:[3,4]}],['c',{shape:[2,4],shapeRule:{op:'MatMul',inputs:['a','b']}}]]);
const es=[{sources:['a'],targets:['c'],inputIndex:0},{sources:['b'],targets:['c'],inputIndex:1}];
validateShapes(graph,es);
assert.throws(()=>validateShapes(graph,[{...es[0],sources:['b']},es[1]]),/disagree/);
assert.throws(()=>validateShapes(graph,es.map(({inputIndex,...e})=>e)),/inputIndex/);
graph.get('c').shapeRule={op:'MatMul'};validateShapes(graph,es);

const values=new Map([['p',{ports:[{id:'q',direction:'output',valueShape:[2,3]},{id:'v',direction:'output',valueShape:[2,4]}]}],['z',{shape:[3,2],shapeRule:{op:'Transpose'}}]]);
const own=new Map([['q','p'],['v','p']]);
validateShapes(values,[{sources:['q'],targets:['z']}],own);
assert.throws(()=>validateShapes(values,[{sources:['v'],targets:['z']}],own),/Output shape mismatch/);
assert.throws(()=>validateShapes(values,[{sources:['p'],targets:['z']}],own),/Explicit output Value/);

const {validateRoutes,validateCanvas}=require('./quality.cjs');
assert.throws(()=>validateRoutes([{id:'bad',pts:[{x:0,y:0},{x:NaN,y:1}]}]),/Invalid route/);
validateCanvas('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect x="2" y="2" width="5" height="5"/></svg>',20,20);

const {verifyValues}=require('./onnx-values.cjs');
assert.equal(verifyValues(new Map([['a',{id:'a',shape:[2,3]}]]),{a:[2,3]}),1);
assert.throws(()=>verifyValues(new Map([['a',{id:'a',shape:[2,3]}]]),{a:[2,4]}),/ONNX shape mismatch/);

assert.throws(()=>verifyValues(new Map([['a',{id:'a',shape:[2]}],['b',{id:'b',shape:[2]}]]),{a:[2]}),/Missing ONNX Value ID/);

const {fitCanvas,sceneBounds}=require('./quality.cjs');
const fitted=fitCanvas('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 20 20"><rect x="18" y="2" width="5" height="5"/></svg>',20,20,[[18,2,23,7]]);
assert.match(fitted,/width="23"/);

const bounds=sceneBounds([{box:{xmin:0,ymin:0,xmax:20,ymax:20}}],[{id:'e',pts:[{x:0,y:0},{x:10,y:0}]}]);
assert.deepEqual(bounds[0],[-.5,-.5,20.5,20.5]);
assert.ok(bounds.some(b=>b[1]===-3.5));
assert.throws(()=>fitCanvas('',20,20),/Explicit unclipped/);

const {verifyTopology}=require('./onnx-topology.cjs');
const modelGraph={nodes:[{id:'sub',op:'Sub',domain:'',inputs:['q','k'],outputs:['z']}]};
const modelNodes=new Map([['q',{id:'q',shape:[2]}],['k',{id:'k',shape:[2]}],['sub',{id:'sub',operation:'Sub'}]]);
const modelEdges=[{sources:['q'],targets:['sub'],inputIndex:0},{sources:['k'],targets:['sub'],inputIndex:1}];
assert.equal(verifyTopology(modelNodes,modelEdges,modelGraph),1);
assert.throws(()=>verifyTopology(modelNodes,modelEdges.map(e=>({...e,inputIndex:1-e.inputIndex})),modelGraph),/identity mismatch/);
assert.throws(()=>verifyTopology(modelNodes,modelEdges.slice(1),modelGraph),/count mismatch/);

const transNodes=new Map([['q',{id:'q',shape:[2,2]}],['tr',{id:'tr',shape:[2,2],shapeRule:{op:'Transpose',perm:[1,0]}}]]);
const transEdges=[{sources:['q'],targets:['tr']}];
const transGraph={nodes:[{id:'tr',op:'Transpose',inputs:['q'],outputs:['z'],attributes:{perm:[1,0]}}]};
assert.equal(verifyTopology(transNodes,transEdges,transGraph),1);
assert.throws(()=>verifyTopology(transNodes,transEdges,{nodes:[{...transGraph.nodes[0],attributes:{perm:[0,1]}}]}),/attribute mismatch/);

const measureText=require('./geometry.cjs').measure;
for(const label of ['input','q','k','v','Transformer attention']){
 const b=measureText('<text x="0" y="0" font-family="sans-serif" font-size="12">'+label+'</text>');
 assert.ok(b.width>0&&b.height>0,label);
}

const {verifyModuleIR}=require('./module-ir.cjs');
const moduleNodes=new Map([['a',{id:'a',ports:[{id:'ao',direction:'output'}]}],['b',{id:'b',ports:[{id:'bi',direction:'input'}]}]]);
const moduleManifest=[{id:'a',inputs:[],outputs:['z']},{id:'b',inputs:['z'],outputs:[]}];
assert.equal(verifyModuleIR(moduleNodes,[{id:'ab',sources:['ao'],targets:['bi']}],moduleManifest),true);
assert.throws(()=>verifyModuleIR(moduleNodes,[],moduleManifest),/Missing module edge/);
