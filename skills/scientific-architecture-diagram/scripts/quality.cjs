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
