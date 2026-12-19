const {test,expect}=require('@playwright/test');
const fs=require('node:fs'),path=require('node:path');
for(const name of ['transformer','unet','fpn','resnet','multioutput']){
 test(name,async({page})=>{
  await page.setContent(fs.readFileSync(path.resolve('visual-results',name+'.svg'),'utf8'));
  await page.evaluate(()=>document.fonts.ready);
  await expect(page.locator('svg').first()).toHaveScreenshot(name+'.png',{maxDiffPixels:0,threshold:0});
 });
}
