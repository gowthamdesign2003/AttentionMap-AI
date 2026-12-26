// Record a private two-tab Electron browser. Never capture the user's desktop.
const {app,BrowserWindow,webContents,clipboard,session}=require("electron");
const fs=require("node:fs"),path=require("node:path");
const dir=path.resolve("work/intro");
app.setPath('userData',path.join(dir,'profile'));
app.commandLine.appendSwitch("force-device-scale-factor","1");
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
app.whenReady().then(async()=>{
 session.defaultSession.setPermissionRequestHandler((_w,_p,done)=>done(false));
 app.on('web-contents-created',(_,wc)=>wc.setWindowOpenHandler(()=>({action:'deny'})));
 const win=new BrowserWindow({width:1920,height:1080,frame:false,show:false,
  enableLargerThanScreen:true,webPreferences:{sandbox:true,webviewTag:true,backgroundThrottling:false,offscreen:true}});
 const shell=win.webContents, run=s=>shell.executeJavaScript(s,true);
 await win.loadFile(path.resolve("tabs.html"));
 for(let i=0;i<75 && !(await run("ready.size===2"));i++)await wait(1000);
 const [site,studio]=(await run('views.map(v=>v.getWebContentsId())')).map(id=>webContents.fromId(id));
 if(site.getURL()!=='https://ioes.in/' || studio.getURL()!=='https://attentionmap-ai.netlify.app/')throw Error('Unexpected destination');
 const page=s=>site.executeJavaScript(s), analyze=s=>studio.executeJavaScript(s,true);
 await page("scrollTo(0,0);document.fonts.ready.then(()=>true)");
 await wait(1700);
 console.log(await page('[innerWidth,innerHeight,document.title,document.body.scrollHeight]'));
 const snap=async name=>{
   const shot=await shell.capturePage();
   fs.writeFileSync(path.join(dir,name+'.jpg'),shot.toJPEG(96));
 };
 await snap('proof');
 console.log(await run('[innerWidth,innerHeight,bar.value]'));
 if(process.argv.includes('--preview'))return;
 const positions=[];
 let x=1520,y=540;
 async function segment(count,tx=x,ty=y,scroll=false){
   const x0=x,y0=y;
   for(let n=1;n<=count;n++){
     const f=(1-Math.cos(Math.PI*n/count))/2;
     x=x0+(tx-x0)*f;y=y0+(ty-y0)*f;
     if(scroll)await page('new Promise(done=>{window.scrollTo({top:'+Math.round(f*1370)+',behavior:"instant"});requestAnimationFrame(()=>requestAnimationFrame(()=>done(scrollY)))})');
     await snap(positions.length);
     positions.push([x,y]);
   }
 }
 await segment(90,990,220,true);
 await segment(13,777,34);
 await run('bar.focus();bar.select();document.execCommand("copy")');
 await wait(150);

 await wait(150);
 if(clipboard.readText()!==site.getURL())throw Error('URL copy failed');
 await segment(16);
 await segment(12,219,34);
 await run('tabs[1].click()');
 await wait(450);
 const point=sel=>analyze('(()=>{let r=('+sel+').getBoundingClientRect();return [r.x+r.width*.42,r.y+r.height*.5+68]})()');
 const field='document.querySelector("input[type=url],input[aria-label]")';
 const button='Array.from(document.querySelectorAll("button")).find(b=>b.innerText.trim()==="Analyze Website")';
 await segment(21,...await point(field));
 await run('views[1].focus()');
 await analyze(field+'.focus()');
 if(clipboard.readText()!==site.getURL())throw Error('Clipboard changed');
 studio.paste();
 await wait(400);
 if(await analyze(field+'.value')!==site.getURL())throw Error('Paste failed');
 await segment(18);
 await segment(21,...await point(button));
 await segment(10);
 await analyze(button+'.click()');
 await wait(600);
 await segment(15);
 console.log('Submitted',positions.length,await analyze('document.body.innerText.slice(0,100)'));
 fs.writeFileSync(path.join(dir,'cursor.json'),JSON.stringify(positions));
}).then(()=>app.quit()).catch(err=>{console.error(err.message);app.exit(1)});
