'use strict';
const cola=require('webcola');
function repair(layout,ir){
 // Preserve routed graphs; never move nodes with live routes.
 function routed(n){return !!(n.edges?.length||n.ports?.length||n.children?.some(routed));}
 if(routed(layout))return false;
 let changed=false;
 function visit(n){
  const ns=n.children||[];
  ns.forEach(visit);
  if(!ns.length)return;
  const overlap=ns.some((a,i)=>ns.slice(i+1).some(b=>a.x<b.x+b.width&&b.x<a.x+a.width&&a.y<b.y+b.height&&b.y<a.y+a.height));
  if(overlap){
   const rs=ns.map(a=>new cola.Rectangle(a.x,a.x+a.width,a.y,a.y+a.height));
   cola.removeOverlaps(rs);
   ns.forEach((a,i)=>{a.x=rs[i].x;a.y=rs[i].y;});
   changed=true;
  }
  const padding=n.layoutOptions?.['elk.padding']||'';
  const side=k=>Number(padding.match(new RegExp(k+'=([0-9.]+)'))?.[1]||0);
  const dx=Math.max(0,side('left')-Math.min(...ns.map(a=>a.x)));
  const dy=Math.max(0,side('top')-Math.min(...ns.map(a=>a.y)));
  if(dx||dy){changed=true;ns.forEach(a=>{a.x+=dx;a.y+=dy;});}
  const width=Math.max(n.width,...ns.map(a=>a.x+a.width+side('right')));
  const height=Math.max(n.height,...ns.map(a=>a.y+a.height+side('bottom')));
  if(width!==n.width||height!==n.height)changed=true;
  n.width=width;n.height=height;
 }
 visit(layout);return changed;
}
module.exports={repair};
