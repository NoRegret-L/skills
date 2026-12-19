'use strict';
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
(async()=>{
 const dir=path.resolve(process.argv[2]||'visual-results');fs.mkdirSync(dir,{recursive:true});
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage();
  for(const name of ['transformer','unet','fpn','resnet','multioutput']){
   const out=path.join(dir,name+'.svg');
   execFileSync(process.execPath,[path.join(__dirname,'compile.cjs'),path.join(__dirname,'../examples',name+'.json'),out],{stdio:'inherit'});
   await page.setContent(fs.readFileSync(out,'utf8'));
   await page.evaluate(()=>document.fonts.ready);
   const svg=page.locator('svg').first();
   const bounds=await svg.evaluate(el=>{const b=el.getBBox(),v=el.viewBox.baseVal;return {x:b.x,y:b.y,w:b.width,h:b.height,vx:v.x,vy:v.y,vw:v.width,vh:v.height};});
   assert.ok(bounds.w>0&&bounds.h>0,name);
   assert.ok(bounds.x>=bounds.vx&&bounds.y>=bounds.vy&&bounds.x+bounds.w<=bounds.vx+bounds.vw&&bounds.y+bounds.h<=bounds.vy+bounds.vh,name+' browser bounds');
   await svg.screenshot({path:path.join(dir,name+'.png'),animations:'disabled'});
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
