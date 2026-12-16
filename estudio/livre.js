'use strict';

// Os limites e a autorização só valem para o canal aberto nesta janela.
const liveChat=(()=>{
 const call=(acao,dados={})=>post({acao,...dados},'/assinatura');
 const catalog=()=>studioGroups.catalog();
 let channel=null, profiles={}, cap=0, turns=1, models=null, notices={}, exchanges=[], running=false, unlocked=false;
 let draft='', destination='', warning='', parallel=false, asynchronous=false;
 let selectedRound=null;
 const stages={plano:'Plano',parecer:'Parecer',preparacao:'Preparação da revisão',revisao:'Revisão',correcao:'Correção',final:'Resposta final'};
 const active=()=>unlocked;
 const group=()=>channel.canal.canal==='grupo';
 const find=id=>channel.membros.find(a=>a.id===id);
 const participants=()=>channel.membros.filter(a=>models?.[a.provedor]?.length);
 const providers=()=>[...new Set(channel.membros.map(a=>a.provedor))];
 let bindings={}, accounts={}, allowances={}, checkedAt=0;
 const provider=p=>p==='codex'?'Codex · ChatGPT':names[p];
 const usage=()=>catalog().uso;
 const left=a=>Math.max(0,(profiles[a.id]?.teto||0)-(usage().agentes[a.id]||0));
 const label=a=>profiles[a.id]?esc(names[a.provedor])+' · '+esc(profiles[a.id].modelo)+' · Saldo '+left(a):'Fora da seleção';
 function reset(){
  selectedRound=null;
  unlocked=false;channel=null;profiles={};cap=0;turns=1;models=null;notices={};exchanges=[];
  draft='';destination='';warning='';parallel=false;asynchronous=false;
 }
 function costs(){
  const c=catalog();
  if(!c?.uso)return '<p>Consumo das conversas indisponível.</p>';
  const u=c.uso;
  return `<section class="card"><h2>Conversas por provedor</h2>
   <p>${u.tentativas} tentativas · ${u.sem_medicao} sem medição · ${u.pendentes??(u.pendente?1:0)} ${u.pendentes===1?'pendente':'pendentes'}</p>
   <p>Tokens medidos · ${u.entrada.toLocaleString('pt-BR')} de entrada e ${u.saida.toLocaleString('pt-BR')} de saída. O provedor controla a franquia e a cobrança.</p>
   ${u.provedores?table(['Provedor','Turnos','Entrada','Saída','Sem medição'],Object.entries(u.provedores).map(([p,x])=>[esc(provider(p)),x.tentativas,x.entrada??'—',x.saida??'—',x.sem_medicao])):''}
   ${u.tentativas?table(['Agente','Turnos reais'],c.agentes.filter(a=>u.agentes[a.id]).map(a=>[esc(a.nome),u.agentes[a.id]])):''}
   ${u.pendente?btn('liveReview','Conferir tentativa','history','secondary'):''}</section>`;
 }
 function setup(info){
  if(!active())channel=info();
  if(usage().pendente){review();return}
  if(models){
   if(providers().some(p=>connections.paid(p)))perform(async()=>{
    const fresh=(await call('conexoes')).conexoes;
    for(const p of providers())if(connections.paid(p)){
     if(bindings[p]?.revisao!==fresh[p]?.revisao)throw Error('A conexão mudou. Atualize e confira os modelos.');
     bindings[p]=fresh[p];
    }
    settings();
   });else settings();
   return;
  }
  dialog('Conectar provedores',`<p>O WOLF vai consultar os modelos disponíveis para estes agentes.</p>
   <div class="liveProviders">${providers().map(p=>`<div><b>${esc(provider(p))}</b> · ${esc(connections.hint(p))}</div>`).join('')}</div>
   <p>Somente para uso individual. A verificação não envia a conversa. O WOLF salva os pedidos e as respostas neste dispositivo. Consulte ou apague a memória do canal em Histórico local.</p>
   <div class="buttons">${btn('go:connections','Configurar provedores','','secondary')}${btn('liveCheck','Verificar acesso','bolt','primary')}</div>`);
 }
 async function perform(task){
  busy=true;document.body.classList.add('busy');
  try{await task()}catch(e){
   const msg=e instanceof TypeError?'Conexão local interrompida. Atualize e confira o consumo.':e.message;
   if($('modal').open)$('feedback').textContent=msg;else toast(msg);
  }finally{busy=false;document.body.classList.remove('busy')}
 }
 // Um especialista pode voltar para corrigir. Mesmo assim, só há uma correção por envio.
 function plan(team,lead,prepare){
  if(team.length<3)return {error:'Selecione pelo menos três agentes para a coordenação paralela.'};
  const blocked=team.filter(a=>!a.permissoes.includes('enviar')||!a.permissoes.includes('receber'));
  if(blocked.length)return {error:'Habilite Enviar e Receber em Agentes para '+blocked.map(a=>a.nome).join(', ')+'.'};
  const leader=lead||team[0].id;
  if(!team.some(a=>a.id===leader))return {error:'Escolha um coordenador com modelo ativo.'};
  const turnsLeader=prepare?4:3;
  const steps=team.length+turnsLeader;
  const limits=team.map(a=>({agent:a,limit:(usage().agentes[a.id]||0)+(a.id===leader?turnsLeader:2)}));
  return {limits,steps,turnsLeader,total:usage().tentativas+steps};
 }
 function checkPlan(values,lead,total,max,prepare){
  const p=plan(participants().filter(a=>values[a.id]),lead,prepare);
  if(p.error)return p.error;
  if(total<p.total||max<p.steps)return 'Ajuste os limites para '+p.steps+' turnos por envio e teto total de pelo menos '+p.total+'.';
  const missing=p.limits.find(({agent,limit})=>values[agent.id].teto<limit);
  if(missing)return 'Confira o teto de '+missing.agent.nome+' em Limites. Mínimo de '+missing.limit+' turnos acumulados.';
 }
 function bindPlan(members){
  const toggle=$('liveParallel'), lead=$('liveLead'), suggest=$('liveSuggest');
  if(!toggle)return;
  const prepare=$('liveAsync');
  const selected=()=>members.filter(a=>$('model-'+a.id).value);
  function update(){
   $('livePlan').hidden=!toggle.checked;
   $('liveSequence').hidden=toggle.checked;
   const team=selected();
   const max=toggle.checked?team.length+(prepare.checked?4:3):members.length;
   $('liveTurns').max=max;
   if($('liveTurns').valueAsNumber>max)$('liveTurns').value=max;
   for(const opt of lead.options)opt.disabled=!!opt.value&&!team.some(a=>a.id===opt.value);
   const p=plan(team,lead.value,prepare.checked);
   suggest.disabled=!!p.error||p.total>1000;
   $('liveEstimate').textContent=p.error||(p.total>1000?'O teto de 1.000 turnos não cobre a rodada.':
    'Até '+p.steps+' turnos por envio. Reserve '+p.turnsLeader+' para '+(lead.value?find(lead.value):team[0]).nome+' e 2 para cada especialista. Só um deles poderá ser chamado novamente.');
  }
  for(const el of [toggle,lead,...members.map(a=>$('model-'+a.id))])el.onchange=update;
  prepare.onchange=()=>{$('liveConsent').checked=false;update()};
  suggest.onclick=()=>{
   const p=plan(selected(),lead.value,prepare.checked);
   if(p.error||p.total>1000)return;
   for(const {agent,limit} of p.limits)$('limit-'+agent.id).value=limit;
   $('liveCap').value=p.total;$('liveTurns').value=p.steps;
   $('liveConsent').checked=false;if($('liveConsentPaid'))$('liveConsentPaid').checked=false;$('feedback').textContent='';
  };
  update();
 }
 function consent(team,id){
  const api=[...new Set(team.filter(a=>connections.paid(a.provedor)).map(a=>names[a.provedor]))];
  const sub=team.some(a=>connections.subscription(a.provedor));
  return `<label class="consent"><input type="checkbox" id="${id}"><span>Autorizo os envios aos modelos selecionados dentro dos limites indicados.${sub?' Para assinaturas, conferi as franquias e uso contas individuais sem cobrança extra ou projeto Cloud.':''}</span></label>
  ${api.length?`<label class="consent"><input type="checkbox" id="${id}Paid"><span>Autorizo cobrança por uso em <b>${esc(api.join(', '))}</b>. Os tetos de chamadas e tokens de saída não limitam o valor em dinheiro.</span></label>`:''}`;
 }
 function authorized(id,team){
  return $(id)?.checked&&(!team.some(a=>connections.paid(a.provedor))||$(id+'Paid')?.checked);
 }
 function settings(){
  const u=usage(), members=participants();
  const current=active();
  const input=(id,value,max=1000)=>`<input type="number" min="1" max="${max}" id="${id}" required value="${value}">`;
  dialog('Modelos e limites',`<section id="liveSettings">
   <p>Selecione os agentes e defina os limites acumulados. Cada tentativa reserva um turno antes do envio, inclusive em caso de interrupção.</p>
   ${members.map(a=>`<div class="liveProfile">${studioGroups.icon(a)}<div><b>${esc(a.nome)}</b><small>${esc(names[a.provedor])} · Uso ${u.agentes[a.id]||0}</small></div>
    <label>Modelo<select id="model-${a.id}"><option value="">Desativado</option>${models[a.provedor].map((m,i)=>`<option ${(profiles[a.id]?.modelo===m||(!current&&(a.modelo_real?a.modelo_real===m:!i&&!connections.paid(a.provedor))))?'selected':''}>${esc(m)}</option>`).join('')}</select></label>
    <label>Teto${input('limit-'+a.id,profiles[a.id]?.teto||Math.min(1000,(u.agentes[a.id]||0)+1))}</label></div>`).join('')}
   ${Object.entries(notices).map(([p,msg])=>`<p class="liveBlocked"><b>${esc(provider(p))} indisponível.</b> ${esc(msg)}</p>`).join('')}
   ${group()&&members.length>=3?`<label class="consent"><input type="checkbox" id="liveParallel" ${parallel?'checked':''} aria-controls="livePlan">Coordenação paralela</label>
   <div id="livePlan" hidden>
    <small>Todos os agentes ativos recebem o pedido. Só quem coordena recebe todos os pareceres e pode pedir uma correção ao especialista escolhido antes da resposta final.</small>
    <label class="consent"><input type="checkbox" id="liveAsync" ${asynchronous?'checked':''}>Preparar a revisão enquanto a equipe responde (+1 turno do coordenador)</label>
    <div class="livePlanRow"><label>Coordenador<select id="liveLead"><option value="">Automático</option>
     ${members.map(a=>`<option value="${a.id}" ${a.id===destination?'selected':''}>${esc(a.nome)}</option>`).join('')}</select></label>
     <button type="button" id="liveSuggest" class="secondary">Preencher para uma rodada</button></div>
    <small id="liveEstimate" role="status"></small>
   </div>`:''}
   <div class="fields"><label>Teto total · Uso atual ${u.tentativas}${input('liveCap',cap||Math.min(1000,u.tentativas+members.length))}</label>
   <label>Turnos por envio${input('liveTurns',current?turns:Math.min(3,members.length),members.length)}</label></div>
   <small>${group()?'<span id="liveSequence">Escolha quem começa no campo da mensagem. A delegação compartilha seu pedido e o parecer anterior com o próximo provedor. </span>':''}Cada cliente pode receber o nome, o papel e o contexto recente de seu agente. ${models['claude-code']?'A disponibilidade do modelo Claude depende do plano.':''}</small>
   <div id="liveConfirm"></div>
   <div class="buttons">${btn('close','Voltar','','secondary')}${btn('liveApply',current?'Aplicar limites':'Ativar conversa livre','chat','primary')}</div></section>`);
  bindPlan(members);
  function confirmModels(){
   const selected=members.filter(a=>$('model-'+a.id).value);
   const details=[...new Set(selected.map(a=>a.provedor))].filter(p=>bindings[p]).map(p=>connections.summary(p,bindings[p]));
   const titulares=[...new Set(selected.map(a=>a.provedor))].filter(p=>accounts[p])
    .map(p=>`<small class="connectionSummary">${esc(names[p])} · Conta ${esc(accounts[p].slice(0,8))} · ${esc(connections.quota(p,Date.now()-checkedAt<300000?allowances[p]:null))}</small>`);
   $('liveConfirm').innerHTML=details.join('')+titulares.join('')+consent(selected,'liveConsent');
  }
  confirmModels();
  $('liveSettings').oninput=e=>{
   $('feedback').textContent='';
   if(!$('liveConfirm').contains(e.target))confirmModels();
  };
  $('liveSettings').onchange=e=>{if(e.target.tagName==='SELECT')confirmModels()};
 }
 function apply(){
  const values={}, total=$('liveCap').valueAsNumber, max=$('liveTurns').valueAsNumber;
  for(const el of $('liveSettings').querySelectorAll('input[type=number]'))if(!el.reportValidity())return;
  for(const a of participants()){
   const modelo=$('model-'+a.id).value;
   if(modelo)values[a.id]={modelo,teto:$('limit-'+a.id).valueAsNumber,provedor:a.provedor,confirmado:true,
    ...(connections.subscription(a.provedor)?(accounts[a.provedor]?{conta:accounts[a.provedor]}:{}):{revisao:bindings[a.provedor]?.revisao}),...(connections.paid(a.provedor)?{pago:true}:{})};
  }
  if(!Object.keys(values).length||!authorized('liveConsent',Object.values(values))){$('feedback').textContent='Escolha um modelo e confirme o uso dos provedores.';return}
  const coordinated=!!$('liveParallel')?.checked;
  const prepare=coordinated&&$('liveAsync').checked;
  const lead=coordinated?$('liveLead').value:destination;
  if(coordinated){
   const error=checkPlan(values,lead,total,max,prepare);
   if(error){$('feedback').textContent=error;return}
  }
  if(total<=usage().tentativas||!Object.keys(values).some(id=>values[id].teto>(usage().agentes[id]||0))){
   $('feedback').textContent='O teto precisa cobrir as tentativas anteriores e pelo menos um novo turno.';return;
  }
  perform(async()=>{
   if(!active())await readHistory();
   profiles=values;cap=total;turns=max;unlocked=true;warning='';
   parallel=coordinated;asynchronous=prepare;destination=profiles[lead]?lead:'';
   $('modal').close();render();$('freeDraft').focus();
  });
 }
 function review(){
  const d=usage().detalhe, count=usage().pendentes;
  const perfil=catalog().agentes.find(a=>a.id===d.agente);
  const detail=`${perfil?.nome||'Participante anterior'} · ${d.modelo} · ${clock(d.instante,true)}`;
  if(d.ativo){
   dialog('Resposta em andamento',`<p>${esc(detail)}</p><p>O cliente ainda está trabalhando. Aguarde e atualize a janela para consultar o histórico.</p>`);
   return;
  }
  if(d.reservada){
   const room=(d.canal==='grupo'?catalog().grupos:catalog().agentes).find(x=>x.id===d.alvo);
   const target=room?(d.canal==='grupo'?'room:':'direct:')+room.id:'go:talk';
   dialog('Reserva sem envio',`<p>${esc(detail)}</p>
    <p>Abra <b>${esc(room?.nome||'a conversa de origem')}</b> e selecione <b>Histórico local</b> para conferir se a tarefa pode ser retomada.</p>
    <p>Se encerrar esta reserva, você renuncia à retomada da tarefa. O turno continuará contabilizado.</p>
    <div class="buttons">${btn('liveAbandon','Encerrar reserva','','link')}${btn(target,'Abrir conversa','','primary')}</div>`);
   return;
  }
  if(d.local){
   dialog('Conferir parecer local',`<p>${esc(detail)}</p>
    <p>Verifique no servidor se o pedido terminou sem resposta. Uma nova tentativa local usa mais um turno. A anterior continua contabilizada. Nenhuma assinatura será acionada ao reservar.</p>
    <div class="buttons">${btn('liveResolve','Encerrar sem repetir','','secondary')}${btn('liveLocalRetry','Conferi a falha local','','primary')}</div>`);
   return;
  }
  confirmDialog(count>1?count+' tentativas pendentes':'Conferir tentativa sem resposta',`${detail}. Confira o consumo desta tentativa no cliente oficial. Ao confirmar, ela continua contando no teto, sem medição de tokens. O pedido não será repetido.`,'liveResolve','Conferi o consumo');
 }
 function attribution(responses,i){
  const r=responses[i];
  const source=r.etapa?r.origem:responses[i-1]?.agente;
  const name=r.origemNome||responses.find(x=>x.agente===source)?.nome||find(source)?.nome;
  return source?'Delegado por '+esc(name||'participante anterior')+' · ':'';
 }
 function receiptLabel(item,r,i){
  const final=item.estado==='concluida'&&i===item.respostas.length-1;
  return (final?'Resposta final confirmada':'Entrega parcial confirmada')+' · Recibo local '+r.recibo;
 }
 function events(item){
  const rows=item.respostas.map((r,i)=>{
   const tokens=r.entrada==null||r.saida==null?'Sem medição':r.entrada+' de entrada · '+r.saida+' de saída';
   return '<li><b>'+esc(receiptLabel(item,r,i))+'</b><br>'+esc(stages[r.etapa]||'Turno '+(i+1))+
    ' · '+esc(names[r.provedor])+' · '+esc(tokens)+'</li>';
  }).join('');
  return '<details class="liveEvents"><summary>Eventos da rodada '+esc(String(item.rodada))+
   '</summary><ol>'+rows+'</ol>'+(rows?'':'Nenhuma entrega confirmada.')+'</details>';
 }
 function exchange(item){
  return `<section class="exchange liveText"><div class="question">${esc(item.pergunta)}</div>
   ${item.respostas.map((r,i)=>`<div class="answer">${find(r.agente)?studioGroups.icon(find(r.agente)):avatar('team')}<div>
    <div class="author"><h3>${esc(r.nome||find(r.agente)?.nome||'Participante anterior')}</h3>${r.encaminhamento_recusado?'<small>Encaminhamento extra recusado</small>':''}${stages[r.etapa]?`<small class="liveStage" data-stage="${esc(r.etapa)}">${esc(stages[r.etapa])}</small>`:''}<small>${esc(names[r.provedor])} · ${esc(r.modelo)}</small></div>
    <small class="receiptLabel">${esc(receiptLabel(item,r,i))}</small>
    <p>${esc(r.texto)}</p><div class="trace">${ic('done',15)}${attribution(item.respostas,i)}${r.entrada==null?'Tokens não informados':r.entrada+' tokens de entrada · '+r.saida+' de saída'}</div>
   </div></div>`).join('')}</section>`;
 }
 async function readHistory(){
  const h=await call('historico_livre',channel.canal);
  if(h.versao!==catalog()?.versao||h.versao!==channel.versao)throw Error('O catálogo mudou. Atualize a janela antes de continuar.');
  exchanges=h.trocas;
 }
 const remaining=item=>'Até '+item.restantes+(item.restantes===1?' turno':' turnos');
 function record(item,open){
  const state=item.estado;
  const hint=state==='executando'?'O cliente ainda está trabalhando. Aguarde e atualize a janela para recuperar a resposta.':
   state==='incerta'?'Há uma tentativa sem resposta confirmada. Confira o consumo em Uso e custos. O WOLF não reenviará o pedido.':
   state==='bloqueada'?'A retomada exige conferência. Verifique as entregas, o consumo e os perfis antes de prosseguir.':
   state==='pausada'?remaining(item)+' para continuar a partir da última etapa salva.':'';
  return `<details class="liveRecord" data-state="${esc(state)}" ${open?'open':''}>
   <summary><span>${badge(state)}<small>${item.assincrona?'Consultas assíncronas':item.paralela?'Coordenação paralela':group()?'Grupo':'Individual'} · ${item.respostas.length} ${item.respostas.length===1?'resposta':'respostas'}</small></span>
    <b>${esc(item.pergunta)}</b></summary>
   ${hint?`<div class="liveRecordHint"><span>${esc(hint)}</span>${state==='pausada'?btn('liveResume:'+item.rodada,'Retomar','enter','primary'):''}</div>`:''}
   ${events(item)}${exchange(item)}</details>`;
 }
 function showHistory(message=''){
  selectedRound=null;
  const blocked=usage().pendente;
  dialog('Histórico local',`<section id="liveHistoryList">
   <b>${esc(channel.nome)}</b>
   <p>${exchanges.length?'Até 20 pedidos recentes, do mais novo ao mais antigo.':'Nenhum pedido salvo neste canal.'} Consultar o histórico não consome turnos.</p>
   ${message?`<p role="status" class="liveBlocked">${esc(message)}</p>`:''}
   ${[...exchanges].reverse().map((x,i)=>record(x,!i)).join('')}
   ${blocked?'<p>O histórico só pode ser apagado quando não houver tentativas pendentes.</p>':''}
   <div class="buttons">${exchanges.length&&!blocked?btn('liveErase','Apagar histórico','','link'):''}${btn('close','Fechar','','secondary')}</div>
  </section>`);
  $('modal').scrollTop=0;
 }
 function confirmResume(value){
  const item=exchanges.find(x=>x.rodada===Number(value)&&x.estado==='pausada');
  if(!item||channel.versao!==catalog()?.versao)return;
  selectedRound=item.rodada;
  dialog('Retomar tarefa?',`<section id="liveResumePanel">
   <p>${esc(channel.nome)} · ${esc(remaining(item))} nos provedores selecionados. Apenas as etapas que faltam serão executadas. As entregas confirmadas serão reutilizadas.</p>
   <div class="liveProviders">${item.participantes.map(a=>`<div><b>${esc(a.nome)}</b> · ${esc(provider(a.provedor))} · ${esc(a.modelo)}</div>`).join('')}</div>
   ${consent(item.participantes,'liveResumeConsent')}
   <div class="buttons">${btn('liveHistory','Voltar','','secondary')}${btn('liveContinue','Retomar tarefa','enter','primary')}</div>
  </section>`);
 }
 async function changeHistory(info,erase=false){
  if(!channel||channel.versao!==catalog()?.versao)throw Error('Atualize o catálogo antes de continuar.');
  const scope={...channel.canal,versao:channel.versao};
  let message='';
  if(!erase)allowances={};
  if(erase){
   if(usage().pendente||!$('liveErasePanel'))return;
   await call('apagar_livre',{...scope,confirmo:true});
   message='Histórico e memória deste canal apagados. Os débitos foram mantidos.';
  }else{
   const paused=exchanges.find(x=>x.rodada===selectedRound&&x.estado==='pausada');
   if(!paused||!authorized('liveResumeConsent',paused.participantes))throw Error('Confirme os modelos e o uso dos provedores.');
   const rodada=selectedRound;
   selectedRound=null;
   dialog('Retomando tarefa',`<div id="liveResumeProgress"><span id="resumeStatus" role="status"></span><button class="secondary" id="resumeStop">Parar</button><p id="resumeWarning" role="alert"></p></div>`);
   const finish=watch($('resumeStatus'),$('resumeStop'),$('resumeWarning'));
   try{
    const pago=paused.participantes.some(a=>connections.paid(a.provedor));
    const r=await call('retomar_livre',{...scope,rodada,autorizo:true,...(pago?{pago:true}:{})});
    message=r.aviso;
   }catch(e){
    message=e instanceof TypeError?'Conexão interrompida. Confira o histórico e o consumo antes de continuar.':e.message;
   }finally{finish();$('modal').close()}
  }
  await studioGroups.load();
  await studioChat.read();
  render();
  if(!catalog())throw Error('Atualize o catálogo e confira o histórico local.');
  channel=info();
  await readHistory();
  showHistory(message);
 }
 function timeline(){
  return exchanges.map(exchange).join('')||`<div class="talkIntro">${group()?avatar('wolf'):studioGroups.icon(channel.membros[0])}
   <h2>${group()?'O que a equipe deve resolver?':'Converse com '+esc(channel.membros[0].nome)}</h2>
   <p>${parallel?'Quem coordena distribui o trabalho entre os especialistas, revisa os pareceres e pode pedir uma correção antes de responder.':group()?'Escolha quem começa ou deixe a equipe coordenar a resposta. Cada agente participa uma vez por envio.':'Faça uma pergunta livre. O agente pode usar suas últimas quatro trocas neste canal.'}</p></div>`;
 }
 function composer(){
  const u=usage();
  return `<div class="talkFoot liveFoot"><div class="liveBar"><small>${asynchronous?'Consultas assíncronas · ':parallel?'Coordenação paralela · ':''}Saldo total · ${Math.max(0,cap-u.tentativas)} turnos</small>
   ${btn('liveOff','Sair da conversa livre','','link')}</div>
   <div class="composer">
    <textarea id="freeDraft" rows="3" maxlength="4000" placeholder="Escreva uma mensagem…" aria-label="Mensagem livre" autocomplete="off" spellcheck="false">${esc(draft)}</textarea>
    <div class="sendBar"><select id="who" aria-label="${parallel?'Quem coordena':'Quem começa'}">${group()?'<option value="">Automático</option>':''}
     ${participants().filter(a=>profiles[a.id]).map(a=>`<option value="${a.id}" ${a.id===destination?'selected':''}>${esc(a.nome)} · ${left(a)}</option>`).join('')}</select>
     <small id="liveStatus" role="status"></small>
     <button id="freeSend" aria-label="Enviar mensagem" data-act="liveSend" disabled>${ic('send',21)}</button>
     <button id="freeStop" class="secondary" hidden>Parar</button></div>
   </div><p role="alert" id="liveWarning">${esc(warning)}</p>
   <small class="talkNote">O texto vai ao provedor. A conversa e a memória dos agentes ficam salvas neste dispositivo.</small></div>`;
 }
 function request(){
  let destino=$('who').value, texto=$('freeDraft').value.trim();
  if(group()&&texto.startsWith('@')){
   const names=channel.membros.filter(a=>texto.slice(1,1+a.nome.length).toLowerCase()===a.nome.toLowerCase()
       &&/^[\s,:]/.test(texto.slice(1+a.nome.length)));
   if(names.length!==1||!profiles[names[0].id]||(destino&&destino!==names[0].id))return {erro:'Confira o destinatário.'};
   destino=names[0].id;texto=texto.slice(1+names[0].nome.length).replace(/^[\s,:]+/,'');
  }
  const u=usage();
  if(exchanges.some(x=>x.estado==='pausada'))return {erro:'Abra o Histórico local para retomar a tarefa pausada.'};
  if(u.pendente)return {erro:'Confira a tentativa pendente em Limites.'};
  if(parallel){
   const erro=checkPlan(profiles,destino,cap,turns,asynchronous);
   if(erro)return {erro};
   return {texto,destino,maximo:turns,...(asynchronous?{assincrona:true}:{})};
  }
  const eligible=participants().filter(a=>left(a)>0);
  if(u.tentativas>=cap||(destino?!left(find(destino)):!eligible.length))return {erro:'Sem saldo. Confira os limites.'};
  const maximo=Math.min(turns,cap-u.tentativas,eligible.length);
  return {texto,destino,maximo};
 }
 function bind(){
  const field=$('freeDraft');
  function sync(){
   draft=field.value;destination=$('who').value;
   const req=request();
   $('liveStatus').textContent=req.erro||(req.maximo===1?'1 turno':'Até '+req.maximo+' turnos');
   $('freeSend').disabled=!!req.erro||!req.texto;
  }
  sync();field.oninput=sync;$('who').onchange=sync;
  field.onkeydown=e=>{
   if(!e.isComposing&&!busy&&e.key==='Enter'&&!e.shiftKey){
    e.preventDefault();if(!e.repeat)$('freeSend').click();
   }
  };
 }
 function watch(status,stop,notice){
  running=true;notice.textContent='';status.textContent='Verificando acesso…';
  stop.onclick=()=>{
   stop.disabled=true;status.textContent='Interrompendo…';
   call('parar').catch(()=>{notice.textContent='Conexão perdida. Confira o consumo.'});
  };
  const progress=setInterval(async()=>{
   try{
    const {atual}=await call('andamento');
    if(running&&atual&&!stop.disabled){
     const agents=(atual.agentes||[atual.agente]).map(id=>find(id)?.nome||'Participante');
     const phase=atual.total?atual.confirmados+' de '+atual.total+' entregas · Aguardando':stages[atual.etapa]||'Turno '+atual.passo;
     status.textContent='Em andamento · '+phase+' · '+agents.join(', ');
    }
   }catch{}
  },1500);
  return ()=>{running=false;clearInterval(progress)};
 }
 async function send(){
  const req=request();
  if(busy||req.erro||!req.texto)return;
  busy=true;warning='';allowances={};
  $('freeDraft').disabled=true;$('who').disabled=true;$('freeSend').hidden=true;$('freeStop').hidden=false;
  const finish=watch($('liveStatus'),$('freeStop'),$('liveWarning'));
  try{
   const r=await call(parallel?'coordenar':'livre',{...channel.canal,...req,versao:channel.versao,teto:cap,perfis:profiles,autorizo:true});
   channel.versao=r.versao;draft='';warning=r.aviso;
  }catch(e){
   warning=e instanceof TypeError?'Conexão interrompida. Confira o consumo antes de reenviar.':e.message;
  }finally{
   finish();
   await studioGroups.load();
   // Uma falha depois da reserva pode deixar pareceres anteriores já confirmados.
   const pending=catalog()?.uso.pendente&&catalog().versao===channel.versao+1;
   if(pending)channel.versao=catalog().versao;
   try{await readHistory()}catch{
    const msg=warning||'Confira o histórico local antes de reenviar.';
    await studioChat.read();render();toast(msg);return;
   }finally{busy=false}
   render();$('freeDraft').focus({preventScroll:true});
  }
 }
 window.addEventListener('pagehide',()=>{
  if(running)post({acao:'sair'},'/assinatura',true).catch(()=>{});
 });
 document.addEventListener('cancel',e=>{
  if(running&&$('liveResumeProgress'))e.preventDefault();
 },true);
 document.addEventListener('close',e=>{
  if(e.target===$('modal')&&!e.target.open&&$('liveHistoryList'))e.target.replaceChildren();
 },true);
 function action(k,info,value){
  switch(k){
   case 'liveHistory':perform(async()=>{
    if(!active())channel=info();
    await readHistory();
    showHistory();
   });break;
   case 'liveResume':confirmResume(value);break;
   case 'liveContinue':perform(()=>changeHistory(info));break;
   case 'liveErase':
    if(!usage().pendente&&$('liveHistoryList'))dialog('Apagar histórico local?',`<section id="liveErasePanel">
     <p>Todos os pedidos, respostas e memórias do canal <b>${esc(channel.nome)}</b> serão apagados deste dispositivo. As tarefas pausadas não poderão ser retomadas. Os recibos e débitos serão mantidos.</p>
     <div class="buttons">${btn('liveHistory','Voltar','','secondary')}${btn('liveEraseConfirm','Apagar histórico','','primary')}</div></section>`);
    break;
   case 'liveEraseConfirm':perform(()=>changeHistory(info,true));break;
   case 'liveSetup':setup(info);break;
   case 'liveCheck':perform(async()=>{
    const r=await call('consultar_provedores',{provedores:providers()});
    if(!channel.membros.some(a=>r.modelos[a.provedor]?.length))throw Error(Object.values(r.avisos).join(' ')||'Não há agente disponível.');
    accounts=r.contas||{};allowances=r.franquias||{};checkedAt=Date.now();
    for(const a of channel.membros)if(accounts[a.provedor]&&a.conta!==accounts[a.provedor])
     throw Error(a.conta?'A assinatura de '+a.nome+' mudou. Entre na conta original ou edite o agente para confirmar a troca.':'Edite '+a.nome+' e use Ver modelos para vincular a assinatura antes do primeiro envio.');
    for(const a of channel.membros)if(connections.paid(a.provedor)&&r.modelos[a.provedor]?.length&&a.conexao_api!==r.conexoes?.[a.provedor]?.revisao)
     throw Error('Edite '+a.nome+' e confirme a conexão de API em Ver modelos.');
    models=r.modelos;notices=r.avisos;bindings=r.conexoes||{};
    if($('modal').open)settings();
   });break;
   case 'liveApply':apply();break;
   case 'liveOff':confirmDialog('Sair da conversa livre?','A autorização de envio termina aqui. A conversa e a memória continuam disponíveis no Histórico local.','liveClose','Sair');break;
   case 'liveClose':refresh();break;
   case 'liveSend':send();break;
   case 'liveReview':review();break;
   case 'liveAbandon':
    if(usage().detalhe?.reservada)confirmDialog('Renunciar à retomada?','A tarefa ficará bloqueada e o turno reservado continuará contando no teto. Nenhum pedido será enviado.','liveResolve','Renunciar à retomada');
    break;
   case 'liveLocalRetry':
    if(usage().detalhe?.local)confirmDialog('Reservar mais um turno local?','Autorizo uma tentativa adicional no mesmo modelo local. Para enviar, ainda preciso retomar a tarefa pelo Histórico local. Os demais participantes continuam com os limites anteriores.','liveRetryConfirmed','Reservar turno');
    break;
   case 'liveRetryConfirmed':perform(async()=>{
    const d=usage().detalhe;
    if(!d?.local||d.ativo)return;
    await call('repor_local',{pendente:usage().pendente,versao:catalog().versao,sem_resposta:true,autorizo:true});
    await studioGroups.load();
    $('modal').close();
    if(page==='talk')await studioChat.read();
    render();review();
   });break;
   case 'liveResolve':perform(async()=>{
    await call('baixar_livre',{pendente:usage().pendente});
    await studioGroups.load();
    if(page==='talk')await studioChat.read();
    $('modal').close();render();
    if(catalog()?.uso.pendente)review();
    else toast('Tentativa contabilizada sem medição.');
   });break;
   default:return false;
  }
  return true;
 }
 return {action,active,reset,timeline,composer,bind,costs,label};
})();

// As chaves só passam pelo formulário de configuração. O catálogo nunca as devolve.
const connections=(()=>{
 const categories={
  Assinaturas:['codex','claude-code','antigravity'],
  'Modelos locais':['ollama','lmstudio','llamacpp'],
  'APIs por uso':['openai-api','anthropic-api','gemini-api','compatible-api']
 };
 const paid=p=>categories['APIs por uso'].includes(p);
 const subscription=p=>categories.Assinaturas.includes(p);
 const hint=p=>({
  codex:'Entre com ChatGPT no Codex.',
  'claude-code':'Entre no Claude Code e confira se o uso extra está desativado.',
  antigravity:'Use a assinatura pessoal no Antigravity sem cobrança por projeto.',
  ollama:'Inicie o Ollama com um modelo local instalado.',
  lmstudio:'Carregue o modelo e ative o servidor local do LM Studio.',
  llamacpp:'Inicie o llama-server com um modelo GGUF.',
  'compatible-api':'Use a URL base HTTPS e uma chave do serviço compatível com OpenAI.'
 }[p]||'Configure uma chave de API e confira os preços do modelo.');
 const call=(acao,fields={})=>post({acao,...fields},'/assinatura');
 const quota=(p,values)=>{
  if(!values?.length)return 'Franquia não informada pelo cliente';
  const labels=p==='antigravity'?['5 horas','Semana']:['Janela 1','Janela 2'];
  return 'Franquia livre na consulta · '+values.map((n,i)=>labels[i]+' '+n+'%').join(' · ');
 };
 const periods={dia:'Dia',semana:'Semana',mes:'Mês'};
 const summary=(p,d)=>`<small class="connectionSummary"><b>${esc(names[p])}</b> · ${esc(d.url)} · Até ${esc(d.max_saida)} tokens de saída${paid(p)?` · ${esc(d.usados)} de ${esc(d.limite)} chamadas · ${esc(d.restantes)} disponíveis${Object.entries(d.periodos||{}).map(([k,v])=>` · ${esc(periods[k])} ${esc(d.uso_periodos[k])}/${esc(v)}`).join('')}`:''}</small>`;
 const options=value=>Object.entries(categories).map(([category,ids])=>`<optgroup label="${category}">${ids.map(p=>`<option value="${p}" ${p===value?'selected':''}>${esc(names[p])}</option>`).join('')}</optgroup>`).join('');
 const content=()=>`<div class="scroll"><div class="inner page library">
  <div class="libHead"><div><h1>Provedores</h1><p>Escolha uma conexão por agente. Você pode combinar as modalidades em um grupo.</p></div>${btn('editAgent','Novo agente','plus','primary')}</div>
  <div id="connections" aria-live="polite"><p>Carregando configurações…</p></div></div></div>`;
 let records={};
 function show(result){
  if(!$('connections'))return;
  records=result.conexoes;
  $('connections').innerHTML=Object.entries(categories).map(([title,ids])=>`<section><h2>${title}</h2>
   ${ids.map(p=>{
    const d=records[p], configurable=!subscription(p);
    const check=!paid(p)||d?.configurado;
    return `<div class="connection">
     <div><b>${esc(names[p])}</b><small>${esc(hint(p))}</small>
     ${d&&check?summary(p,d):d?'<small>Chave não configurada</small>':''}</div>
     <div>${check?btn('checkProvider:'+p,'Ver modelos','list','link'):''}
     ${configurable?btn('editProvider:'+p,d?.configurado?'Editar':'Configurar','gear','secondary'):''}</div>
    </div>`;
   }).join('')}</section>`).join('');
 }
 async function load(){
  const box=$('connections');
  try{
   const result=await call('conexoes');
   if(box===$('connections'))show(result);
  }catch{
   if(box=== $('connections'))box.innerHTML='<p role="alert">Configurações indisponíveis. Atualize para tentar novamente.</p>';
  }
 }
 async function models(p,onAccount){
  const r=await call('consultar_provedores',{provedores:[p]});
  if(!r.modelos[p]?.length)throw Error(r.avisos[p]||'Não há modelos disponíveis.');
  onAccount?.(r.contas?.[p],r.franquias?.[p],r.conexoes?.[p]);
  return r.modelos[p];
 }
 async function check(p){
  dialog(esc(names[p]),'<p id="modelList" role="status">Consultando modelos…</p>');
  const box=$('modelList');
  try{
   let balance='';
   const list=await models(p,(ref,values)=>{if(ref)balance='<small class="connectionSummary">'+esc(quota(p,values))+'</small>'});
   if(box.isConnected)box.innerHTML=`${balance}${list.length} modelos no catálogo. O acesso para gerar respostas depende do provedor.<ul>${list.map(m=>`<li>${esc(m)}</li>`).join('')}</ul>${btn('agentWith:'+p,'Criar agente','plus','primary')}`;
  }catch(e){box.textContent=e instanceof TypeError?'Conexão interrompida.':e.message}
 }
 async function save(acao,data){
  busy=true;document.body.classList.add('busy');
  try{
   const result=await call(acao,data);
   $('modal').close();show(result);
   toast(acao==='remover_conexao'?'Configuração removida.':'Configuração salva. Confira os modelos disponíveis.');
  }catch(e){
   const hint=e instanceof TypeError?'Conexão interrompida. Confira a configuração antes de repetir.':e.message;
   if($('modal').open)$('feedback').textContent=hint;else toast(hint);
  }finally{busy=false;document.body.classList.remove('busy')}
 }
 function edit(p){
  const d=records[p], api=paid(p), custom=p==='compatible-api';
  if(!d)return;
  dialog(esc(names[p]),`<form id="connectionForm" autocomplete="off">
   <p>${esc(hint(p))}</p>
   <label>URL base<input maxlength="500" type="url" name="url" required value="${esc(d.url)}" ${api&&!custom?'readonly':''} spellcheck="false"></label>
   ${api?`${custom?'<small>Confirme o domínio antes de salvar. A chave e suas mensagens serão enviadas a esse serviço. Trocar a URL exige outra chave.</small>':''}
    <label>Chave de API<input maxlength="2048" type="password" name="chave" autocomplete="new-password" ${d.configurado?'placeholder="Deixe em branco para manter a chave"':'required'}></label>
    <label>Teto de chamadas acumuladas · ${esc(d.usados)} usadas<input type="number" min="1" max="10000" name="limite" required value="${esc(d.limite||1)}"></label>
    <fieldset><legend>Limites de chamadas por período (UTC)</legend>
     <div class="fields">${Object.entries(periods).map(([k,label])=>`<label>${label}<input type="number" min="0" max="10000" name="${k}" placeholder="Sem limite" value="${esc(d.periodos?.[k]??'')}"></label>`).join('')}</div>
     <small>Vale o menor saldo. Zero bloqueia novos envios. Tentativas antigas sem data contam em todos os períodos. Confira o preço no provedor.</small>
    </fieldset>`:'<small>Use 127.0.0.1 com a porta do servidor neste computador. Confira se o modelo é executado localmente.</small>'}
   <label>Máximo de tokens de saída por chamada<input type="number" name="max_saida" min="128" max="8192" required value="${esc(d.max_saida)}"></label>
   <label>IDs de modelos permitidos (opcional)<input name="modelos" value="${esc(d.modelos.join(', '))}" spellcheck="false" placeholder="Separe os IDs com vírgulas"></label>
   <small>Deixe em branco para consultar o catálogo do provedor.</small>
   <div class="buttons">${d.revisao!=='padrao'?`<button type="button" class="link" data-act="removeProvider:${p}">Remover configuração</button>`:''}
    <button type="submit" class="primary">Salvar configuração</button></div></form>`);
  const form=$('connectionForm');
  form.elements.url.focus();
  form.elements.url.oninput=()=>{
   if(custom)form.elements.chave.required=!d.configurado||form.elements.url.value.trim()!==d.url;
  };
  form.onsubmit=e=>{
   e.preventDefault();
   if(busy)return;
   const f=form.elements;
   const payload={provedor:p,url:f.url.value.trim(),chave:f.chave?.value.trim()||'',
    modelos:f.modelos.value.split(',').map(m=>m.trim()).filter(Boolean),
    max_saida:f.max_saida.valueAsNumber,limite:api?f.limite.valueAsNumber:0};
   if(api){
    payload.periodos=Object.fromEntries(Object.keys(periods).filter(k=>f[k].value!=='').map(k=>[k,f[k].valueAsNumber]));
    f.chave.value='';
   }
   save('configurar_conexao',payload);
  };
 }
 document.getElementById('modal').addEventListener('close',()=>{
  const key=$('connectionForm')?.elements.chave;
  if(key&&!$('modal').open)key.value='';
 });
 function action(k,p){
  switch(k){
   case 'checkProvider':check(p);break;
   case 'editProvider':edit(p);break;
   case 'removeProvider':confirmDialog('Remover configuração?',names[p]+' voltará à configuração inicial. A remoção local não revoga chaves no provedor.','removeConfirmed:'+p,'Remover');break;
   case 'removeConfirmed':save('remover_conexao',{provedor:p});break;
   default:return false;
  }
  return true;
 }
 return {paid,subscription,hint,summary,quota,options,content,load,models,action};
})();
