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

function fitCanvas(svg,w,h){
 const b=new Resvg(svg).innerBBox();
 if(!b||![b.x,b.y,b.width,b.height].every(Number.isFinite))throw Error('Invalid rendered bounds');
 const x=Math.floor(Math.min(0,b.x)),y=Math.floor(Math.min(0,b.y));
 const width=Math.ceil(Math.max(w,b.x+b.width))-x,height=Math.ceil(Math.max(h,b.y+b.height))-y;
 const fitted=svg.replace(/width="[^"]+" height="[^"]+" viewBox="[^"]+"/, 'width="'+width+'" height="'+height+'" viewBox="'+[x,y,width,height].join(' ')+'"');
 validateCanvas(fitted,width,height);
 return fitted;
}
module.exports.fitCanvas=fitCanvas;
