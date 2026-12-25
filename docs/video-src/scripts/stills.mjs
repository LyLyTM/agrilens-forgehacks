import {bundle} from '@remotion/bundler';
import {selectComposition, renderStill, openBrowser} from '@remotion/renderer';
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
const root=path.join(os.homedir(),'workspace/video-demo-v2');
const timings=JSON.parse(fs.readFileSync(path.join(root,'src/timings.json'),'utf8'));
const chrome=path.join(os.homedir(),'.cache/ms-playwright/chromium_headless_shell-1259/chrome-headless-shell-linux64/chrome-headless-shell');
fs.mkdirSync(path.join(root,'stills'),{recursive:true});
const serveUrl=await bundle({entryPoint:path.join(root,'src/index.ts'),publicDir:path.join(root,'public')});
const browser=await openBrowser('chrome',{browserExecutable:chrome,chromiumOptions:{disableWebSecurity:true}});
for(const proj of Object.keys(timings)){
 for(const lang of ['en','vi']){
  const comp=await selectComposition({serveUrl,id:`${proj}-${lang}`,inputProps:{project:proj,lang},browserExecutable:chrome,puppeteerInstance:browser});
  let from=0;
  for(let i=0;i<timings[proj].length;i++){
    const dur=timings[proj][i]; const frame=Math.round((from+Math.min(dur-1.2,3.2))*24);
    const out=path.join(root,'stills',`${proj}-${lang}-${String(i).padStart(2,'0')}.png`);
    if(!fs.existsSync(out)) await renderStill({composition:comp,serveUrl,output:out,frame,inputProps:{project:proj,lang},browserExecutable:chrome,puppeteerInstance:browser,imageFormat:'png'});
    console.log(out,frame); from+=dur;
  }
 }
}
await browser.close({silent:true});
