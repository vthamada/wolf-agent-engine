'use strict';
// O canal privado aceita somente abertura e um roteiro. Não exporta estado do navegador.
const {chromium}=require('./package');
const input=require('node:readline').createInterface({input:process.stdin,terminal:false});
const tell=state=>process.stdout.write(state+'\n');
let browser;
async function run(){
 const commands=input[Symbol.asyncIterator]();
 const cfg=JSON.parse((await commands.next()).value);
 const origin=new URL(cfg.url).origin;
 browser=await chromium.launch({executablePath:cfg.exe,headless:false,chromiumSandbox:true,
   proxy:{server:cfg.proxy},args:cfg.flags,timeout:20000,ignoreDefaultArgs:['--disable-popup-blocking']});
 const context=await browser.newContext({acceptDownloads:false,serviceWorkers:'block',permissions:[]});
 const page=await context.newPage();
 let plan=false,allowed='',error='bloqueado',used=false;
 function stop(reason){
   if(!used){used=true;tell(reason)}
   void browser.close().catch(()=>{});
 }
 context.on('page',other=>{if(other!==page)stop('bloqueado')});
 page.on('dialog',dialog=>dialog.dismiss().catch(()=>{}));
 page.on('download',()=>stop('bloqueado'));
 await context.routeWebSocket('**/*',ws=>ws.close());
 await context.route('**/*',async route=>{
   const req=route.request();
   try{
     const url=new URL(req.url());
     if(url.origin!==origin||url.username||url.password)return await route.abort();
     if(!plan)return await route.continue();
     if(!allowed||url.href!==allowed||req.method()!=='GET'||!req.isNavigationRequest()
         ||req.frame()!==page.mainFrame())return await route.abort();
     allowed='';
     const response=await route.fetch({maxRedirects:0,maxRetries:0,timeout:7000});
     const status=response.status(),headers=response.headers();
     if(status!==200||!/^text\/html(?:;|$)/i.test(headers['content-type']||'')||headers['content-disposition']){
       error=status===429?'limite':([401,403].includes(status)||status>=300&&status<400?'login':'bloqueado');
       return await route.abort();
     }
     const body=await response.body();
     if(body.length>2097152)return await route.abort();
     await route.fulfill({status:200,body,headers:{'content-type':headers['content-type'],
       'cache-control':'no-store','content-security-policy':"default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; sandbox"}});
   }catch{await route.abort().catch(()=>{})}
 });
 const initial=await page.goto(cfg.url,{waitUntil:'domcontentloaded',timeout:20000});
 if(!initial||initial.status()>=400||new URL(page.url()).origin!==origin)return stop('bloqueado');
 tell('manual');
 const d=JSON.parse((await commands.next()).value);
 plan=true;
 const login=async()=>new URL(page.url()).origin!==origin||
    /\/(login|signin|sign-in|entrar|auth)([/?#]|$)/i.test(new URL(page.url()).pathname)||
    await page.locator('input[type=password],input[autocomplete=one-time-code]').count()>0;
 for(const path of d.caminhos){
   if(await login())return stop('login');
   const dest=origin+path;
   const link=page.getByRole('link').and(page.locator('a[href="'+path+'"],a[href="'+dest+'"]'));
   try{
     await link.waitFor({state:'visible',timeout:2400});
     if(await link.count()!==1||await link.getAttribute('download',{timeout:1200})!==null||
        ![path,dest].includes(await link.getAttribute('href',{timeout:1200}))||await login())return stop('alvo');
   }catch{return stop('alvo')}
   allowed=dest;
   try{
     const r=await page.goto(dest,{waitUntil:'domcontentloaded',timeout:9500});
     if(!r||r.status()!==200||allowed||page.url()!==dest)return stop(error);
   }catch{return stop(error)}
   if(await login())return stop('login');
   tell('passo');
 }
 const title=page.getByRole('heading',{name:d.titulo,exact:true});
 stop(await title.count()===1&&await title.isVisible()?'encontrado':'ausente');
}
run().catch(()=>{tell('bloqueado')}).finally(async()=>{
 if(browser)await browser.close().catch(()=>{});
 process.exit(0);
});
