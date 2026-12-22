const {spawn}=require('node:child_process'),fs=require('fs'),path=require('path');
const [exe,profile,out]=process.argv.slice(2);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const chrome=spawn(exe,['--headless=new','--user-data-dir='+profile,'--disable-extensions','--disable-background-networking','--disable-sync','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1','about:blank'],{windowsHide:true,stdio:'ignore'});
let ws,n=0,err=[],jobs=new Map();
process.exitCode=1; // Uma desconexão com verificações pendentes deve reprovar o ensaio.
const send=(method,params={})=>new Promise((resolve,reject)=>{let id=++n;jobs.set(id,resolve);ws.send(JSON.stringify({id,method,params}))});
async function js(expression){
 const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
 if(r.exceptionDetails)throw Error('UI JS failed '+r.exceptionDetails.text);return r.result.value;
}
async function wait(expr){for(let i=0;i<200;i++){if(await js(expr))return;await sleep(120)}throw Error('Timeout '+expr)}
async function check(label,expr){if(!await js(expr)){console.log('FALHA',label);throw Error(label)}console.log('OK',label)}
async function click(key){
 const selector='[data-act="'+key+'"]';
 await wait('!busy&&!!document.querySelector('+JSON.stringify(selector)+')');
 await js('document.querySelector('+JSON.stringify(selector)+').click()');
 await wait('!document.body.classList.contains("busy")');
}
async function size(w,h){await send('Emulation.setDeviceMetricsOverride',{width:w,height:h,deviceScaleFactor:1,mobile:false});await sleep(300)}
async function accessibility(){
 const key=async(key,code,num,modifiers=0)=>{
  for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key,code,windowsVirtualKeyCode:num,modifiers,...(key==='Enter'&&type==='keyDown'?{text:'\r'}:{})});
  await sleep(50);
 };
 const contrast=()=> {
  const style=getComputedStyle(document.documentElement);
  const lum=hex=>{
   const v=hex.length===4?hex.slice(1).split('').map(c=>c+c):hex.slice(1).match(/../g);
   return v.map(c=>Number.parseInt(c,16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4)
    .reduce((s,c,i)=>s+c*[.2126,.7152,.0722][i],0);
  };
  const value=n=>lum(n==='white'?'#ffffff':style.getPropertyValue('--'+n).trim());
  return [['ink','bg'],['body','side'],['faint','soft'],['muted','hover'],['accent','warm'],
          ['green','success'],['teal','tealbg'],['violet','violetbg'],['white','button']].every(([a,b])=>{
   const x=value(a),y=value(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)>=4.5;
  });
 };
 for(const w of [320,390]){
  await size(w,844);
  await check('contraste '+w,'('+contrast.toString()+')()');
  await js("document.querySelector('.bread [data-act=sidebar]').focus()");
  await key('Enter','Enter',13);
  await check('teclado menu '+w,"$('side').contains(document.activeElement)");
  await check('estado menu '+w,"$('head').querySelector('[data-act=sidebar]').getAttribute('aria-expanded')==='true'&&!!$('side').querySelector('[aria-current=page]')");
  await key('Escape','Escape',27);
  await check('foco menu '+w,"document.activeElement.dataset.act==='sidebar'&&getComputedStyle(document.activeElement).outlineStyle!=='none'");
  await key('k','KeyK',75,2);await wait("!!$('query')&&document.activeElement===$('query')");
  if(w===320){
   await js(`(async()=>{
    const original=window.fetch;
    window.fetch=async()=>{throw TypeError('offline')};
    try{await post({acao:'presenca'})}catch{}finally{window.fetch=original}
    $('reconectar').focus();
   })()`);
   await check('aviso acessivel no dialogo',"$('modal').contains($('conexao'))&&document.activeElement.id==='reconectar'");
   await key('Enter','Enter',13);
   await wait("$('conexao').hidden");
   await check('reconexao com teclado',"$('feedback').textContent.includes('Nenhuma ação foi reenviada')&&document.activeElement.dataset.act==='close'");
  }
  await key('Escape','Escape',27);await wait("!$('modal').open");
  await js("document.querySelector('[data-act=theme]').focus()");
  await key('Enter','Enter',13);
  await check('tema e foco '+w,"document.activeElement.dataset.act==='theme'&&document.documentElement.classList.contains('dark')==="+(w===320));
 }
 await size(1440,900);
}
async function capture(name){
 if(await js('innerWidth===390')){
  await size(320,844);
  await check('layout 320 '+name,"document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('.scroll,.hero,.bottom,dialog[open]')].every(el=>el.scrollWidth<=el.clientWidth+1)");
  await size(390,844);
 }
 await js("Promise.all(Array.from(document.images,img=>img.decode())).then(()=>true)");
 if(name==='estudio'||name==='noturno'){
  await check('marca '+name, "document.querySelector('.brand img').naturalWidth===4367&&document.querySelector('.avatar.wolf img').naturalWidth===1000&&[...document.images].every(i=>getComputedStyle(i).filter==='"+(name==='noturno'?'invert(1)':'none')+"')");
 }
 await check('layout '+name, "document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('.scroll,.hero,.bottom,dialog[open]')].every(el=>el.scrollWidth<=el.clientWidth+1)");
 let r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(r.data,'base64'))}
async function conversation(demo){
 const type=async text=>js("document.getElementById('draft').value="+JSON.stringify(text)+";document.getElementById('draft').dispatchEvent(new Event('input'))");
 const byIndex=async (prefix,i=0)=>click(await js("document.querySelectorAll('[data-act^="+prefix+"]')["+i+"].dataset.act"));
 await click('go:talk');
 if(demo){
  await capture('iniciar-conversas');
  await click('sample');await click('createSample');
  await check('exemplo sem turno',"studioGroups.catalog().agentes.every(a=>!a.gasto)&&!document.querySelector('.exchange')");
 }
 await wait("!!$('draft')");
 await check('canal de equipe',"!!document.querySelector('.channelTitle .teamIcon')");
 await type('@Fora verificar integridade');await check('mencao desconhecida', "$('sendTalk').disabled");
 await type('comando desconhecido');await check('sem envio livre', "$('sendTalk').disabled");
 await type('@Iris comparar valores');await click('sendTalk');
 await check('sem substituicao', "!document.querySelector('.exchange')&&$('estimate').textContent.includes('ler')");
 await type('');await click('task:integridade');await click('sendTalk');
 await check('coordenador selecionou Atlas',"document.querySelector('.routed').textContent.includes('Atlas')&&document.querySelector('.answer p').textContent.includes('r00005')");
 await byIndex('delegate');await click('task:variacao');await click('mention');await type('@I');
 await check('filtrar mencao',"$('mentionList').children.length===1&&$('mentionList').textContent.includes('Iris')");
 await capture('mencao');
 await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',windowsVirtualKeyCode:13});
 await wait("$('replyTo').textContent.includes('Iris')");
 await check('mencao preserva pedido', "$('draft').value==='Comparar valores'&&!$('sendTalk').disabled");
 await click('sendTalk');
 await check('delegacao para Iris',"document.querySelectorAll('.exchange').length===2&&document.querySelectorAll('.answer p')[1].textContent.includes('pedido respondido')");
 await capture('conversa-grupo');
 await send('Page.reload');await sleep(700);await wait("!!$('draft')");
 await check('retomada sem novo turno',"document.querySelectorAll('.exchange').length===2&&studioGroups.catalog().agentes[0].gasto==="+(demo?1:2));
 await byIndex('delegate',1);await type('@Atlas analisar lote');await click('sendTalk');
 await check('ciclo recusado',"$('estimate').textContent.includes('cadeia')&&document.querySelectorAll('.exchange').length===2");
 await type('Analisar lote');await click('sendTalk');
 await check('delegacao automatica Orion',"document.querySelectorAll('.exchange').length===3&&document.querySelectorAll('.routed')[1].textContent.includes('Orion')");
 await click('theme');await capture('coordenador');await click('theme');
 await size(390,844);await capture('conversa-compacta');
 await check('ultimo recibo visivel', "$('messages').scrollHeight-$('messages').scrollTop-$('messages').clientHeight<4");
 await click('channelList');
 await js("document.querySelector('dialog [data-act^=direct]').click()");await wait("!busy&&!!$('draft')");
 await check('canal individual isolado',"!document.querySelector('.exchange')&&document.querySelector('.channelTitle h1').textContent==='Atlas'");
 await click('task:analisar');await click('sendTalk');
 await check('recibo individual',"document.querySelectorAll('.exchange').length===1&&!document.querySelector('.delegate')");
 await size(1440,900);await capture('conversa-direta');
 await byIndex('room');await check('debito conjunto',"studioGroups.catalog().agentes.map(a=>a.gasto).join(',')==='"+(demo?'2,1,1':'3,2,2')+"'&&document.querySelectorAll('.exchange').length===3");
}
async function mixedConversation(){
 const type=async text=>js("$('freeDraft').value="+JSON.stringify(text)+";$('freeDraft').dispatchEvent(new Event('input'))");
 await click('go:talk');await capture('inicio-misto');
 await click('mixedSample');await click('createMixed');await wait("!!$('draft')");
 await check('grupo novo sem debito',"!studioGroups.catalog().uso.tentativas&&studioGroups.catalog().agentes.length===3");
 await click('liveSetup');await click('liveCheck');await wait("!!$('liveConsent')");
 await check('modelos separados',"[...document.querySelectorAll('.liveProfile select')].map(e=>e.value).join(',')==='sonnet,modelo-a,gemini-4-hydrogen-low'");
 await check('limite por envio', "$('liveTurns').value==='3'");
 await capture('assinaturas');
 await js("$('liveConsent').click()");await click('liveApply');await wait("!!$('freeDraft')");
 await check('antigravity na lista inicial',"[...$('who').options].some(o=>o.textContent.includes('Nina'))");
 await type('@Nina Uma loja tinha 12 livros, recebeu 7 e vendeu 3. Qual é o saldo final?');
 await check('mencao do antigravity habilitada', "!$('freeSend').disabled");
 await click('liveSend');await wait("!busy");
 await check('entregas autonomas', "[...document.querySelectorAll('.liveText .author h3')].map(e=>e.textContent).join(',')==='Nina,Lia,Caio'");
 await check('recebimento sem medicao preservado', "$('messages').textContent.includes('Tokens não informados')&&studioGroups.catalog().uso.sem_medicao===1");
 await check('controle das assinaturas', "Object.keys(studioGroups.catalog().uso.provedores).length===3");
 await capture('conselho');await click('theme');await size(390,844);
 await capture('conselho-compacto');await click('liveSetup');await capture('assinaturas-compacto');await click('close');
 await size(1440,900);await click('theme');await click('go:cost');
 await check('consumo por provedor sem zero inventado', "document.querySelector('.card').textContent.includes('Antigravity')&&document.querySelector('.card').textContent.includes('—')");
 await js("document.querySelector('.card').scrollIntoView({block:'end'})");
 await capture('custos-mistos');
 await click('go:talk');await wait("!busy&&!!$('draft')");
 await js("[...document.querySelectorAll('[data-act^=direct]')].find(b=>b.innerText.includes('Nina')).click()");
 await wait("!busy&&!!$('draft')&&document.querySelector('.channelTitle h1').textContent==='Nina'");
 await click('liveSetup');await click('liveCheck');await wait("!!$('liveConsent')");
 await js("$('liveConsent').click()");await click('liveApply');await wait("!!$('freeDraft')");
 await type('Teste direto');await click('liveSend');await wait("!busy");
 await check('conversa direta Antigravity', "$('messages').textContent.includes('Conversa individual confirmada')&&document.querySelectorAll('.liveText .answer').length===1");
 await capture('nina-direto');
 await js("document.querySelector('[data-act^=room]').click()");
 await wait("!busy&&!!$('draft')&&document.querySelector('.channelTitle h1').textContent==='Conselho'");
 await click('liveSetup');await click('liveCheck');await wait("!!$('liveParallel')");
 await check('sequencial por padrao',"!$('liveParallel').checked");
 await js("$('liveParallel').click();$('liveLead').selectedIndex=3;$('liveLead').dispatchEvent(new Event('change'));$('liveConsent').click()");
 await click('liveApply');
 await check('teto incompleto bloqueado',"!!$('feedback').textContent&&!liveChat.active()");
 await js("$('liveSuggest').click()");
 await check('tetos acumulados e novo consentimento',"!$('liveConsent').checked&&$('liveTurns').value==='6'&&$('liveCap').value==='10'&&[...document.querySelectorAll('.liveProfile input')].map(e=>e.value).join(',')==='3,3,5'");
 await check('preparacao opcional', "!$('liveAsync').checked");
 await capture('coordenacao-limites');
 await size(390,844);await capture('coordenacao-limites-compacto');await size(1440,900);
 await js("$('liveConsent').click()");await click('liveApply');await wait("!!$('freeDraft')");
 await check('coordenadora selecionada', "$('who').selectedOptions[0].textContent.includes('Nina')");
 await type('Calcule 12 + 7 − 3 livros. Na revisão, solicite o ajuste de dois livros devolvidos.');
 await click('liveSend');await wait("!busy");
 await check('etapas da equipe',"[...document.querySelectorAll('.liveStage')].map(el=>el.dataset.stage).join(',')==='plano,parecer,parecer,revisao,correcao,final'");
 await check('parciais e final com recibo',"Array.from(document.querySelectorAll('.liveStage'),e=>e.parentNode.nextElementSibling.textContent.split(' · ')[0]).join(',')===Array(5).fill('Entrega parcial confirmada').concat('Resposta final confirmada').join(',')");
 await check('autores da rodada',"[...document.querySelectorAll('#messages .liveText:last-child h3')].map(el=>el.textContent).join(',')==='Nina,Lia,Caio,Nina,Lia,Nina'");
 await check('consolidacao e recibos', "$('messages').textContent.includes('restam 14 livros')&&studioGroups.catalog().uso.tentativas===10&&!studioGroups.catalog().uso.pendente");
 await check('sem nova rodada', "$('freeSend').disabled");
 await capture('coordenacao-final');await js("document.querySelector('#messages .liveText:last-child').scrollIntoView()");await capture('coordenacao-plano');
 await size(390,844);await js("$('messages').scrollTop=$('messages').scrollHeight");await capture('coordenacao-compacta');
 await size(1440,900);await click('liveSetup');
 await js("$('liveConsent').click();$('liveAsync').click()");
 await check('preparacao exige novo consentimento',"!$('liveConsent').checked");
 await js("$('liveSuggest').click()");
 await check('preparacao contabilizada', "$('liveTurns').value==='7'&&$('liveCap').value==='17'");
 await js("$('liveConsent').click()");await click('liveApply');
 await type('Pausar na revisão do saldo de livros.');await click('liveSend');await wait("!busy");
 await check('pausa depois da revisao',"studioGroups.catalog().uso.tentativas===15&&!studioGroups.catalog().uso.pendente");
 await click('liveOff');await click('liveClose');await wait("!busy&&!!$('draft')");
 await click('liveHistory');await wait("!!$('liveHistoryList')");
 await check('historico local sem assinatura ativa',"!liveChat.active()&&document.querySelectorAll('.liveRecord').length===3&&!!document.querySelector('.liveRecord[data-state=pausada]')&&studioGroups.catalog().uso.tentativas===15");
 await js("document.querySelector('.liveRecord[data-state=pausada] .liveEvents').open=true");
 await check('eventos sem conteudo privado',"(()=>{let e=document.querySelector('.liveRecord[data-state=pausada] .liveEvents');return e.querySelectorAll('li').length===5&&e.textContent.includes('Preparação da revisão')&&!/Nina|Caio|Lia|livros|Pausar|undefined|Resposta final confirmada/.test(e.textContent)&&Array.from(e.querySelectorAll('b')).every(b=>/Recibo local [0-9]+$/.test(b.textContent))})()");
 await capture('historico-local');await size(390,844);await capture('historico-compacto');await size(1440,900);
 await click(await js("document.querySelector('[data-act^=\"liveResume:\"]').dataset.act"));
 await click('liveContinue');await check('retomada exige consentimento',"!!$('feedback').textContent&&studioGroups.catalog().uso.tentativas===15");
 await capture('retomar-tarefa');await js("$('liveResumeConsent').click()");await click('liveContinue');await wait("!busy&&!!$('liveHistoryList')");
 await check('somente correcao e consolidacao',"studioGroups.catalog().uso.tentativas===17&&document.querySelectorAll('.liveRecord[data-state=concluida]').length===3&&document.querySelector('.liveRecord').querySelectorAll('.answer').length===7");
 await capture('historico-concluido');
 await click('liveErase');await click('liveEraseConfirm');await wait("!busy&&!!$('liveHistoryList')");
 await check('apagar preserva debitos',"!document.querySelector('.liveRecord')&&studioGroups.catalog().uso.tentativas===17");
 await click('close');await js("[...document.querySelectorAll('[data-act^=direct]')].find(b=>b.innerText.includes('Nina')).click()");
 await wait("!busy&&!!$('draft')&&document.querySelector('.channelTitle h1').textContent==='Nina'");
 await click('liveHistory');await check('outro canal preservado', "$('liveHistoryList').textContent.includes('Conversa individual confirmada')");
}
async function freeConversation(){
 const type=async text=>js("$('freeDraft').value="+JSON.stringify(text)+";$('freeDraft').dispatchEvent(new Event('input'))");
 const authorize=async()=>{
  await click('liveSetup');await click('liveCheck');
  await wait("!!$('liveConsent')");
  await click('liveApply');await check('exige consentimento', "!!$('feedback').textContent&&!liveChat.active()");
  await js("$('liveConsent').click()");
 };
 await click('go:talk');await capture('inicio-livre');
 await click('liveSample');await click('createLive');await wait("!!$('draft')");
 await check('assinatura inativa no cadastro',"!liveChat.active()&&!studioGroups.catalog().uso.tentativas");
 await authorize();
 await js("document.querySelectorAll('.liveProfile select')[1].value='modelo-b'");
 await capture('configurar-assinatura');
 await click('liveApply');await wait("!!$('freeDraft')");
 await type('@Fora exemplo');await check('destinatario recusado', "$('freeSend').disabled");
 await type('@Lia Quanto é 7 + 9?');await click('liveSend');await wait("!busy");
 await check('dois modelos e delegacao', "document.querySelectorAll('.liveText .answer').length===2&&$('messages').textContent.includes('modelo-b')");
 await check('saldo real separado', "studioGroups.catalog().uso.tentativas===2&&studioGroups.catalog().agentes.every(a=>!a.gasto)");
 await capture('conversa-livre');
 await type('Novo pedido');await check('limite real bloqueia', "$('freeSend').disabled");
 await size(390,844);await capture('livre-compacta');await click('liveSetup');await capture('limites-compacto');
 await click('close');await click('liveOff');await click('liveClose');
 await wait("!busy&&!!$('draft')");await check('sair volta a simulacao',"!$('messages').textContent.includes('Quanto')");
 await size(1440,900);await js("document.querySelector('[data-act^=direct]').click()");await wait("!busy&&!!$('draft')");
 await authorize();await click('liveApply');await wait("!!$('freeDraft')");
 await type('Teste individual <img src=x>');await click('liveSend');await wait("!busy");
 await check('texto seguro e canal direto', "!$('messages').querySelector('.question img')&&$('messages').textContent.includes('Canal individual')");
 await click('liveSetup');await js("$('liveCap').value='4';document.querySelector('.liveProfile input').value='4';$('liveConsent').click()");
 await click('liveApply');await type('Teste de parada');await click('liveSend');
 await wait("!$('freeStop').hidden&&$('liveStatus').textContent.includes('Turno')");
 await js("$('freeStop').click()");await wait("!busy&&!!$('freeDraft')");
 await check('interrupcao preserva resposta anterior', "$('messages').textContent.includes('Canal individual')&&$('freeSend').disabled");
 await check('interrupcao deixou pendencia',"!!studioGroups.catalog().uso.pendente");
 await click('go:cost');await click('liveReview');await click('liveResolve');
 await check('concilia sem reembolsar', "!studioGroups.catalog().uso.pendente&&studioGroups.catalog().uso.tentativas===4&&studioGroups.catalog().uso.sem_medicao===1");
}
async function evolution(){
 const ready=()=>wait("!!$('labBody')&&!$('labBody').hasAttribute('aria-busy')&&!!$('labBody').children.length");
 const act=async key=>{await click('lab:'+key);await ready()};
 const has=async (label,text)=>check(label,"$('labBody').textContent.includes("+JSON.stringify(text)+")");
 await click('go:evolution');await ready();await has('inicia desativada','0 · Desativada');
 await js("document.querySelectorAll('.labGrid select').forEach(e=>e.value='3')");
 await act('configurar');await act('aprender');await act('avaliar');
 await has('amostra independente','10/10');await capture('evolution');
 await act('aprovar');await has('versao ativa','10 unidades ou mais');
 await act('tab-estoque');await has('limiar aplicado','limite de 10 unidades');
 await act('sim-0');await check('feedback registrado',"document.querySelector('.labMetrics div:last-child strong').textContent==='1'");
 await act('autorizar-0');await act('revogar-0');await act('autorizar-0');await act('aplicar-0');
 await has('ajuste em copia','Simulação confirmada · saldo 20');
 await js("$('labLoja').value='beta';$('labLoja').dispatchEvent(new Event('change'))");await ready();
 await has('politica independente','limite de 5 unidades');
 await check('isolamento de recibos',"!$('labBody').textContent.includes('Simulação confirmada')");
 await act('tab-evolution');await act('regressao');await has('reversao automatica','18 unidades ou mais');
 await act('esquecer');await act('esquecimento');await check('descarta correcoes',"!$('labBody').textContent.includes('Correções válidas até')");
 await act('tab-mcp');await has('negacao inicial','Sem permissão');
 await js("$('labPolicy').value='aprovacao'");await act('politica');await act('autorizar');
 await act('executar');await has('limite HTTP','429');await sleep(3600);await act('atualizar');await act('executar');
 await has('itens confirmados','10/10');await act('ajustar');await act('executar');await act('aprovar');
 await has('decisao persistida','Decisão registrada');await capture('mcp');
 await act('tab-fila');await act('criar');await act('pausar-1');await act('retomar-1');
 await act('avancar-1');await has('equipe executada','1 entrega');
 await act('comparar');await has('comparacao aguarda aprovacao','Conclua e aprove');
 await act('tab-memoria');await act('nova');await js("$('labFonte').value='Amostra';$('labTexto').value='Estoque de teste'");
 await act('salvar-0');await js("$('labBusca').value='saldo'");await act('buscar');await has('busca por conceito','Estoque de teste');
 await act('excluir-1');await act('remover-1');await has('nota removida','0 registros');
 await act('nova');await js("$('labClasse').value='procedimento';$('labFonte').value='Exemplo';$('labEvidencia').value='v1';$('labTexto').value='Checar saldo por variante.'");
 await act('salvar-0');await has('procedimento pendente','pendente');await act('aprovar-2');
 await act('reconstruir');await has('indice reconstruido','aprovado');
 await act('tab-biblioteca');await act('propor-margem');await act('testar-margem');await act('aprovar-margem');await act('instalar-margem');
 await act('executar-margem');await has('execucao da versao ativa','v1');await capture('biblioteca');
 await act('desativar-margem');await has('desativacao','desativada');
 await js("window.originalFetch=window.fetch;window.fetch=async()=>{throw TypeError('offline')}");
 await act('tab-evolution');await check('falha sinalizada',"!$('conexao').hidden");
 await js("window.fetch=originalFetch;$('reconectar').focus();$('reconectar').click()");
 await wait("$('conexao').hidden");await check('reconexao preserva tela pendente',"$('labBody').textContent.includes('Tentar novamente')");
 await act('atualizar');await has('leitura apos reconexao','18 unidades ou mais');
 await click('theme');await size(390,844);await act('tab-evolution');await capture('evolution-compacto');
 await act('tab-estoque');await capture('estoque-compacto');
}
async function empresa(){
 const sel=async s=>{await wait('!!document.querySelector('+JSON.stringify(s)+')');await js('document.querySelector('+JSON.stringify(s)+').click()')};
 const abrir=k=>sel('.emp-wrap nav [data-area="'+k+'"]');
 const enviar=async(id,d)=>{
  await wait('!!document.getElementById('+JSON.stringify(id)+')');
  await js("(()=>{const f=document.getElementById("+JSON.stringify(id)+");for(const [k,v] of Object.entries("+JSON.stringify(d)+"))f.elements[k].value=v;if(!f.checkValidity())throw Error('invalid');f.requestSubmit()})()");
 };
 const senha=process.env.WOLF_TESTE_SENHA, organizacao='demonstracao',usuario='gestor';
 await click('go:company');
 await wait("!!$('emp-login')");
 if(!process.argv.includes('--aprovacoes')){
 await capture('empresa-entrar');
 await sel('#emp-troca');
 await enviar('emp-login',{organizacao,usuario,senha,repetir:senha});
 await wait("!!$('emp-sair')");
 await check('organizacao protegida',"document.querySelector('.emp-title h1').textContent==='administracao'");
 await check('administracao sem conversas',"!document.querySelector('[data-area=conversas]')");
 await capture('empresa-painel');
 await abrir('contas');
 await sel('#ct-consumo');
 await wait("$('ct-resumo').textContent.includes('Turnos')");
 await js("$('ct-periodo').value='dia';$('ct-turnos').value='37';$('ct-confirmar-limite').click();$('ct-limitar').click()");
 await wait("$('ct-aviso').textContent.includes('Limite salvo')");
 await check('teto geral',"$('ct-resumo').textContent.includes('37')");
 await capture('empresa-custos');
 await abrir('equipe');
 await enviar('emp-projeto',{projeto:'operacao',usuario,senha,repetir:senha});
 await wait("!!$('emp-login')");
 await enviar('emp-login',{organizacao,projeto:'operacao',usuario,senha});
 await wait("!!$('emp-sair')");
 await check('projeto criado',"document.querySelector('.emp-title h1').textContent==='operacao'");
 await abrir('equipe');
 for(const papel of ['operador','supervisor','auditor']){
  await enviar('emp-criar',{usuario:papel,papel,senha});
  await wait("!!document.querySelector('[data-usuario="+papel+"]')");
  await check('perfil '+papel,"!$('emp-projeto')");
 }
 await capture('empresa-equipe');
 await sel('[data-usuario=operador]');
 await sel('#emp-revisar .primary');
 await wait("!!document.querySelector('[data-op=reativar]')");
 await sel('[data-usuario=operador]');
 await sel('#emp-revisar .primary');
 await wait("!!document.querySelector('[data-usuario=operador][data-op=suspender]')");
 await check('reativacao', "!!$('emp-criar')");
 await abrir('operacao');
 await wait("!!document.querySelector('[data-operacao=sem_avaliacao]')");
 await check('sem liberacao inicial',"!$('emp-detalhes').querySelector('form')");
 await sel('#emp-detalhes [data-area=diario]');
 await wait("!!document.querySelector('[data-diario-estado=inicial]')");
 await capture('empresa-diario');
 await size(390,844);
 await capture('empresa-diario-movel');
 await abrir('contas');
 await sel('#ct-consumo');
 await wait("$('ct-resumo').textContent.includes('Turnos')");
 await check('herda limite da organizacao',"$('ct-resumo').textContent.includes('37')");
 await capture('empresa-consumo-movel');
 await size(1440,900);
 await abrir('recuperacao');
 await sel('[data-rec-form=preparar] button');
 await wait("!!document.querySelector('[data-rec-form=retomar]')");
 await check('resposta antes do corte', "$('emp-detalhes').textContent.includes('1 resposta preservada')");
 await click('theme');
 await capture('empresa-recuperacao');
 await abrir('auditoria');
 await wait("!!document.querySelector('.emp tbody tr')");
 await check('trilha sem senha',"!$('emp-detalhes').textContent.includes("+JSON.stringify(senha)+")");
 await capture('empresa-auditoria');
 await sel('#emp-sair');
 await enviar('emp-login',{organizacao,projeto:'operacao',usuario:'operador',senha});
 await wait("!!$('emp-sair')");
 await check('menor privilegio',"!document.querySelector('[data-area=equipe],[data-area=auditoria]')");
 await abrir('conversas');
 await wait("document.querySelector('[data-conversas]')?.textContent.includes('Nenhuma conversa')");
 await check('caixa protegida do operador',"!document.querySelector('[data-erro]').textContent");

 await abrir('contas');
 await wait("!!$('ct-estado')");
 await check('sem alterar limite',"!$('ct-limitar')");
 }else{
 await enviar('emp-login',{organizacao,projeto:'operacao',usuario,senha});
 await wait("!!$('emp-sair')");
 const trocar=async usuario=>{
  await sel('#emp-sair');
  await enviar('emp-login',{organizacao,projeto:'operacao',usuario,senha});
  await wait("!!$('emp-sair')");
  await abrir('piloto');
  await wait('!!document.querySelector("[data-reler]")');
 };
 const confirmar=async(a,esperado)=>{
  await sel('[data-piloto='+a+']');
  await sel('[data-revisao] .primary');
  await wait("!document.querySelector('[data-revisao]:not([hidden])')&&$('emp-detalhes').textContent.includes("+JSON.stringify(esperado)+")");
  if(a==='conferir')await wait("!document.querySelector('[data-piloto=conferir]')");
  await check('piloto '+a,"!!document.querySelector('[data-reler]')");
 };
 await abrir('piloto');await confirmar('preparar','Em treinamento');
 await trocar('auditor');await confirmar('validar','Revisado');
 await trocar('supervisor');await confirmar('liberar','Em simulação');
 await trocar('operador');
 await wait("!!document.querySelector('[data-proposta]')");
 await js("(()=>{let f=document.querySelector('[data-proposta]');f.elements.codigo.value='teste-01';f.elements.novo.value='9';f.requestSubmit()})()");
 await sel('[data-revisao] .primary');
 await wait("$('emp-detalhes').textContent.includes('teste-01')&&!document.querySelector('[data-revisao]:not([hidden])')");
 await check('operador nao aprova',"!document.querySelector('[data-piloto=aprovar]')");
 await trocar('supervisor');await confirmar('aprovar','aprovada');
 await trocar('operador');await confirmar('aplicar','aplicada');
 await trocar('auditor');await confirmar('conferir','conferida');
 await check('recibo da copia',"$('emp-detalhes').textContent.includes('Recibo ')");
 await capture('empresa-aprovacoes');
 await trocar('operador');await sel('[data-piloto=reverter]');
 await js("document.querySelector('[data-revisao] input').value='teste-02'");
 await sel('[data-revisao] .primary');
 await wait("$('emp-detalhes').textContent.includes('teste-02')&&!document.querySelector('[data-revisao]:not([hidden])')");
 await trocar('supervisor');await confirmar('aprovar','aprovada');
 await trocar('operador');await confirmar('aplicar','aplicada');
 await trocar('auditor');await confirmar('conferir','conferida');
 await check('reversao na copia',"document.querySelector('.emp-kpi strong').textContent==='12'&&$('emp-detalhes').textContent.split('Recibo ').length===3");
 await trocar('operador');await abrir('conversas');
 await wait("!!document.querySelector('.emp-thread article')");
 await sel('[data-atualizar]');await wait("!document.querySelector('[data-atualizar]').disabled");
 await check('parecer unico em texto simples',"document.querySelectorAll('.emp-thread article').length===2&&!document.querySelector('.emp-thread em')&&document.querySelector('.emp-thread p').textContent==='<em>TesteProtegido</em>'");
 await check('resultado aprovado unico',"document.querySelectorAll('.emp-thread article')[1].querySelector('p').textContent==='Saldo aprovado 14'");
 await size(390,844);await capture('empresa-conversas-protegidas');await size(1440,900);
 await sel('[data-reiniciar]');await sel('.emp-thread [type=button]');
 await check('cancelar preserva historico',"!!document.querySelector('.emp-thread article')");
 await sel('[data-reiniciar]');await sel('.emp-thread .danger');
 await wait("document.querySelector('.emp-thread')?.textContent.includes('Conversa 2')");
 await check('reinicio sem parecer antigo',"!document.querySelector('.emp-thread article')&&![JSON.stringify(sessionStorage),JSON.stringify(localStorage)].join('').includes('TesteProtegido')");
 }
 await click('go:missions');await click('go:company');
 await check('retorno pede nova sessao',"!!$('emp-login')&&!$('emp-sair')");
 await check('sem credenciais no armazenamento',"![JSON.stringify(localStorage),JSON.stringify(sessionStorage)].join('').includes("+JSON.stringify(senha)+")");
 if(err.length)throw Error('runtime errors');
}
async function desktopRoutines(){
 const press=async a=>{
  const selector=JSON.stringify('[data-routine="'+a+'"]');
  await wait("!!document.querySelector("+selector+")");
  await js("document.querySelector("+selector+").click()");
 };
 const fit="['routinesPage','modal'].every(id=>$(id).scrollWidth<=$(id).clientWidth+1)";
 await wait("!!document.querySelector('[data-act=\\\"go:routines\\\"]')");
 await click('go:routines');
 await wait("!!document.querySelector('.rtStart')");
 await check('três atividades, sem dados no primeiro acesso',"document.querySelectorAll('.rtStart button').length===3&&!document.querySelector('.rtRow')");
 await size(360,720);
 await press('pagina');
 await check('página pública, tela estreita e sem autorização prévia',fit+"&&$('rtForm').elements.alvo.type==='url'&&!$('rtForm').elements.confirmar.checked");
 await js("$('rtForm').elements.confirmar.click();$('rtForm').elements.nome.dispatchEvent(new Event('input',{bubbles:true}))");
 await check('edição exige nova autorização',"!$('rtForm').elements.confirmar.checked");
 await click('close');
 await press('git');
 await check('pasta Git sem termo',fit+"&&$('rtForm').elements.alvo.type==='text'&&!$('rtForm').elements.termo");
 await click('close');
 await press('lembrete');
 await js("const form049=$('rtForm'),f049=form049.elements;f049.nome.value='Revisar o roteiro';f049.atraso.value='5';f049.frequencia.value='repetir';f049.frequencia.dispatchEvent(new Event('change'));f049.intervalo.value='4';f049.confirmar.click()");
 await check('mínimo de cinco minutos',fit+"&&!form049.checkValidity()");
 await js("f049.usarIA.click()");
 await check('IA opcional local e consentimento separado',fit+"&&!f049.confirmar.checked&&f049.modelo.required&&f049.objetivo.required&&f049.limite.max==='20'&&f049.provedor.options.length===3");
 await js("f049.usarIA.click()");
 await check('sem IA por padrão', "!f049.modelo.required&&!f049.objetivo.required&&f049.limite.max==='100'");
 await js("f049.intervalo.value='5';f049.confirmar.checked=false");
 await check('consentimento obrigatório',"!form049.checkValidity()");
 await js('f049.confirmar.click();form049.requestSubmit()');
 await wait("!$('modal').open&&!!document.querySelector('.rtRow')");
 await check('rotina ativa sem duplicação',fit+"&&document.querySelectorAll('.rtRow').length===1&&$('rtData').textContent.includes('Revisar o roteiro')");
 await press('pausar');
 await press('retomar');
 await check('confirmação de retomada',"!!$('rtConfirm')");
 await js("$('rtConfirm').requestSubmit()");
 await wait("!$('modal').open&&!!document.querySelector('[data-routine=pausar]')");
 await press('parar');
 await wait("!!document.querySelector('[data-routine=retomar]')");
 await check('parada geral',fit+"&&$('rtData').textContent.includes('Pausada')");
 await press('revogar');
 await js("$('rtConfirm').requestSubmit()");
 await wait("!$('modal').open&&$('rtData').textContent.includes('Revogada')");
 await size(1280,840);
 await click('theme');
 await press('nova');
 await js("const f050=$('rtForm').elements;f050.nome.value='Teste de aviso';f050.confirmar.click();$('rtForm').requestSubmit()");
 await wait("!$('modal').open&&!!document.querySelector('.rtNotices')&&$('rtData').textContent.includes('Concluída')");
 await size(360,760);
 await press('historico');
 await wait("!!document.querySelector('#rtHistory li')");
 await check('histórico local em tela estreita',fit+"&&$('rtHistory').textContent.includes('#1')&&$('rtHistory').textContent.includes('Teste de aviso')&&studioGroups.catalog().uso.tentativas===0");
 await click('close');
 await size(1280,840);
 await check('lembrete executado e aviso no painel',fit+"&&$('rtData').textContent.includes('Teste de aviso')&&studioGroups.catalog().uso.tentativas===0");
 await click('go:talk');
 await click('go:routines');
 await wait("!!document.querySelector('.rtNotices')");
 await check('persistência sem duplicar',fit+"&&document.querySelectorAll('.rtRow').length===2&&$('rtData').textContent.includes('Concluída')");
 await js(`(async()=>{
  let catalog=await post({acao:'catalogo'});
  for(const [nome,provedor,permissoes] of [
    ['Roteiro','ollama',['receber','enviar']],['Edição','lmstudio',['receber']],
    ['Sem acesso','ollama',[]],['Assinatura','codex',['receber']]]){
   const dados={id:'',nome,provedor,permissoes,instrucoes:'Sugerir uma revisão.',modelo_real:provedor==='codex'?'':'local',
    ferramentas:[],teto:0,modelo:'cobertura',icone:'book',cor:'blue'};
   catalog=await post({acao:'agente',versao:catalog.versao,dados});
  }
  const membros=catalog.agentes.slice(0,2).map(m=>m.id);
  await post({acao:'grupo',versao:catalog.versao,dados:{id:'',nome:'Estudos',membros}});
 })()`);
 await click('go:talk');
 await click('go:routines');
 await wait("!!document.querySelector('.rtNotices')");
 await size(360,720);
 await press('nova');
 await js(`const set050=(f,key,value)=>{
  const el=f[key];el.value=value;
  for(const name of ['input','change'])el.dispatchEvent(new Event(name,{bubbles:true}));
 },plan050=(f,label)=>set050(f,'destino',[...f.destino.options].find(o=>o.textContent.endsWith(label)).value);
 const team050=$('rtForm').elements;
 team050.nome.value='Sessão de leitura';plan050(team050,'Sem acesso');`);
 await check('recebimento bloqueado por permissão',"!team050.destino.checkValidity()&&team050.autorizarVinculo.disabled&&!!$('rtReason').textContent");
 await js("plan050(team050,'Assinatura')");
 await check('assinatura limitada a avisos sem inferência',"team050.modo.value==='aviso'&&team050.modo.options[1].disabled&&team050.destino.checkValidity()");
 await js("plan050(team050,'Estudos')");
 await check('grupo exige autorização própria',fit+"&&!team050.autorizarVinculo.checked&&team050.autorizarVinculo.required&&team050.agente.disabled&&$('rtMembers').children.length===2&&!team050.modo.options[1].disabled");
 await js("team050.confirmar.click();team050.autorizarVinculo.click();set050(team050,'modo','analisar');set050(team050,'frequencia','repetir');set050(team050,'limite','11')");
 await check('análise em grupo limitada a 20 chamadas',fit+"&&team050.meta.required&&team050.limite.max==='10'&&!team050.limite.checkValidity()&&!team050.confirmar.checked&&!team050.autorizarVinculo.checked");
 await js("set050(team050,'limite','10');set050(team050,'meta','Organizar estudos');team050.confirmar.click();team050.autorizarVinculo.click()");
 await check('orçamento visível antes de ativar',fit+"&&$('rtForm').checkValidity()&&$('rtBudget').textContent.includes('20 chamadas')");
 await js("set050(team050,'frequencia','unica');set050(team050,'modo','aviso');team050.confirmar.click()");
 await check('sem consentimento separado a entrega fica bloqueada',"!$('rtForm').checkValidity()&&!team050.meta.required");
 await js("team050.autorizarVinculo.click();$('rtForm').requestSubmit()");
 await wait("!$('modal').open&&document.querySelectorAll('.rtNotices li').length===2");
 await check('grupo recebe aviso sem IA',fit+"&&$('rtData').textContent.includes('Conversa do grupo')&&$('rtData').textContent.includes('Estudos')");
 await press('nova');
 await js("const direct050=$('rtForm').elements;direct050.nome.value='Organizar tópicos';plan050(direct050,'Roteiro');direct050.confirmar.click();direct050.autorizarVinculo.click();$('rtForm').requestSubmit()");
 await wait("!$('modal').open&&document.querySelectorAll('.rtNotices li').length===3");
 await check('agente recebe aviso sem IA',fit+"&&$('rtData').textContent.includes('Conversa do agente')&&$('rtData').textContent.includes('Roteiro')");
 await click('go:talk');
 await wait("!!document.querySelector('#channelNotices summary')");
 await js("document.querySelector('#channelNotices summary').click()");
 await check('somente o aviso do grupo em Estudos',
  "document.querySelector('.channelTitle h1').textContent==='Estudos'&&document.querySelectorAll('#channelNotices article').length===1&&$('channelNotices').textContent.includes('Sessão de leitura')&&!$('channelNotices').textContent.includes('Organizar tópicos')&&$('channelNotices').scrollWidth<=$('channelNotices').clientWidth+1");
 await size(1280,840);
 await click(await js("document.querySelector('.talkDirectory [data-act^=direct]').dataset.act"));
 await wait("document.querySelector('.channelTitle h1')?.textContent==='Roteiro'&&!!document.querySelector('#channelNotices summary')");
 await check('troca para agente sem vazamento do aviso de grupo',
  "document.querySelectorAll('#channelNotices article').length===1&&$('channelNotices').textContent.includes('Organizar tópicos')&&!$('channelNotices').textContent.includes('Sessão de leitura')");
 await click(await js("document.querySelector('.talkDirectory [data-act^=room]').dataset.act"));
 await wait("document.querySelector('.channelTitle h1')?.textContent==='Estudos'&&!!document.querySelector('#channelNotices summary')");
 await check('reabrir o canal preserva um único aviso',
  "document.querySelectorAll('#channelNotices article').length===1&&!$('channelNotices').textContent.includes('Organizar tópicos')");
 await check('zero turnos de conversa',"(async()=>(await post({acao:'catalogo'})).uso.tentativas===0)()");
 if(err.length)throw Error('runtime errors');
}

async function desktopLimits(){
 await wait("!!document.querySelector('[data-act=\"go:connections\"]')");
 await click('go:connections');
 await click('editProvider:openai-api');
 await wait("!!$('connectionForm')");
 for(const w of [390,1200]){
  await size(w,850);
  await check('formulário cabe em '+w, "$('modal').scrollWidth<=$('modal').clientWidth+1");
 }
 await js(`(()=>{
  const f=$('connectionForm').elements;
  f.chave.value=crypto.randomUUID();
  f.modelos.value='gpt-4.1';f.limite.value=8;
  f.dia.value=0;f.semana.value=3;f.mes.value=6;
  $('connectionForm').requestSubmit()
 })()`);
 await wait("!$('modal').open&&!busy");
 await check('sem saldo e limites preservados', "$('connections').textContent.includes('0 disponíveis · Dia 0/0 · Semana 0/3 · Mês 0/6')");
 await click('checkProvider:openai-api');
 await click('agentWith:openai-api');
 await wait("!!$('agentForm')");
 await js("$('listModels').click()");
 await wait("!$('listModels').disabled&&$('accountHint').textContent.includes('Conexão ao salvar')");
 await js(`(()=>{
  const f=$('agentForm').elements;
  f.nome.value='Revisão de custos';f.instrucoes.value='Confira os limites.';
  f.modelo_real.value='gpt-4.1';
  $('agentForm').requestSubmit();
 })()`);
 await wait("!busy&&!$('modal').open");
 await check('agente vinculado', "studioGroups.catalog().agentes.length===1&&studioGroups.catalog().agentes[0].conexao_api.length===32");
 await check('zero tentativas', "studioGroups.catalog().uso.tentativas===0");
 if(err.length)throw Error('runtime errors');
}
async function desktopComputer(){
 await wait("!!document.querySelector('[data-act=\"go:computer\"]')");
 await click('go:computer');
 await check('primeiro acesso ao computador', "!!document.querySelector('.pcEmpty')");
 await js(`(async()=>{
  let c=await post({acao:'catalogo'});
  for(const nome of ['Autor','Revisor']){
   const dados={id:'',nome,provedor:'lmstudio',permissoes:[],instrucoes:'Propor uma revisão.',modelo_real:'local',
    ferramentas:[],teto:0,modelo:'cobertura',icone:'book',cor:'blue'};
   c=await post({acao:'agente',versao:c.versao,dados});
  }
  await studioGroups.load();render()
 })()`);
 const press=async k=>{
  const sel="document.querySelector('[data-computer="+k+"]')";
  await wait("!!"+sel);
  await js(sel+'.click()');
 };
 await wait("!!$('pcWeb')&&!!$('pcCode')");
 if(process.argv.includes('--desktop-vm')){
  await press('vm-open');
  for(let i=0;i<200;i++){
   if(await js("!!$('pcVmScreen')?.naturalWidth")||i>10&&await js("!!document.querySelector('[data-computer=vm-open]')"))break;
   await sleep(1000);
  }
  await check('tela Linux entregue', "$('pcVmScreen')?.naturalWidth===800&&$('pcVmScreen').naturalHeight===480&&!$('pcVmScreen').hidden");
  await press('vm-notas');
  await wait("!!$('pcVmNote')");
  await js("$('pcVmNote').elements.nota.value='Agenda <b>A</b>';$('pcVmNote').requestSubmit()");
  await wait("document.querySelector('.vmRevision')?.textContent.includes('Versão 2')&&!!$('pcVmNote')");
  await size(360,760);
  await check('nota literal em tela estreita', "$('pcVmNote').elements.nota.value==='Agenda <b>A</b>'&&$('computerPage').scrollWidth<=$('computerPage').clientWidth+1");
  const trocar=i=>js("$('pcAgent').selectedIndex="+i+";$('pcAgent').dispatchEvent(new Event('change',{bubbles:true}))");
  await trocar(1);
  await wait("!!document.querySelector('[data-computer=vm-open]')");
  await check('troca limpa tela e nota', "!$('pcVmScreen')&&!$('pcVmNote')&&!$('pcVM').textContent.includes('Agenda')");
  await trocar(0);
  await wait("!!$('pcVmNote')&&!!$('pcVmScreen')?.naturalWidth");
  await check('retorno ao agente', "$('pcVmNote').elements.nota.value==='Agenda <b>A</b>'");
  await press('vm-stop');
  await wait("!!document.querySelector('[data-computer=vm-open]')");
  await check('desligamento limpa tela', "!$('pcVmScreen')&&!$('pcVmNote')");
  return;
 }
 await size(360,760);
 const fit="$('computerPage').scrollWidth<=$('computerPage').clientWidth+1";
 await check('ferramentas em tela estreita',fit+"&&!$('pcWeb').elements.url.value");
 await js("$('pcWeb').elements.url.value='http://127.0.0.1/';$('pcWeb').requestSubmit()");
 await wait("!!$('pcStatus').textContent");
 await check('endereço local bloqueado', "!!$('pcWeb')");
 await check('roteiro, leitor e estação', "!!$('pcReader')&&!!$('pcRoute')&&!!document.querySelector('[data-computer=openDesk]')");
 await js("$('pcReader').elements.documento.value='Texto para leitura. '.repeat(90);$('pcReader').requestSubmit()");
 await wait("!!document.querySelector('[data-computer=ler-proxima]')||!!$('pcStatus').textContent");
 await check('abertura do processo leitor',"!!document.querySelector('[data-computer=ler-proxima]')");
 await press('ler-proxima');
 await wait("$('pcTools').textContent.includes('Página 2 de 2')");
 await check('avanço do leitor',"$('pcTools').textContent.includes('Página 2 de 2')");
 await press('ler-ampliar');
 await wait("$('pcTools').textContent.includes('125%')");
 await check('ampliação do leitor',"$('pcTools').textContent.includes('125%')");
 const pauseReader=async()=>{
  await js(`(()=>{
   const agent=$('pcAgent').value;
   window.pcLoad=Promise.allSettled(Array.from({length:8},()=>post({agente:agent,ferramenta:'leitor',pedido:{acao:'estado'}},'/computador')));
   window.pcMs=0;
   const start=performance.now();
   const observer=new MutationObserver(()=>{
    if(document.querySelector('[data-computer=ler-retomar]')){
     window.pcMs=performance.now()-start;
     observer.disconnect();
    }
   });
   observer.observe($('pcTools'),{childList:true,subtree:true});
   document.querySelector('[data-computer=stop]').click();
  })()`);
  await wait('window.pcMs>0');
  await check('oito consultas de estado simultâneas',"window.pcLoad.then(res=>res.length===8&&res.every(r=>r.status==='fulfilled'))");
  console.log('Pausa do clique ao painel, ms',await js('Math.round(window.pcMs)'));
 };
 for(let i=0;i<4;i++){
  await pauseReader();
  await press('ler-retomar');
  await wait("!!document.querySelector('[data-computer=ler-assumir]')");
 }
 await pauseReader();
 await check('leitor pausado com página e zoom preservados',fit+"&&$('pcTools').textContent.includes('Página 2 de 2 · 125%')");
 await press('ler-encerrar');
 await wait("!!$('pcReader')");
 await press('open');
 await wait("!!$('pcText')");
 await js("$('pcText').elements.texto.value='<b>rascunho</b>';$('pcText').requestSubmit()");
 await wait("!!document.querySelector('[data-computer=confirmar]')");
 await check('prévia literal antes de confirmar',fit+"&&!document.querySelector('#pcTools pre b')");
 await press('confirmar');
 await wait("!!$('pcText')&&!!document.querySelector('[data-computer=desfazer]')");
 const change=i=>js("$('pcAgent').selectedIndex="+i+";$('pcAgent').dispatchEvent(new Event('change',{bubbles:true}))");
 await change(1);
 await wait("!!$('pcTools')&&$('pcTools').textContent.includes('Outro agente')");
 await check('outro agente não vê o texto', "!$('pcTools').textContent.includes('<b>rascunho')");
 await change(0);
 await wait("!!$('pcText')");
 await press('limpar');
 await wait("!!document.querySelector('[data-computer=confirmar]')");
 await press('stop');
 await wait("!!document.querySelector('[data-computer=retomar]')");
 await check('pausa cancelou limpeza', "!!document.querySelector('#pcTools pre')&&!document.querySelector('[data-computer=confirmar]')");
 await press('encerrar');
 await wait("!!document.querySelector('[data-computer=open]')");
 await check('janela de rascunho encerrada',"!!document.querySelector('[data-computer=open]')");
 await size(1280,840);
 await js("$('pcCode').elements.codigo.value='def ola(): return 2';$('pcCode').requestSubmit()");
 await wait("/Sintaxe válida|Confira o Docker|Remoção incerta|Análise cancelada/.test($('pcTools').textContent)");
 await check('análise concluída', "$('pcTools').textContent.includes('Sintaxe válida')");
 await check('contêiner validou sem executar',fit+"&&$('pcTools').textContent.includes('1 função')");
 await check('zero turnos no computador',"studioGroups.catalog().uso.tentativas===0");
 if(err.length)throw Error('runtime errors');
}
async function desktopNavigation(){
 const at=selector=>"document.querySelector("+JSON.stringify(selector)+")";
 const press=async selector=>{
  await wait(at(selector)+"&&!"+at(selector)+".disabled");
  await js(at(selector)+".click()");
 };
 const fit="$('modal').scrollWidth<=$('modal').clientWidth+1";
 await wait("!!document.querySelector('[data-act=\\\"go:routines\\\"]')");
 const search=term=>js("$('nvSearch').value="+JSON.stringify(term)+";$('nvSearch').dispatchEvent(new Event('input'))");
 await click('go:routines');
 await size(360,720);
 await press('[data-routine=navegar]');
 await wait("!!$('nvForm')");
 await check('sessão sem credenciais em tela estreita',fit+"&&!$('nvURL').value");
 await js("$('nvURL').value='https://leitura.example/';$('nvForm').requestSubmit()");
 await wait("!!document.querySelector('[data-nv=abrir]')");
 await check('confirmação prévia do endereço',fit+"&&document.querySelector('.nvPreview code').textContent==='https://leitura.example/'&&!$('nvText')");
 await press('[data-nv=abrir]');
 await wait("!!$('nvText')");
 await check('HTML sem script, imagens ou links externos',fit+"&&$('nvText').textContent.includes('Texto público')&&!$('nvText').querySelector('script,img,a')&&$('nvLinks').children.length===2");
 await search('público');
 await check('pesquisa local', "$('nvText').querySelectorAll('mark').length===1");
 await search('.*');
 await check('pesquisa literal', "$('nvText').querySelectorAll('mark').length===0");
 await press('[data-link="0"]');
 await wait("document.querySelector('.nvPreview code')?.textContent==='https://leitura.example/guia'");
 await press('[data-nv=assumir]');
 await wait("!!document.querySelector('[data-nv=retomar]')");
 await check('controle manual sem links ou aprovação pendente',fit+"&&!$('nvLinks')&&!document.querySelector('[data-nv=abrir]')&&!!$('nvText')");
 await press('[data-nv=retomar]');
 await press('[data-link="0"]');
 await press('[data-nv=abrir]');
 await wait("$('nvText')?.textContent.includes('Parte dois')");
 await check('segundo documento isolado',fit+"&&!!document.querySelector('[data-nv=voltar]')");
 await size(1280,840);
 await press('[data-nv=voltar]');
 await wait("$('nvText')?.textContent.includes('Texto público')");
 await press('[data-link="0"]');
 await wait("!!document.querySelector('[data-nv=abrir]')");
 await check('voltar e revisitar em memória',fit+"&&document.querySelector('[data-nv=abrir]').textContent==='Usar cópia'");
 await press('[data-nv=abrir]');
 await wait("$('nvText')?.textContent.includes('Parte dois')");
 await search('Parte');
 await press('[data-nv=rotina]');
 await wait("!!$('rtForm')");
 await check('rascunho de rotina sem autorização herdada',"$('rtForm').elements.alvo.value.startsWith('https://leitura.example/')&&$('rtForm').elements.termo.value==='Parte'&&!$('rtForm').elements.confirmar.checked");
 await js("const fr050=$('rtForm').elements;fr050.frequencia.value='evento';fr050.frequencia.dispatchEvent(new Event('change'))");
 await check('evento sem horário ou recorrência',"fr050.atraso.disabled&&fr050.intervalo.disabled&&fr050.limite.disabled&&!$('rtEvent').hidden");
 await click('close');
 await check('fechar rascunho', "!$('modal').open");
 await click('theme');
 await press('[data-routine=navegar]');
 await check('nova janela de navegação', "$('modal').open&&!!$('nvRoot')");
 await wait("!!$('nvForm')");
 await check('histórico descartado ao encerrar',fit+"&&!$('nvText')&&!$('nvURL').value");
 await click('close');
 await wait("!$('modal').open");
 if(err.length)throw Error('runtime errors');
}

async function main(){
 const url=fs.readFileSync(0,'utf8').trim();
 const portfile=path.join(profile,'DevToolsActivePort');
 for(let i=0;i<120&&!fs.existsSync(portfile);i++)await sleep(100);
 const port=Number(fs.readFileSync(portfile,'utf8').split(/\s/)[0]);
 const tabs=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 ws=new WebSocket(tabs.find(x=>x.type==='page'&&x.url==='about:blank').webSocketDebuggerUrl);
 ws.onclose=event=>{if(process.exitCode===1)console.log("Conexão encerrada",event.code,jobs.size)};
 ws.onmessage=({data})=>{const e=JSON.parse(data);if(e.id) {jobs.get(e.id)?.(e.result);jobs.delete(e.id)}if(e.method==='Runtime.exceptionThrown')err.push(e.params.exceptionDetails.text)};
 await new Promise(resolve=>ws.onopen=resolve);
 await send('Runtime.enable');await send('Page.enable');await size(1440,900);
 await send('Page.navigate',{url});
 if(process.argv.includes('--desktop-computador')||process.argv.includes('--desktop-vm'))return desktopComputer();
 if(process.argv.includes('--desktop-navegacao'))return desktopNavigation();
 if(process.argv.includes('--desktop-rotinas'))return desktopRoutines();
 if(process.argv.includes('--desktop-limites'))return desktopLimits();
 await wait("!!document.querySelector('.hero')");await sleep(500);
 if(process.argv.includes('--empresa'))return empresa();
 await accessibility();
 if(process.argv.includes('--evolution')){
  await evolution();
  if(err.length)throw Error('runtime errors');
  return;
 }
 if(process.argv.includes('--misto')){
  await mixedConversation();
  if(err.length)throw Error('runtime errors');
  return;
 }
 if(process.argv.includes('--livre')){
  await freeConversation();
  if(err.length)throw Error('runtime errors');
  return;
 }
 if(process.argv.includes('--conversas')){
  await conversation(true);
  if(err.length)throw Error('runtime errors');
  return;
 }
 await capture('estudio');await check('first step',"data.dialogo.proximo==='variacao'");
 await size(1280,720);await capture('compacto');
 await size(390,844);await capture('mobile');
 await check('marca compacta',"document.querySelector('.bread .home').offsetWidth===32");
 await js("document.querySelector('.bread .home').click()");
 await check('atalho da marca',"page==='missions'");
 await click('sidebar');await click('mission:');
 await click('tab:flow');await capture('fluxo-compacto');
 await check('fluxo vertical', "document.querySelectorAll('.node')[1].offsetTop>document.querySelector('.node').offsetTop");
 await click('tab:activity');
 await click('context');await check('drawer',"document.body.classList.contains('show-detail')");
 await check('focus trap', "$('context').contains(document.activeElement)&&$('conteudo').inert&&$('side').inert");
 await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});await sleep(90);
 await check('focus return', "document.activeElement.dataset.act==='context'&&!$('conteudo').inert");
 await click('context');await click('dismiss');await click('sidebar');await click('search');await check('search',"$('modal').open");
 await js("document.getElementById('query').value='cadastro';document.getElementById('query').dispatchEvent(new Event('input'))");
 await check('filter',"document.querySelectorAll('.matches button').length===1");await click('close');
 await size(1440,900);await click('theme');await capture('noturno');await click('theme');
 await click('tab:evidence');await capture('evidencias');
 const point=await js("(()=>{const r=document.querySelector('[data-act=\"tab:flow\"]').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()");
 for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,button:'left',clickCount:1,...point});
 await wait("!!document.querySelector('.diagram')");await capture('fluxo');
 await check('pedido de comparacao',"document.querySelector('.delivery').textContent.includes('r00005')&&document.querySelector('.upcoming').dataset.act==='inspect:variacao'");
 await click('inspect:integridade');await check('parecer confirmado', "$('modal').textContent.includes('9 valores')&&$('modal').textContent.includes('Claude Code')");
 await click('close');await click('theme');await capture('fluxo-noturno');await click('theme');
 await send('Page.reload');await sleep(550);await wait("!!document.querySelector('.diagram')");
 await check('fluxo sem debito',"data.historico.length===1&&tab==='flow'");
 await click('step:variacao');await check('handoff',"data.dialogo.estado==='concluida'&&data.historico.length===2");
 await check('fluxo concluido',"document.querySelectorAll('.node .confirmada').length===2&&document.querySelector('.delivery').textContent.includes('Sem alerta')");
 await click('tab:activity');
 await send('Page.reload');await sleep(500);await wait("!!document.querySelector('.hero')");await check('reload',"data.dialogo.estado==='concluida'&&data.historico.length===2");await capture('final');
 await click('go:team');await click('pilot');await capture('agentes');await js("document.querySelector('[name=integridade]').value='codex';document.querySelector('#profiles').requestSubmit()");await click('save');
 await check('new round',"data.dialogo.proximo==='integridade'&&data.painel.revisao===2");
 await click('tab:flow');await check('sem parecer herdado',"document.querySelector('.upcoming').dataset.act==='inspect:integridade'&&!document.querySelector('.node .confirmada')&&!document.querySelector('.delivery').textContent.includes('r00005')");
 await click('go:cost');await click('go:history');await click('review:1');
 await check('rodada anterior', "$('modal').open&&$('modal').textContent.includes('Claude Code')&&$('modal').textContent.includes('Sem alerta')&&!$('modal').querySelector('[data-act^=step]')");
 await capture('rodada');await click('close');await click('refresh');
 await check('saldo apos consulta',"data.historico.length===2&&data.painel.revisao===2&&data.painel.perfis.integridade.provedor==='codex'&&data.painel.perfis.integridade.gasto===1");
 await click('go:missions');
 await click('new');await js("document.querySelector('[name=name]').value='teste';document.querySelector('#create').requestSubmit()");
 await wait('!document.body.classList.contains("busy")');
 await check('new mission',"data.detalhe.codigo==='teste'");
 await check('fluxo limitado a equipe',"!document.querySelector('[data-act=\"tab:flow\"]')");
 await click('act:autorizar');await click('act:processar');await check('approval',"data.detalhe.estado==='aprovacao'");
 await click('act:aprovar');await click('run:aprovar');await check('completed',"data.detalhe.estado==='concluida'&&data.detalhe.resultados.length===10");
 await click('tab:evidence');await capture('lote');
 await js("document.querySelector('.skip').click()");
 await send('Page.reload');await sleep(650);await wait("!!document.querySelector('.hero')");
 await check('restore evidence',"data.detalhe.codigo==='teste'&&tab==='evidence'&&data.detalhe.resultados.length===10");
 await send('Input.dispatchKeyEvent',{type:'keyDown',key:'k',code:'KeyK',modifiers:2,windowsVirtualKeyCode:75});await sleep(90);
 await check('Ctrl K', "$('modal').open&&document.activeElement.id==='query'");await click('close');
 await click('go:missions');await capture('missoes');
 await click('mission:falha-persistente');await click('act:autorizar');await click('act:processar');
 await check('429',"data.detalhe.estado==='espera'&&!data.detalhe.acoes.includes('avancar')");
 await click('new');await js("document.querySelector('[name=name]').value='rascunho'");
 await sleep(4800);
 await check('preserve draft', "$('modal').open&&document.querySelector('[name=name]').value==='rascunho'");
 await click('close');
 await wait("data.detalhe.acoes.includes('avancar')");await check('resume', "data.detalhe.proximo<=data.detalhe.relogio");
 await click('go:team');await click('pilot');await js("document.querySelector('[name=variacaoLim]').value='1';document.querySelector('#profiles').requestSubmit()");await click('save');
 await click('tab:flow');await check('saldo insuficiente',"data.painel.perfis.variacao.saldo===0&&!document.querySelector('[data-act^=step]')&&document.querySelector('.upcoming').textContent.includes('Ver limites')");
 await click('refresh');await check('nenhuma tentativa adicional',"data.historico.length===2&&data.dialogo.proximo==='integridade'");
 await click('go:team');await capture('biblioteca');
 const submit=async id=>{
  await js("document.getElementById('"+id+"').requestSubmit()");
  await wait('!document.body.classList.contains("busy")');
  await check(id+" salvo","!$('modal').open");
 };
 await click('editAgent');
 await check('permissoes negadas por padrao',"!document.querySelector('#agentForm input[type=checkbox]:checked')");
 await click('close');await click('template:conferir');
 await js("$('agentForm').elements.nome.value='Atlas';$('agentForm').elements.cor.value='blue';$('agentForm').elements.icone.value='star';$('agentForm').dispatchEvent(new Event('change'))");
 await capture('criar-agente');await size(390,844);await capture('agente-compacto');await size(1440,900);await submit('agentForm');
 await click('template:comparar');
 await js("$('agentForm').elements.nome.value='Iris';document.querySelector('[value=enviar]').click()");
 await submit('agentForm');
 await click('template:revisar');
 await js("$('agentForm').elements.nome.value='Orion';$('agentForm').elements.cor.value='orange';document.querySelector('[value=receber]').click()");
 await submit('agentForm');
 await check('tres agentes',"document.querySelectorAll('.profileCard').length===3&&document.querySelector('.profileCard .tone-blue')!==null");
 await wait("$('notice').hidden");await capture('personalizados');
 await click('go:groups');await click('editGroup');
 await js("$('groupForm').elements.nome.value='Qualidade de catálogo';for(const idx of [1,2,1]){$('candidate').selectedIndex=idx;$('candidate').dispatchEvent(new Event('change',{bubbles:true}))}document.querySelector('[data-order=down]').click();document.querySelector('[data-order=down]').click();document.querySelectorAll('[data-order=up]')[1].click()");
 await check('ordem escolhida',"[...document.querySelectorAll('.member b')].map(el=>el.textContent).join(',')==='Atlas,Iris,Orion'");
 await capture('criar-grupo');await submit('groupForm');
 await check('receber bloqueado', "!!document.querySelector('.blocked')&&!document.querySelector('[data-act^=advanceGroup]')");
 await capture('grupo-bloqueado');
 const byPrefix=async (prefix,index=0)=>click(await js("document.querySelectorAll('[data-act^="+prefix+"]')["+index+"].dataset.act"));
 await byPrefix('editAgent',2);
 await js("document.querySelector('[value=receber]').click()");
 await submit('agentForm');await byPrefix('advanceGroup');
 await send('Page.reload');await sleep(700);await wait("!!document.querySelector('.groupStage')");
 await check('retomada do grupo',"document.querySelectorAll('.groupStage .confirmada').length===1&&document.querySelector('.groupStage p').textContent.includes('r00005')");
 await capture('grupo');await size(390,844);await capture('grupo-compacto');
 await byPrefix('advanceGroup');await size(1440,900);
 await check('pedido respondido', "document.querySelectorAll('.groupStage p')[1].textContent.includes('pedido respondido')");
 await click('theme');await capture('grupo-noturno');await click('theme');await byPrefix('advanceGroup');
 await check('grupo concluido',"document.querySelectorAll('.groupStage .confirmada').length===3&&!document.querySelector('[data-act^=advanceGroup]')");
 await byPrefix('resetGroup');await byPrefix('restartGroup');
 await check('nova rodada de grupo',"!document.querySelector('.groupStage .confirmada')&&document.querySelector('.library').textContent.includes('Rodada 2')");
 await byPrefix('groupHistory');await check('historico de grupo',"document.querySelectorAll('.receipt').length===3&&$('modal').textContent.includes('r00005')");
 await capture('historico-grupo');await click('close');
 await byPrefix('editGroup');await js("$('groupForm').elements.nome.value='Equipe de revisão'");await submit('groupForm');
 await click('allGroups');await check('grupo editado',"document.querySelector('.groupRow').textContent.includes('Equipe de revisão')");
 await click('go:cost');await check('custos por agente',"[...document.querySelectorAll('.page table:first-of-type tr')].filter(r=>['Atlas','Iris','Orion'].includes(r.cells[0].textContent)&&r.cells[2].textContent==='1').length===3");
 await conversation(false);
 if(err.length)throw Error('runtime errors '+err.length);
}
main().then(()=>{process.exitCode=0}).catch(e=>{console.log(e.name, e.message.startsWith('Timeout')?'Tempo excedido':e.message.startsWith('UI JS')?'Falha de execução JS':'Erro'); console.log('Falha no navegador. Verifique a última etapa concluída.');process.exitCode=1}).finally(async()=>{
 // O navegador precisa fechar o banco do perfil antes de a pasta temporária ser removida.
 if(ws?.readyState===1)ws.send(JSON.stringify({id:++n,method:'Browser.close'}));
 const encerrado=()=>chrome.exitCode!==null||chrome.signalCode!==null;
 for(let i=0;i<80&&!encerrado();i++)await sleep(100);
 ws?.close();
 if(!encerrado()){
  chrome.kill();
  process.exitCode=1;
  console.log('O navegador de teste não encerrou normalmente.');
 }
});
