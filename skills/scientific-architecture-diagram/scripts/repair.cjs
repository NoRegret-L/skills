'use strict';
const cola=require('webcola');
// Only flat edgeless panels: moving routed or nested nodes would invalidate ports/routes.
function repair(layout,ir){
 const ns=layout.children||[];
 const overlap=ns.some((a,i)=>ns.slice(i+1).some(b=>a.x<b.x+b.width&&b.x<a.x+a.width&&a.y<b.y+b.height&&b.y<a.y+a.height));
 if(!overlap)return false;
 if(ir.edges.length||ns.some(n=>n.children?.length||n.ports?.length||n.edges?.length))return false;
 const rects=ns.map(n=>new cola.Rectangle(n.x,n.x+n.width,n.y,n.y+n.height));
 cola.removeOverlaps(rects);
 for(let i=0;i<ns.length;i++){ns[i].x=rects[i].x;ns[i].y=rects[i].y;}
 const minX=Math.min(0,...ns.map(n=>n.x)),minY=Math.min(0,...ns.map(n=>n.y));
 for(const n of ns){n.x-=minX;n.y-=minY;}
 layout.width=Math.max(layout.width,...ns.map(n=>n.x+n.width));layout.height=Math.max(layout.height,...ns.map(n=>n.y+n.height));return true;
}
module.exports={repair};
