'use strict';
const {Resvg}=require('@resvg/resvg-js');
function validateCanvas(svg,w,h){
 const b=new Resvg(svg).innerBBox();
 if(!b||![b.x,b.y,b.width,b.height].every(Number.isFinite))throw Error('Invalid rendered bounds');
 if(b.x<0||b.y<0||b.x+b.width>w||b.y+b.height>h)throw Error('Rendered content outside canvas');
}
function validateRoutes(routes){
 for(const r of routes){
 if(r.pts.length<2||r.pts.some(p=>!Number.isFinite(p.x)||!Number.isFinite(p.y)))throw Error('Invalid route '+r.id);
 }
}
module.exports={validateCanvas,validateRoutes};

function sceneBounds(boxes,routes){
 const bounds=[];
 for(const {box:b} of boxes)bounds.push([b.xmin-.5,b.ymin-.5,b.xmax+.5,b.ymax+.5]);
 for(const r of routes){
  for(const p of r.pts)bounds.push([p.x-.5,p.y-.5,p.x+.5,p.y+.5]);
  const z=r.pts.at(-1),a=[...r.pts].reverse().find(p=>p.x!==z.x||p.y!==z.y);
  if(!a)throw Error('Degenerate route '+r.id);
  const len=Math.hypot(z.x-a.x,z.y-a.y),ux=(z.x-a.x)/len,uy=(z.y-a.y)/len;
  for(const side of [-1,1]){
   const x=z.x-7*ux-side*3.5*uy,y=z.y-7*uy+side*3.5*ux;
   bounds.push([x,y,x,y]);
  }
 }
 return bounds;
}
function fitCanvas(svg,w,h,bounds){
 if(!Array.isArray(bounds))throw Error('Explicit unclipped scene bounds required');
 if(bounds.some(b=>b.length!==4||!b.every(Number.isFinite)||b[0]>b[2]||b[1]>b[3]))throw Error('Invalid scene bounds');
 const x=Math.floor(Math.min(0,...bounds.map(b=>b[0]))),y=Math.floor(Math.min(0,...bounds.map(b=>b[1])));
 const width=Math.ceil(Math.max(w,...bounds.map(b=>b[2])))-x,height=Math.ceil(Math.max(h,...bounds.map(b=>b[3])))-y;
 const fitted=svg.replace(/width="[^"]+" height="[^"]+" viewBox="[^"]+"/, 'width="'+width+'" height="'+height+'" viewBox="'+[x,y,width,height].join(' ')+'"');
 validateCanvas(fitted,width,height);
 return fitted;
}
module.exports.fitCanvas=fitCanvas;
module.exports.sceneBounds=sceneBounds;
