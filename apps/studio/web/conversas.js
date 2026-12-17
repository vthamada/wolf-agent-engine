'use strict';

// A frase fica no campo da janela. Só uma operação reconhecida chega à Mesa.
const studioChat=(()=>{
 const catalog=()=>studioGroups.catalog();
 const tasks={analisar:'Analisar lote',integridade:'Verificar integridade',variacao:'Comparar valores'};
 const iconsFor={analisar:'box',integridade:'integridade',variacao:'variacao'};
 const aliases={
  analisar:['analisar','analise','analise o lote','analisar o lote','analisar lote','conferir lote'],
  integridade:['integridade','conferir integridade','verificar integridade','verifique a integridade','verificar a integridade do lote','conferir cadastro'],
  variacao:['variacao','comparar','compare os valores','comparar valores','verificar variacao','comparar os valores']
 };
 let current=null, thread=null, error='', origin=0, target='', cursor=0, pendingTask='';
 const isGroup=()=>current?.canal==='grupo';
 const people=()=>isGroup()?current.membros.map(id=>catalog().agentes.find(a=>a.id===id)):[current];
 const agent=id=>people().find(a=>a.id===id);
 const entry=seq=>thread?.recibos.find(r=>r.seq===seq);
 const balance=a=>Math.max(0,a.teto-a.gasto);
 const channels=()=>!catalog()?[]:[
  ...catalog().grupos.map(g=>({...g,canal:'grupo'})),
  ...catalog().agentes.map(a=>({...a,canal:'direto'}))
 ];
 const key=c=>c.canal+':'+c.id;
 const endpoint=()=>({canal:current.canal,id:current.id});
 function reset(){
  target='';origin=0;cursor=0;pendingTask='';
 }
 async function read(selection=sessionStorage.getItem('talkChannel')){
  liveChat.reset();
  const list=channels();
  reset();error='';thread=null;
  current=list.find(c=>key(c)===selection)||list[0];
  if(!current)return;
  sessionStorage.setItem('talkChannel',key(current));
  if(desktop){thread={versao:catalog().versao};return}
  try{
   const result=await post({acao:'conversa',...endpoint()});
   if(result.versao!==catalog().versao)throw Error();
   thread=result;
  }catch{error='Não foi possível carregar esta conversa. Atualize o projeto para conferir o estado.'}
 }
 async function open(selection,example=false){
  busy=true;document.body.classList.add('busy');clearTimeout(waiting);
  try{
   if(example)await post({acao:example==='mixed'?'equipe_mista':example==='live'?'equipe_livre':'exemplo',versao:catalog().versao});
   await studioGroups.load();
   await read(selection);
   go('talk');
  }catch(e){
   const hint=e instanceof TypeError?'Falha na conexão local. Atualize o projeto.':e.message;
   if($('modal').open)$('feedback').textContent=hint;else toast(hint);
  }finally{busy=false;document.body.classList.remove('busy')}
 }
 function badgeFor(c){
  return c.canal==='grupo'?`<span class="avatar teamIcon">${ic('groups',21)}</span>`:studioGroups.icon(c);
 }
 function directory(){
  const rows=channels();
  return ['grupo','direto'].map(type=>{
   const entries=rows.filter(c=>c.canal===type);
   if(!entries.length)return '';
   return `<h3>${type==='grupo'?'Grupos':'Agentes'}</h3>${entries.map(c=>`<button data-act="${type==='grupo'?'room':'direct'}:${esc(c.id)}"
    aria-current="${key(current)===key(c)}">${badgeFor(c)}<span><b>${esc(c.nome)}</b>
    <small>${type==='grupo'?c.membros.length+' participantes':liveChat.active()&&people().some(a=>a.id===c.id)?liveChat.label(c):desktop?esc(names[c.provedor]):esc(names[c.provedor])+' · '+balance(c)+' simulados'}</small></span></button>`).join('')}`;
  }).join('');
 }
 function emptyLibrary(){
  if(!catalog())return empty('Catálogo indisponível','Atualize o projeto antes de abrir uma conversa.')+btn('refresh','Atualizar','refresh','secondary');
  if(desktop)return `<div class="scroll"><section class="talkStart">
   <div class="talkBanner"><span>${logo}</span></div>
   <h1>Crie seu primeiro agente</h1>
   <p>Escolha uma assinatura, um servidor local ou uma API. Depois defina o papel do agente e o modelo que vai responder.</p>
   <div>${btn('go:connections','Configurar provedores','bolt','primary')}
    ${btn('editAgent','Criar agente','plus','secondary')}</div>
   <small>Você autoriza o envio das mensagens ao iniciar cada conversa.</small></section></div>`;
  return `<div class="scroll"><section class="talkStart">
   <div class="talkBanner"><span>${logo}</span></div>
   <h1>Com quem vamos trabalhar?</h1>
   <p>Reúna Claude Code, Codex e Antigravity em um grupo. Você também pode usar só o ChatGPT ou experimentar a simulação.</p>
   <div>${btn('mixedSample','Criar equipe multiprovedores','flow','primary')}
   ${btn('liveSample','Criar dupla para ChatGPT','chat','secondary') }
   ${btn('sample','Criar equipe de exemplo','groups','secondary') }
   ${btn('library','Configurar agentes','team','secondary')}</div>
   <small>Criar perfis não usa a assinatura. Você escolhe quando ativá-la.</small></section></div>`;
 }
 function receipt(r){
  const person=entry(r.origem);
  const request=(r.origem?'Delegar parecer de '+(person?esc(person.nome):'etapa anterior')+' · ':'')+tasks[r.tarefa];
  return `<section class="exchange" data-number="${r.seq}">
   <div class="question">${isGroup()&&!r.automatico?'<b>@'+esc(r.nome)+'</b> ':''}${request}</div>
   ${r.automatico?`<div class="routed">${ic('flow',15)} WOLF encaminhou para ${esc(r.nome)}</div>`:''}
   <div class="answer">${studioGroups.icon(r)}<div>
    <div class="author"><h3>${esc(r.nome)}</h3><small>${studioGroups.modelName(r)}</small><time>${clock(r.instante,true)}</time></div>
    <p>${esc(r.resumo)}</p>
    <div class="trace">${ic('done',15)} 1 turno simulado
    ${isGroup()?btn('delegate:'+r.seq,'Delegar','enter','delegate'):''}</div>
   </div></div></section>`;
 }
 function timeline(){
  if(!thread)return `<div class="talkIntro"><p role="alert">${esc(error)}</p>${btn('refresh','Atualizar','refresh','secondary')}</div>`;
  if(thread.recibos.length)return thread.recibos.map(receipt).join('');
  const explanatory=isGroup()?'Mencione um agente com @ ou deixe o WOLF escolher o primeiro participante disponível para a tarefa.':
   'Escolha uma análise do lote sintético. O agente usa a ferramenta e o saldo definidos no perfil.';
  return `<div class="talkIntro">${isGroup()?avatar('wolf'):badgeFor(current)}
   <h2>${isGroup()?'O que a equipe deve analisar?':'Converse com '+esc(current.nome)}</h2>
   <p>${explanatory}</p></div>`;
 }
 function composer(){
  const available=isGroup()?Object.keys(tasks):['analisar',studioGroups.required(current.modelo)];
  return `<div class="talkFoot">
   <div class="shortcuts">${available.map(t=>btn('task:'+t,tasks[t],iconsFor[t],'promptChip')).join('')}</div>
   <div class="composer">
    <div id="mentionList" hidden></div>
    <div id="replyTo"></div>
    <textarea id="draft" rows="2" maxlength="200" aria-label="Pedido de análise" aria-describedby="estimate" spellcheck="false"
     placeholder="${isGroup()?'Ex. @Atlas verificar integridade':'Escolha um pedido acima ou digite Analisar lote'}"></textarea>
    <div class="sendBar">${isGroup()?btn('mention','Mencionar','mention','mentionBtn'):''}
    <small id="estimate" role="status"></small><button data-act="sendTalk" id="sendTalk" aria-label="Enviar pedido" title="Enviar pedido" disabled>${ic('send',21)}</button></div>
   </div>
   <small class="talkNote">Simulação local · Somente os pedidos acima são reconhecidos. O histórico guarda recibos, sem o texto digitado.</small>
  </div>`;
 }
 function start(){
  const pending=catalog().uso.pendente;
  return `<div class="talkIntro">
   <h2>${pending?'Confira a tentativa pendente':isGroup()?'Como o grupo vai trabalhar?':'Converse com '+esc(current.nome)}</h2>
   <p>${pending?'Confira o consumo anterior antes de enviar outro pedido.':isGroup()?'Escolha os participantes, os modelos e o limite de turnos por envio.':'Confirme o modelo e o limite de turnos. O histórico pode ser consultado sem enviar novas mensagens.'}</p>
   <div class="talkStartActions">${btn('liveSetup',pending?'Conferir tentativa':'Modelos e limites','bolt','primary')}
    ${btn('liveHistory','Histórico local','history','secondary')}</div></div>`;
 }
 function content(){
  if(!current||!catalog())return emptyLibrary();
  return `<div class="talkRoom">
   <div class="thread">
    <div class="channelTitle">${badgeFor(current)}<div><h1>${esc(current.nome)}</h1>
    <small>${liveChat.active()?'Conversa livre':isGroup()?current.membros.length+' agentes · Coordenação WOLF':desktop?studioGroups.modelName(current):studioGroups.modelName(current)+' · Saldo '+balance(current)}</small></div>
    ${thread?`<button type="button" data-act="liveHistory" class="promptChip historySwitch" aria-label="Histórico local" title="Histórico local">${ic('history')}<span>Histórico local</span></button>`:''}
    ${thread?btn('liveSetup',liveChat.active()?'Limites':'Provedores','bolt','promptChip liveSwitch'):''}
    ${tool('channelList','Trocar conversa','list')}
    ${tool('participants',isGroup()?'Participantes e saldos':'Perfil e saldo','team')}</div>
    ${desktop?'<section id="channelNotices" aria-label="Avisos de rotinas" hidden></section>':''}
    <div id="messages" role="log" aria-label="Conversa"><div>${liveChat.active()?liveChat.timeline():desktop?start():timeline()}</div></div>
    ${liveChat.active()?liveChat.composer():thread&&!desktop?composer():''}
   </div>
   <aside class="talkDirectory" aria-label="Conversas"><h2>Conversas</h2>${directory()}
   <div class="directoryActions">${btn('library','Gerenciar agentes','team','link') }
    ${btn('go:groups','Gerenciar grupos','groups','link')}</div></aside>
  </div>`;
 }
 function showMembers(){
  dialog(isGroup()?'Participantes e saldos':'Perfil e saldo',`<div class="participants">${people().map(a=>`<div>
   ${studioGroups.icon(a)}<div><b>${esc(a.nome)}</b><small>${liveChat.active()?liveChat.label(a):desktop?studioGroups.modelName(a):studioGroups.modelName(a)+' · Saldo '+balance(a)}</small>
   <small>${a.permissoes.length?esc(a.permissoes.join(' · ')):'Sem permissões'}</small></div>
   ${tool('editAgent:'+a.id,'Editar agente','edit')}</div>`).join('')}</div>
   <p>O uso é acumulado entre grupos e rodadas. O envio e o recebimento são conferidos a cada delegação.</p>`);
 }
 function readDraft(){
  let text=$('draft').value.trim();
  let recipient=target;
  if(text.includes('@')){
   if(!isGroup()||!text.startsWith('@')||text.includes('@',1)||recipient)return {error:'Use uma única menção no início.'};
   const typed=text.slice(1);
   const matches=people().filter(a=>typed.slice(0,a.nome.length).toLowerCase()===a.nome.toLowerCase()
    &&/^[\s,:]/.test(typed.slice(a.nome.length)));
   if(matches.length!==1)return {error:'Selecione um agente da lista de menções.'};
   recipient=matches[0].id;
   text=typed.slice(matches[0].nome.length).replace(/^[\s,:]+/,'');
  }
  const phrase=norm(text).replace(/[.!?]+$/,'').replace(/\s+/g,' ').trim();
  const task=Object.keys(tasks).find(t=>aliases[t].includes(phrase));
  if(!task)return {error:phrase?'Escolha um dos pedidos disponíveis.':'Selecione uma análise.'};
  return {tarefa:task,destino:isGroup()?recipient:current.id};
 }
 function mentionMenu(){
  const menu=$('mentionList');
  const value=$('draft').value.trimStart();
  const query=norm(value.slice(1));
  const results=people().filter(a=>norm(a.nome).startsWith(query));
  menu.hidden=!isGroup()||Boolean(target)||!value.startsWith('@')||!results.length;
  if(menu.hidden){menu.replaceChildren();return}
  if(cursor>=results.length)cursor=0;
  menu.innerHTML=results.map((a,i)=>`<button data-act="pick:${a.id}" class="${i===cursor?'highlight':''}">${studioGroups.icon(a)}<b>${esc(a.nome)}</b><small>${studioGroups.modelName(a)}</small></button>`).join('');
  menu.querySelector('.highlight')?.scrollIntoView({block:'nearest'});
 }
 function updateDraft(){
  const r=entry(origin),a=agent(target);
  $('replyTo').innerHTML=(r?`<span>${ic('enter',15)} Parecer de ${esc(r.nome)} ${tool('cancelReply','Cancelar delegação','x')}</span>`:'')+
   (a?`<span>@${esc(a.nome)} ${tool('unpick','Remover menção','x')}</span>`:'');
  mentionMenu();
  const d=readDraft();
  const label=d.destino?agent(d.destino)?.nome:'Coordenador WOLF';
  $('estimate').textContent=d.error||label+' · 1 turno simulado';
  $('sendTalk').disabled=Boolean(d.error);
 }
 function setDraft(value){
  $('draft').value=value;
  cursor=0;updateDraft();$('draft').focus();
 }
 let pinned=true;
 window.addEventListener('resize',()=>{
  const log=$('messages');
  if(log&&pinned)log.scrollTop=log.scrollHeight;
 });
 let noticeTimer;
 async function updateNotices(container,selection){
  if(!container.isConnected||selection!==key(current))return;
  try{
   const result=await post({acao:'canal',...endpoint()},'/rotinas');
   if(!container.isConnected||selection!==key(current))return;
   const list=result.avisos;
   const body=list.map(a=>`<article><b>${esc(a.nome)}</b>
    <small>${esc(new Date(a.quando*1000).toLocaleString('pt-BR'))}</small>
    <p>${esc(a.resumo)}</p>
    ${a.equipe.map(m=>`<p><b>${esc(m.nome)}</b> · ${esc(m.modelo)}<br>${esc(m.texto)}</p>`).join('')}</article>`).join('');
   if(container._body!==body){
    const open=container.querySelector('details')?.open;
    container.innerHTML=list.length?`<details ${open?'open':''}><summary>${esc(list[0].nome)} · ${list.length} ${list.length===1?'aviso':'avisos'} de rotinas</summary>
     <small>Somente para consulta. Os avisos ficam fora da memória do chat.</small>
     ${body}</details>`:'';
    container._body=body;
   }
   container.hidden=!list.length;
  }catch{
   container.hidden=true;
   container.replaceChildren();
   delete container._body;
  }
  if(container.isConnected&&selection===key(current))noticeTimer=setTimeout(()=>updateNotices(container,selection),10000);
 }
 function bind(){
  clearTimeout(noticeTimer);
  if(desktop&&$('channelNotices'))updateNotices($('channelNotices'),key(current));
  const log=$('messages');
  if(!log)return;
  pinned=true;
  log.scrollTop=log.scrollHeight;
  log.onscroll=()=>{pinned=log.scrollHeight-log.scrollTop-log.clientHeight<4};
  if(liveChat.active()){liveChat.bind();return}
  const field=$('draft');
  if(!field)return;
  field.oninput=()=>{
   if(!field.value.trimStart().startsWith('@'))pendingTask='';
   cursor=0;updateDraft();
  };
  field.onkeydown=e=>{
   if(e.isComposing||busy)return;
   const menu=$('mentionList');
   if(!menu.hidden){
    if(e.key==='Escape'){e.preventDefault();setDraft(pendingTask);pendingTask='';return}
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
     e.preventDefault();const count=menu.children.length;
     cursor=(cursor+(e.key==='ArrowDown'?1:count-1))%count;
     mentionMenu();return;
    }
    if(e.key==='Enter'){e.preventDefault();menu.querySelector('.highlight')?.click();return}
   }
   if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();if(!e.repeat)$('sendTalk').click()}
  };
  updateDraft();
 }
 async function send(){
  const d=readDraft();
  if(d.error||busy||!thread)return;
  busy=true;document.body.classList.add('busy');
  $('draft').disabled=true;$('sendTalk').disabled=true;
  try{
   const receipt=await post({acao:'mensagem',...endpoint(),versao:thread.versao,origem:origin,...d});
   await studioGroups.load();
   if(catalog()?.versao!==receipt.versao)await read();
   else{
    current=channels().find(c=>key(c)===key(current));
    thread=receipt;
    reset();
   }
   render();
   $('draft')?.focus({preventScroll:true});
  }catch(e){
   const unknown=e instanceof TypeError;
   $('estimate').textContent=unknown?'Conexão interrompida. Atualize e confira o recibo antes de tentar de novo.':e.message;
   $('draft').disabled=false;
   if(!unknown)$('sendTalk').disabled=false;
  }finally{busy=false;document.body.classList.remove('busy')}
 }
 function action(k,v){
  if(k==='mixedSample'){confirmDialog('Criar o grupo Conselho?','Lia usa Claude Code, Caio usa Codex e Nina usa Antigravity. Os três podem começar ou delegar. A criação não consome turnos.','createMixed','Criar equipe');return true}
  if(k==='createMixed'){open(null,'mixed');return true}
  if(k==='liveSample'){confirmDialog('Criar Lia e Caio?','Lia coordena e Caio revisa. Os dois usam o perfil Codex. A assinatura só será consultada ao verificar a conexão.','createLive','Criar dupla');return true}
  if(k==='createLive'){open(null,'live');return true}
  if(liveChat.action(k,()=>({canal:endpoint(),nome:current.nome,membros:people(),versao:thread.versao}),v))return true;
  if(k==='go'&&v==='talk'){open();return true}
  switch(k){
   case 'room':open('grupo:'+v);break;
   case 'direct':open('direto:'+v);break;
   case 'sample':confirmDialog('Criar equipe de exemplo?','Atlas lê o lote e envia o parecer. Iris recebe e pode delegar para Orion. Cada agente começa com três turnos simulados. Criar a equipe não executa análises.','createSample','Criar equipe');break;
   case 'createSample':open(null,true);break;
   case 'channelList':dialog('Conversas',`<div class="talkDirectory">${directory()}
    <div class="directoryActions">${btn('library','Gerenciar agentes','team','link')}${btn('go:groups','Gerenciar grupos','groups','link')}</div></div>`);break;
   case 'participants':showMembers();break;
   case 'mention':pendingTask=tasks[readDraft().tarefa]||pendingTask;target='';setDraft('@');break;
   case 'pick':target=v;setDraft(pendingTask);pendingTask='';break;
   case 'unpick':target='';setDraft($('draft').value);break;
   case 'task':{
    if($('draft').value.trimStart().startsWith('@')){
     const text=$('draft').value.trimStart().slice(1);
     const choices=people().filter(a=>text.slice(0,a.nome.length).toLowerCase()===a.nome.toLowerCase()&&(!text.slice(a.nome.length)||/^[\s,:]/.test(text.slice(a.nome.length))));
     if(choices.length!==1){$('estimate').textContent='Selecione um agente da lista de menções.';break}
     target=choices[0].id;
    }
    pendingTask='';setDraft(tasks[v]);break;
   }
   case 'delegate':reset();origin=Number(v);setDraft('');break;
   case 'cancelReply':reset();setDraft('');break;
   case 'sendTalk':send();break;
   default:return false;
  }
  return true;
 }
 return {read,action,content,bind};
})();
