'use strict';
async function reroute(graph){
 const {routeEdges}=await import('@mr_mint/elkjs-libavoid');
 const routes=await routeEdges(graph,{routingType:'orthogonal'});
 function walk(n,ox=0,oy=0){
 const x=ox+(n.x||0),y=oy+(n.y||0);
 for(const e of n.edges||[]){
 const r=routes.get(e.id);if(!r)throw Error('Missing libavoid route '+e.id);
 const local=p=>({x:p.x-x,y:p.y-y});
 e.sections=[{id:e.id+'-route',startPoint:local(r.sourcePoint),endPoint:local(r.targetPoint),bendPoints:r.bendPoints.map(local)}];
 }
 for(const child of n.children||[])walk(child,x,y);
 }
 walk(graph);return graph;
}
module.exports={reroute};
