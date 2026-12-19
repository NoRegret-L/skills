'use strict';
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'diagram-regression-'));
try{
 for(const name of ['transformer','unet','fpn','resnet','multioutput']){
  const out=path.join(dir,name+'.svg');
  execFileSync(process.execPath,[path.join(__dirname,'compile.cjs'),path.join(__dirname,'../examples',name+'.json'),out],{stdio:'inherit'});
  assert.ok(fs.statSync(out).size>0);
 }
}finally{fs.rmSync(dir,{recursive:true,force:true});}
