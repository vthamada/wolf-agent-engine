'use strict';
const $=id=>document.getElementById(id);
const icons={
  talk:'M4 4h13v10H9l-5 4V4zm5 14h7l4 3V9',
  mention:'M16 12a4 4 0 11-8 0 4 4 0 018 0zm0-4v6c0 4 6 2 6-2a10 10 0 10-5 8',
  send:'M12 20V4m-7 7 7-7 7 7',
  groups:'M3 5h6v5H3zM15 14h6v5h-6zM3 14h6v5H3zM12 7h5a1 1 0 011 1v3M6 10v4M9 16h6',
  star:'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',
  edit:'M4 16L17 3l4 4-13 13-5 1zM14 6l4 4',
  flow:'M3 4h7v6H3zM14 14h7v6h-7zM6.5 10v4a3 3 0 0 0 3 3H14',
  panel:'M4 4h16a1 1 0 011 1v14a1 1 0 01-1 1H4a1 1 0 01-1-1V5a1 1 0 011-1M9 4v16',
  right:'M4 4h16a1 1 0 011 1v14a1 1 0 01-1 1H4a1 1 0 01-1-1V5a1 1 0 011-1M15 4v16',
  plus:'M12 5v14M5 12h14', search:'M18 10.5a7.5 7.5 0 11-15 0 7.5 7.5 0 1115 0M16 16l5 5',
  missions:'M4 3h6v8H3V4zM14 3h6l1 1v4h-7zM3 15h7v6H4l-1-1zM14 12h7v8l-1 1h-6z',
  team:'M14 8a4 4 0 11-8 0 4 4 0 018 0M2.8 20a7.2 6 0 0114.4 0M17 5a3.4 3.4 0 010 6.5M19 15q3 1 3 5',
  cost:'M4 20V10M10 20V4M16 20v-6M22 20H2',
  history:'M3 11a9 9 0 119 10 9 9 0 01-7-3M3 5v6h6M12 7v5l3.5 2',
  gear:'M9 5l1-2h4l1 2 2 1 2-.2 2 3.4-1 1.8v2l1 1.8-2 3.4-2-.2-2 1-1 2h-4l-1-2-2-1-2 .2-2-3.4L4 13v-2L3 9.2l2-3.4L7 6zM15.3 12a3.3 3.3 0 11-6.6 0 3.3 3.3 0 016.6 0',
  folder:'M2.5 7V6a2 2 0 012-2H10l2.5 3h7a2 2 0 012 2v9a2 2 0 01-2 2h-15a2 2 0 01-2-2z',
  next:'M9 6l6 6-6 6',down:'M6 9l6 6 6-6',x:'M6 6l12 12M6 18L18 6',menu:'M3 6h18M3 12h18M3 18h18',
  moon:'M20.5 14A9 9 0 1110 3.5a7.5 7.5 0 0010.5 10.5Z',
  sun:'M17 12a5 5 0 11-10 0 5 5 0 0110 0M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
  check:'M5 12l4.5 4.5L19 7',done:'M21 12a9 9 0 11-9-9 9 9 0 019 9M8 12l3 3 5-6',
  report:'M6 3h8l5 5v13H5V3zM14 3v6h5M9 13h6M9 17h4',
  clock:'M21 12a9 9 0 11-18 0 9 9 0 0118 0M12 7v5l3 2',
  activity:'M2 13h5l3-9 4 16 3-9h5',
  evidence:'M3 5h18v14H3zM3 10h18M3 14.5h18M10 10v9',
  integridade:'M12 2.5L20 6v5q0 7-8 10.5Q4 18 4 11V6zM8.8 11.5l2.4 2.4 4.4-4.5',
  variacao:'M3 17l6-6 4 4 8-9M15 6h6v6',
  enter:'M20 5v10H4m6-6l-6 6 6 6',arrow:'M4 12h16m-6-6l6 6-6 6',
  play:'M7 4.5l12 7.5-12 7.5z',refresh:'M20.5 11a8.5 8.5 0 10-1.2 5.4M20.5 4v7h-7',
  box:'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
  alert:'M12 3L2 20h20zM12 10v4m0 3v.1',bolt:'M14 2L4 14h7l-1 8 10-12h-7z',
  local:'M3 4h18v13H3zM9 21h6M12 17v4',swap:'M3 7h17l-4-4M21 17H4l4 4',
  target:'M21 12a9 9 0 11-9-9M17 12a5 5 0 11-5-5M12 12L21 3M17 3v4h4',
  chat:'M5 4h14a2 2 0 012 2v10a2 2 0 01-2 2H9l-5 3v-3a2 2 0 01-1-2V6a2 2 0 012-2z',
  out:'M10 4H4v16h6M9 12h13m-5-5l5 5-5 5', list:'M8 6h13M8 12h13M8 18h13M3 6h.5M3 12h.5M3 18h.5',
  dot:'M20 12a8 8 0 11-16 0 8 8 0 0116 0',book:'M4 19V5q0-2 3-2h13v18H7q-3 0-3-2t3-2h13M9 7h6',
};
const logo='<img class="logo" src="/wolf-minimalista-horizontal.png" alt="WOLF">';
function ic(n,s=18){return `<svg aria-hidden="true" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[n]}"/></svg>`}
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const btn=(a,label,icon='',cls='',end='')=>`<button class="${cls}" data-act="${esc(a)}">${icon?ic(icon):''}${esc(label)}${end?ic(end,16):''}</button>`;
const tool=(a,label,icon)=>`<button class="tool" title="${label}" aria-label="${label}" data-act="${a}">${ic(icon,19)}</button>`;
const desktop=document.documentElement.hasAttribute('data-desktop');
const names={ollama:'Ollama',lmstudio:'LM Studio',llamacpp:'llama.cpp','openai-api':'OpenAI API','anthropic-api':'Anthropic API','gemini-api':'Gemini API','compatible-api':'API compatível',integridade:'Integridade',variacao:'Variação',codex:'Codex','claude-code':'Claude Code',antigravity:'Antigravity'};
const states={autorizacao:'Aguardando autorização',pronta:'Pronta',espera:'Em espera',preparando:'Preparando',executando:'Em andamento',delegada:'Delegada',coletada:'Coletada',revisao:'Em revisão',incerta:'Requer atenção',aprovacao:'Aguardando aprovação',pausada:'Pausada',concluida:'Concluída',expirada:'Expirada',cancelada:'Cancelada',encerrada:'Encerrada',pendente:'Em andamento',bloqueada:'Bloqueada',confirmada:'Confirmada',conciliada:'Conciliada',invalida:'Inválida',known:'Conhecido',failed:'Falha',missing:'Ausente',rate_limited:'Limite de consultas',reserved:'Reservada'};
const actions={autorizar:'Autorizar leitura',avancar:'Um passo',processar:'Processar lote',pausar:'Pausar',retomar:'Retomar',transferir:'Transferir',aprovar:'Aprovar relatório',renovar:'Renovar',cancelar:'Cancelar missão',expirar:'Expirar',reconciliar:'Conferir recibo',reconciliar_cota:'Conciliar cota'};
icons.evolution='M12 21v-7C4 14 3 9 3 5c6 0 9 3 9 9 0-8 3-11 9-11 0 6-2 10-9 11M6 21h12';
icons.company='M3 21h18M5 21V4l10-2v19M15 9h4v12M9 7h2M9 11h2M9 15h2';
icons.connections=icons.bolt;
icons.routines=icons.clock;
icons.computer='M3 4h18v12H3zM8 20h8M12 16v4';
const pages=desktop?{talk:'Conversas',routines:'Rotinas',computer:'Computador',team:'Agentes',groups:'Grupos',connections:'Provedores',cost:'Uso e custos'}:{connections:'Provedores',talk:'Conversas',missions:'Missões',team:'Agentes',groups:'Grupos',evolution:'WOLF Evolution',cost:'Uso e custos',history:'Histórico',company:'Empresa'};
const agents=['integridade','variacao'];
const fontes={nenhuma:'Leitura simples',transitoria:'Falha transitória',permanente:'Falha persistente'};
const titulo=c=>!c?'Conferência de lote':({'revisao-de-cadastro':'Revisão de cadastro','falha-persistente':'Falha persistente'}[c]||c.replaceAll('-',' ').replace(/^./,m=>m.toUpperCase()));
const norm=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const clock=(t,date=false)=>new Date(t*1000).toLocaleString('pt-BR',{hour:'2-digit',minute:'2-digit',...(date?{day:'2-digit',month:'short'}:{})});
const badge=(k,txt)=>`<span class="badge ${esc(k)}"><i></i>${esc(txt||states[k]||k)}</span>`;
const avatar=a=>`<span class="avatar ${a}">${a==='wolf'?'<img class="logo" src="/wolf.png" alt="">':ic(a,21)}</span>`;
const table=(cols,rows)=>`<div class="table"><table><thead><tr>${cols.map(c=>'<th>'+esc(c)+'</th>').join('')}</tr></thead><tbody>${rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
const empty=(title,txt)=>`<div class="empty">${ic('report',28)}<h3>${title}</h3><p>${txt}</p></div>`;
const auth=/^#[\w-]{43}$/.test(location.hash)?location.hash.slice(1):sessionStorage.getItem('wolf');
if(auth) sessionStorage.setItem('wolf',auth);
history.replaceState(null,'',location.pathname);
let data, page=desktop?'talk':'focus', code='', tab='activity', busy=false, waiting, toastTimer;
const saved=sessionStorage.getItem('mission')||'';
if(/^[a-z0-9][a-z0-9-]{0,31}$/.test(saved))code=saved;
const section=sessionStorage.getItem('section');
if(['evidence','history'].includes(section)||(!code&&section==='flow'))tab=section;
const screenName=sessionStorage.getItem('page');
if(Object.hasOwn(pages,screenName)){page=screenName;code=''}
let dark=sessionStorage.getItem('theme')==='dark';
function toast(msg){clearTimeout(toastTimer);$('notice').textContent=msg;$('notice').hidden=false;toastTimer=setTimeout(()=>$('notice').hidden=true,4400)}
async function post(body,path='/mesa',keepalive=false){
  let r,obj;
  try{
   r=await fetch(path,{keepalive,method:'POST',headers:{'Content-Type':'application/json','X-Wolf':auth},body:JSON.stringify(body)});
   if(r.status===403||r.status===410)throw Error('Sessão encerrada. Reabra o WOLF.');
   obj=await r.json();
  }catch(e){
   if(body.acao!=='encerrar'){
    $('estadoConexao').textContent=(r?.status===403||r?.status===410)?e.message:'Conexão interrompida. O resultado pode estar pendente. Confira o histórico antes de repetir qualquer ação.';
    const banner=$('conexao');
    if($('modal').open)$('modal').prepend(banner);
    banner.hidden=false;
   }
   throw e;
  }
  if(!r.ok)throw Error(obj?.erro||'Confira os dados e tente novamente.');return obj;
}
$('modal').addEventListener('close',()=>{
 const banner=$('conexao');
 if(banner&&!$('modal').open&&$('modal').contains(banner))document.body.append(banner);
},true);
$('reconectar').onclick=async()=>{
 const b=$('reconectar');b.disabled=true;
 try{
  await post({acao:'presenca'});
  $('conexao').hidden=true;
  const msg='Conexão restabelecida. Nenhuma ação foi reenviada. Confira o histórico.';
  if($('modal').open){$('feedback').textContent=msg;$('modal').querySelector('[data-act="close"]')?.focus()}
  else {toast(msg);($('labBody')?.querySelector('[data-act="lab:atualizar"]')||$('conteudo')).focus()}
 }catch{b.disabled=false;b.focus()}finally{b.disabled=false}
};
async function update(payload={acao:'estado'},next=null,msg=''){
 if(busy)return;
 busy=true;document.body.classList.add('busy');clearTimeout(waiting);
 try{
  const result=desktop?{}:await post(payload);
  if(payload.acao==='estado')await studioGroups.load();
  if(page==='talk'&&!next)await studioChat.read();
  data=result;
  if(next)Object.assign(view,next);
  if($('modal').open)$('modal').close();
  render();if(msg)toast(msg);
 }catch(err){
  const hint=err instanceof TypeError?'Conexão local interrompida. Reabra o Estúdio e confira o histórico.':err.message;
  if(!data){code='';page=desktop?'talk':'focus';tab='activity';$('conteudo').innerHTML=empty('Não foi possível abrir o projeto',esc(hint))+btn('refresh','Tentar novamente','refresh')}
  else if($('modal').open)$('feedback').textContent=hint;else toast(hint);
 }finally{busy=false;document.body.classList.remove('busy')}
}
const view={set page(x){page=x}, set tab(x){tab=x},set code(x){code=x}};
const refresh=()=>update(code&&page==='focus'?{acao:'estado',codigo:code}:{acao:'estado'});
function openMission(c){
 if(c)return update({acao:'estado',codigo:c},{page:'focus',code:c,tab:'activity'});
 go('focus');
}
function go(name){$('modal').close();page=name;code='';tab='activity';render()}
function nav(){
 const keepTheme=$('head').contains(document.activeElement)&&document.activeElement.dataset.act==='theme';
 if(desktop){
  $('side').innerHTML=`<div class="brand"><button class="home" data-act="go:talk" aria-label="WOLF · Abrir conversas">${logo}</button>${tool('sidebar','Recolher navegação','panel')}</div>
   ${btn('editAgent','Novo agente','plus','new')}
   <nav><button data-act="search">${ic('search')}Buscar<kbd>Ctrl K</kbd></button>
    ${Object.entries(pages).map(([k,v])=>btn('go:'+k,v,k,page===k?'active':'')).join('')}</nav>
   <footer>${btn('settings','Preferências','gear')}${btn('exit','Encerrar WOLF','out')}</footer>`;
  $('head').innerHTML=`<div class="bread">${tool('sidebar','Abrir navegação','menu')}<b>${pages[page]}</b></div>
   <div class="tools"><span class="local"><i></i>WOLF Desktop</span>${tool('refresh','Atualizar','refresh')}${tool('theme',dark?'Tema claro':'Tema escuro',dark?'sun':'moon')}</div>`;
 }else{
 const recent=[{codigo:'',estado:data.dialogo.estado},...data.missoes];
 $('side').innerHTML=`<div class="brand"><button class="home" data-act="go:missions" aria-label="WOLF · Abrir missões">${logo}</button>${tool('sidebar','Recolher navegação','panel')}</div>
 ${page==='company'?btn('go:missions','Voltar ao piloto','arrow','new'):btn('new','Nova missão','plus','new')}
 <nav><button data-act="search">${ic('search')}Buscar<kbd>Ctrl K</kbd></button>
 ${Object.entries(pages).map(([k,v])=>btn('go:'+k,v,k,page===k?'active':'')).join('')}</nav>
 ${page==='company'?'<section class="emp-note"><strong>Acesso por projeto</strong>Ao voltar ao piloto individual, você sai da sessão empresarial.</section>':`<section class="recent"><div class="eyebrow">Missões recentes</div>
 ${recent.slice(0,12).map(m=>`<button class="${page==='focus'&&m.codigo===code?'current':''}" data-act="mission:${esc(m.codigo)}">${ic(m.estado==='concluida'?'done':'chat',16)}<span>${esc(titulo(m.codigo))}</span></button>`).join('')}</section>`}
 <footer>${btn('settings','Preferências','gear')}${page==='company'?btn('exit','Encerrar Estúdio','out'):`<div class="workspace"><span>PL</span><div><b>Projeto piloto</b><small>Ambiente local</small></div>${tool('about','Sobre o projeto','book')}</div>`}</footer>`;
 $('head').innerHTML=`<div class="bread">${tool('sidebar','Abrir navegação','menu')}
 <button class="tool home" data-act="go:missions" aria-label="WOLF · Abrir missões"><img class="logo" src="/wolf.png" alt=""></button>
 ${page==='company'?ic('company',17):ic('folder',17)+'<button data-act="go:missions">Projeto piloto</button>'+ic('next',14)}<b>${page==='focus'?esc(titulo(code)):pages[page]}</b></div>
 <div class="tools"><span class="local"><i></i>${page==='company'?'Acesso protegido':page==='talk'&&liveChat.active()?'Conversa livre':page==='connections'?'Configuração':'Simulação local'}</span>${tool('refresh','Atualizar','refresh')}${tool('theme',dark?'Tema claro':'Tema escuro',dark?'sun':'moon')}${page==='focus'?tool('context','Mostrar ou ocultar detalhes','right'):''}</div>`;
 }
 $('side').querySelector('nav .active,.recent .current')?.setAttribute('aria-current','page');
 navState();
 if(keepTheme)$('head').querySelector('[data-act="theme"]')?.focus({preventScroll:true});
}
function navState(){
 for(const [key,id] of [['sidebar','side'],['context','context']]){
  const toggle=$('head').querySelector('[data-act="'+key+'"]');
  if(!toggle)continue;
  toggle.setAttribute('aria-controls',id);
  toggle.setAttribute('aria-expanded',String($(id).getClientRects().length>0&&!$(id).inert));
 }
}
const provider=a=>names[data.painel.perfis[a].provedor];
const row=(a,t,body,time='',label='')=>`<article>${avatar(a)}<div class="message"><div class="author"><h3>${t}</h3>${label?'<small>'+esc(label)+'</small>':''}<time>${time}</time></div>${body}</div></article>`;
function context(d){
 const n=code?d.resultados.length:Object.values(d.passos).filter(confirmed).length,total=code?d.total:2,pct=Math.round(100*n/total);
 const p=data.painel;
 const ongoing=d.estado==='pendente'&&d.proximo;
 $('context').innerHTML=`<div class="contextHead"><h2>Detalhes da missão</h2>${tool('context','Fechar detalhes','x')}</div>
 <section><div class="pair"><b>Progresso</b><strong>${pct}%</strong></div><progress max="100" value="${pct}" aria-label="Progresso da missão"></progress><p>${n} de ${total} ${code?'itens confirmados':'etapas concluídas'}</p></section>
 ${code?`<section><h3>Configuração</h3><div class="pair">Cenário<b>${fontes[d.fonte]}</b></div><div class="pair">Prioridade<b>${['','Alta','Normal','Baixa'][d.prioridade]}</b></div><div class="pair">Leituras<b>${d.leituras}</b></div></section>`:
 `<section><div class="pair"><h3>Agentes</h3>${tool('pilot','Configurar agentes','gear')}</div>
 ${agents.map(a=>`<div class="persona">${avatar(a)}<div><b>${names[a]}</b><small>${provider(a)}</small></div><span class="${confirmed(d.passos[a])?'green':ongoing===a?'orange':''}" title="${confirmed(d.passos[a])?'Concluída':ongoing===a?'Próxima etapa':'Em espera'}">${ic(confirmed(d.passos[a])?'done':ongoing===a?'clock':'dot',17)}</span></div>`).join('')}</section>`}
 <section><h3>Consumo da equipe piloto</h3>
 <div class="pair">Turnos simulados<b>${agents.reduce((s,a)=>s+p.perfis[a].gasto,0)}</b></div>
 <div class="pair">Turnos reais<b>${p.externo.gasto}</b></div>
 ${btn('go:cost','Ver uso e custos','','link','arrow')}</section>
 <section><h3>Ambiente</h3><div class="pair">Origem<b>Dados sintéticos</b></div><div class="pair">Chamadas externas<b>Bloqueadas</b></div></section>`;
}
function evidence(d){
 if(code)return d.resultados.length?table(['Item','Qualidade','Valor'],d.resultados.map(r=>[esc(r.item),badge(r.quality),r.value===null?'—':esc(r.value)])):empty('Nenhum item confirmado','Os resultados aparecem aqui após a leitura.');
 const a=confirmed(d.passos.integridade)&&d.passos.integridade.parecer;
 const b=confirmed(d.passos.variacao)&&d.passos.variacao.parecer;
 function comparison(ref){
  const response=b&&b.respostas.find(r=>r.ref===ref);
  if(response)return badge(response.motivo==='sem_alerta'?'known':'alerta',responseLabel(response.motivo));
  if(d.estado==='bloqueada'||b)return badge('incerta','Conferir recibo');
  return badge('pendente','Aguardando comparação');
 }
 if(!a)return empty('Aguardando Integridade','A conferência ainda não produziu um parecer.');
 return `<h2>Qualidade do lote</h2>${table(['Indicador','Itens'],[['Valores conhecidos',a.conhecidos],['Zeros entre os conhecidos',a.zeros],['Ausentes',a.achados.filter(x=>x.motivo==='ausente').length]])}
 <h2>Referências</h2>${table(['Referência','Resultado'],[...a.achados.map(x=>[esc(x.ref),badge('missing','Ausente')]),...a.pedidos.map(x=>[esc(x),comparison(x)])])}
 <h2>Leituras por cenário</h2>${table(['Cenário sintético','Consultas'],a.leituras.map((n,i)=>[['Base sem falha','Falha permanente','Falha transitória'][i],n]))}`;
}
function activity(d){
 if(code){
  let out=row('wolf','WOLF',`<p>${fontes[d.fonte]} com ${d.total} itens sintéticos. ${d.estado==='autorizacao'?'A leitura depende da sua autorização.':'A execução e os resultados ficam salvos neste projeto.'}</p>`);
  if(d.resultados.length)out+=row('integridade','Coleta local',`<p>${d.resultados.length} de ${d.total} itens confirmados em ${d.leituras} leituras.</p>${btn('tab:evidence','Ver resultados','evidence','subtle','next')}`);
  if(d.estado==='espera')out+=row('wolf','WOLF',d.proximo>d.relogio?
   '<p>A fonte simulada pediu uma pausa. A leitura pode continuar a partir de '+clock(d.proximo,true)+'.</p>':
   '<p>O prazo de espera terminou. Você já pode continuar a leitura.</p>');
  if(d.estado==='aprovacao')out+=row('wolf','WOLF','<p>Confira os resultados antes de aprovar o relatório.</p>');
  if(d.estado==='concluida')out+=row('wolf','WOLF',`<p>Relatório aprovado. ${d.propostas.length} itens sugeridos para conferência.</p>`);
  return out;
 }
 const i=d.passos.integridade,v=d.passos.variacao,a=confirmed(i)&&i.parecer,b=confirmed(v)&&v.parecer;
 let out=row('wolf','WOLF','<p>Vou conferir a qualidade dos <b>10 itens</b> do lote e encaminhar os valores recuperados para comparação.</p>','','Coordenador');
 if(a)out+=row('integridade','Integridade',`<p>Encontrei <b>${a.conhecidos} valores conhecidos</b>, incluindo ${a.zeros} zeros. O item <code>${esc(a.achados[0]?.ref)}</code> continua sem valor.</p>
 <p>O item <code>${esc(a.pedidos[0])}</code> voltou a ter valor após uma falha na leitura. Encaminhei o item para Variação.</p>
 <button class="file" data-act="tab:evidence"><span>${ic('report',21)}</span><div><b>Parecer de integridade</b><small>10 itens analisados · 3 cenários</small></div>${ic('next',16)}</button>`,clock(i.recibo.instante),provider('integridade'));
 if(b)out+=row('variacao','Variação',`<p>Comparei os valores recuperados com a última base conhecida.</p><p>${outcome(d,'variacao')}</p>`,clock(v.recibo.instante),provider('variacao'));
 if(d.estado==='bloqueada')out+=row('wolf','WOLF','<p>Uma etapa ficou sem parecer confirmado. Consulte o histórico para conferir o débito.</p>');
 return out;
}
function bottom(d){
 let top='',desc='',opts='';
 if(!code){
  const a=d.proximo;
  if(a){
   const ok=readyForRound(d);
   top=a==='variacao'?'Comparar valor recuperado':'Conferir integridade do lote';
   desc=ok?'1 turno simulado · '+provider(a):'Confira os saldos e as reservas da equipe.';
   opts=ok?btn('step:'+a,'Executar '+names[a],'play','primary'):btn('pilot','Ver agentes','team','primary');
  }else if(d.estado==='bloqueada'){
   top='Conferência necessária';desc='Falta um parecer confirmado.';opts=btn('go:history','Ver histórico','history','primary');
  }else{
   top='Conferência concluída';desc='Os pareceres estão salvos no projeto.';opts=btn('again','Nova rodada','plus','primary');
  }
 }else{
  const list=[...d.acoes];
  if(list.includes('avancar'))list.unshift('processar');
  const first=list.shift();
  top=states[d.estado]||d.estado;
  desc=first==='autorizar'?'Permitir a leitura dos itens sintéticos.':first==='processar'?'Executar até a próxima espera ou decisão.':d.estado==='espera'?'Aguardando liberação da fonte.':'O progresso está salvo no projeto.';
  if(first)opts=btn('act:'+first,actions[first],'','primary','arrow');
  else if(d.estado==='concluida')opts=btn('tab:evidence','Ver resultados','report','primary');
  if(list.length)opts=btn('options','Outras ações','','secondary','down')+opts;
 }
 return `<div class="bottom"><div><b>${esc(top)}</b><small>${desc}</small></div><div class="buttons">${opts}</div></div>`;
}
function confirmed(step){
 return step?.recibo.estado==='confirmada'&&Boolean(step.parecer);
}
function responseLabel(motivo){
 const labels={sem_alerta:'Sem alerta',alta:'Alta',queda:'Queda',acima_padrao:'Acima do padrão',
  abaixo_padrao:'Abaixo do padrão',mudou_sinal:'Mudança de sinal',deixou_zero:'Saiu de zero'};
 return labels[motivo]||'Requer conferência';
}
function outcome(d,a){
 const step=d.passos[a];
 if(!step){
  if(d.estado==='arquivada')return 'Etapa não executada antes do arquivamento.';
  if(d.estado==='bloqueada')return 'Aguardando a conferência do recibo anterior.';
  if(a==='integridade')return 'Conferir os dez itens em três cenários e identificar valores recuperados.';
  const requests=d.passos.integridade?.parecer?.pedidos;
  return requests?.length?'Comparar '+requests.map(esc).join(', ')+' com a última base conhecida.':'Aguardando o parecer de Integridade.';
 }
 if(!confirmed(step))return 'O recibo precisa de conferência. Nenhum parecer confirmado.';
 const p=step.parecer;
 if(a==='integridade')return esc(p.conhecidos)+' valores conhecidos, incluindo '+esc(p.zeros)+' zeros. '+
  (p.pedidos.length?'Encaminhei para Variação o item '+p.pedidos.map(esc).join(', ')+'.':'Nenhuma comparação solicitada.');
 return p.respostas.map(r=>esc(r.ref)+' · '+esc(responseLabel(r.motivo))).join(', ')||'Nenhuma resposta registrada.';
}
function readyForRound(d){
 return agents.filter(a=>!d.passos[a]).every(a=>{
  const p=data.painel.perfis[a];
  return p.saldo>0&&!p.reservado&&!p.externo.reservado;
 });
}
function stageBadge(d,a){
 const step=d.passos[a];
 if(confirmed(step))return badge('confirmada','Concluída');
 if(step)return badge('incerta','Conferir recibo');
 if(d.proximo===a)return readyForRound(d)?badge('pendente','Próxima etapa'):badge('bloqueada','Ver limites');
 return badge('idle','Em espera');
}
function flow(d){
 const first=confirmed(d.passos.integridade);
 const last=confirmed(d.passos.variacao);
 const refs=first?d.passos.integridade.parecer.pedidos:[];
 const node=a=>{
  const step=d.passos[a],p=data.painel.perfis[a];
  return `<button class="node ${d.proximo===a?'upcoming':''}" data-act="inspect:${a}">
   <span class="persona">${avatar(a)}<span><b>${names[a]}</b><small>${provider(a)}</small></span>${ic('next',15)}</span>
   <span class="nodeState">${stageBadge(d,a)}<small>${step?clock(step.recibo.instante):'Saldo '+p.saldo}</small></span>
  </button>`;
 };
 return `<section class="workflow" aria-label="Cooperação entre agentes">
  <div class="pair flowHead"><h2>Rodada ${d.revisao}</h2><small>Simulação local</small></div>
  <div class="diagram">
   ${node('integridade')}<div class="connector ${first?'sent':''}" aria-hidden="true">${ic('arrow',20)}</div>${node('variacao')}
  </div>
  <div class="delivery">${ic(first?'report':'clock',19)}
   <div><h3>${last?'Comparação concluída':first?'Pedido de comparação':'Conferência do lote'}</h3>
   <p>${last?outcome(d,'variacao'):first&&refs.length?'Integridade encaminhou <code>'+refs.map(esc).join(', ')+'</code> para Variação.':outcome(d,'integridade')}</p></div>
   ${first?btn('tab:evidence','Ver evidências','','link','next'):''}
  </div>
 </section>`;
}
function stageDetail(d,a,archived){
 const step=d.passos[a],r=step?.recibo;
 const profile=r?names[r.provedor]:archived?'Sem recibo':provider(a);
 return `<section class="stage"><div class="persona">${avatar(a)}<div><h3>${names[a]}</h3><small>${esc(profile)}${r?' · '+clock(r.instante,true):''}</small></div></div>
  <p>${outcome(d,a)}</p>
  ${r?badge(r.estado):''}</section>`;
}
function inspectAgent(a){
 const d=data.dialogo,p=data.painel.perfis[a];
 dialog('Etapa da rodada '+d.revisao,stageDetail(d,a,false)+
  `<p>${p.gasto} usados · ${p.reservado} reservados · ${p.saldo} disponíveis</p>`+
  btn('pilot','Configurar agentes','gear','secondary'));
}
async function review(revisao){
 busy=true;document.body.classList.add('busy');
 try{
  const d=await post({acao:'rodada',revisao});
  dialog('Rodada '+d.revisao,'<small>Somente leitura · Simulação local</small>'+
   agents.map(a=>stageDetail(d,a,true)).join(''));
 }catch(error){toast(error instanceof TypeError?'Conexão local interrompida.':error.message)}
 finally{busy=false;document.body.classList.remove('busy')}
}
function focusPage(){
 const d=code?data.detalhe:data.dialogo;
 context(d);
 if(code&&d.estado==='espera'&&d.proximo>d.relogio){
  function checkWait(){
   if($('modal').open)waiting=setTimeout(checkWait,1000);else refresh();
  }
  waiting=setTimeout(checkWait,Math.min(60000,(d.proximo-d.relogio)*1000+200));
 }
 const receipt=code?d.trilha.map(e=>[clock(e.time,true),esc(e.item||'—'),esc(e.attempt||'—'),esc(states[e.outcome]||actions[e.acao]||e.acao||e.outcome||'Registro')]):[];
 const tabs=[['activity','Atividade'],['evidence','Evidências'],['history','Histórico']];
 if(!code)tabs.splice(1,0,['flow','Fluxo']);
 let body;
 if(tab==='activity')body=activity(d);
 else if(tab==='flow'&&!code)body=flow(d);
 else if(tab==='evidence')body=evidence(d);
 else if(!code)body=historyTable(agents.flatMap(a=>d.passos[a]?[d.passos[a].recibo]:[]));
 else body=receipt.length?table(['Hora','Item','Tentativa','Evento'],receipt):empty('Sem eventos','Aguardando a primeira ação.');
 return `<div class="scroll"><div class="inner ${tab==='flow'?'flowView':''}">
 <div class="hero">${badge(d.estado)}<h1>${esc(titulo(code))}</h1><div>${ic('box',16)} ${code?d.total:10} itens <em></em>${ic(code?'local':'team',16)} ${code?'Executor local':'2 agentes'}</div></div>
 <div class="tabs ${code?'':'with-flow'}">${tabs.map(([k,v])=>btn('tab:'+k,v,k,k===tab?'selected':'')).join('')}</div>
 <div class="feed">${body}</div></div></div><div class="dock">${bottom(d)}</div>`;
}
function historyTable(rs){
 return rs.length?table(['Rodada','Quando','Agente','Perfil','Origem','Estado'],rs.map(r=>[
  btn('review:'+r.revisao,'Rodada '+r.revisao,'','roundLink','next'),clock(r.instante,true),
  names[r.agente],esc(names[r.provedor]||r.provedor),r.real?'Real':'Simulação',badge(r.estado)
 ])):empty('Sem registros','Os recibos dos especialistas aparecerão aqui.');
}
function teamForm(){
 return `<form id="profiles">${agents.map(a=>{
  const p=data.painel.perfis[a];
  return `<section class="card"><div class="persona">${avatar(a)}<div><h2>${names[a]}</h2><small>${a==='integridade'?'Verifica ausências e recuperações.':'Compara pares de valores conhecidos.'}</small></div></div><div class="fields">
  <label>Perfil simulado<select name="${a}">${['claude-code','antigravity','codex'].map(k=>`<option value="${k}" ${p.provedor===k?'selected':''}>${names[k]}</option>`).join('')}</select></label>
  <label>Limite de turnos<input required type="number" min="0" max="1000" name="${a}Lim" value="${p.teto}"></label></div>
  <small>${p.gasto} usados · ${p.reservado} reservados · ${p.saldo} disponíveis</small></section>`
 }).join('')}<p>Salvar cria uma nova rodada e arquiva a atual. Os débitos anteriores continuam contados.</p><button type="submit" class="primary">Revisar configuração ${ic('arrow')}</button></form>`;
}
function content(){
 if(page==='evolution'||page==='company')return '';
 if(desktop&&page==='computer')return wolfComputador.content();
 if(desktop&&page==='routines')return wolfRotinas.content();
 if(page==='talk')return studioChat.content();
 if(page==='connections')return connections.content();
 if(desktop&&page==='cost')return `<div class="scroll"><div class="inner page"><h1>Uso e custos</h1><p>O WOLF registra tentativas e tokens disponíveis. Consulte os valores cobrados na conta de cada provedor.</p>${liveChat.costs()}</div></div>`;
 let desc,html;
 if(page==='team'||page==='groups')return studioGroups.content(page);
 if(page==='cost'){
  desc='Limites acumulados no projeto. A simulação não consome franquia contratada.';
  const p=data.painel,e=p.externo;
  html=studioGroups.costs()+'<h2>Equipe piloto · Turnos simulados</h2>'+table(['Agente','Limite','Usados','Reservados','Saldo'],agents.map(a=>[names[a],...['teto','gasto','reservado','saldo'].map(k=>p.perfis[a][k])]))+'<h2>Provas individuais da equipe piloto</h2>'+table(['Projeto','Limite','Usados','Reservados','Saldo'],[['Piloto',e.teto,e.gasto,e.reservado,e.saldo]])+
  liveChat.costs()+btn('go:history','Conferir histórico','history','secondary');
 }else if(page==='history'){
  desc='Selecione a rodada para ler os pareceres sem gastar turnos. Até 100 recibos, com pendências primeiro.';
  html=historyTable(data.historico);
 }else{
  desc='Acompanhe as tarefas do projeto piloto.';
  html=`<div class="list">${[{codigo:'',estado:data.dialogo.estado},...data.missoes].map(m=>`<button data-act="mission:${esc(m.codigo)}">${ic(m.codigo?'folder':'team',21)}<div><b>${esc(titulo(m.codigo))}</b><small>${m.codigo?m.confirmados+' de '+m.total+' itens · '+fontes[m.fonte]:'Cooperação · 2 agentes'}</small></div>${badge(m.estado)}${ic('next')}</button>`).join('')}</div>`;
 }
 return `<div class="scroll"><div class="inner page"><h1>${pages[page]}</h1><p>${desc}</p>${html}</div></div>`;
}
function render(){
 const from=document.activeElement;
 if(page!=='talk')liveChat.reset();
 if(page!=='company')wolfEmpresa.fechar();
 clearTimeout(waiting);
 sessionStorage.setItem('page',page);
 sessionStorage.setItem('mission',code);
 sessionStorage.setItem('section',tab);
 document.documentElement.classList.toggle('dark',dark);
 document.body.classList.toggle('overview',page!=='focus');
 nav();$('conteudo').innerHTML=page==='focus'?focusPage():content();
 if(desktop){wolfRotinas.mount();wolfComputador.mount()}
 if(page==='talk')studioChat.bind();
 if(page==='connections')connections.load();
 if(page==='evolution')wolfLab.abrir();
 if(page==='company')wolfEmpresa.abrir();
 document.title=(page==='focus'?titulo(code):pages[page])+' · WOLF';
 $('conteudo').setAttribute('aria-label',document.title);
 $('conteudo').querySelector('.tabs .selected')?.setAttribute('aria-current','page');
 if(from!==document.body&&!from.isConnected&&document.activeElement===document.body&&!$('modal').open)
  $('conteudo').focus({preventScroll:true});
}
function dialog(title,body){
 const m=$('modal');if(m.open)m.close();
 const banner=$('conexao');
 if(m.contains(banner))document.body.append(banner);
 m.innerHTML=`<header><h2 id="caption">${title}</h2>${tool('close','Fechar','x')}</header>${body}<p role="alert" id="feedback"></p>`;
 if(!banner.hidden)m.prepend(banner);
 m.showModal();m.querySelector('input:not([disabled]):not([type="hidden"])')?.focus();
}
function confirmDialog(title,text,act,yes){
 dialog(title,`<p>${esc(text)}</p><div class="buttons">${btn('close','Voltar','','secondary')}${btn(act,yes,'','primary')}</div>`);
}
function search(){
 dialog('Buscar no projeto','<input id="query" aria-label="Buscar" placeholder="Buscar agentes, grupos e páginas…" autocomplete="off"><div class="matches"></div>');
 const all=[...(desktop?[]:[[titulo(''),'mission:','chat'],...data.missoes.map(m=>[titulo(m.codigo),'mission:'+m.codigo,'chat']),...agents.map(a=>[names[a]+' · '+provider(a),'pilot','team'])]),...Object.entries(pages).map(([k,v])=>[v,'go:'+k,k])];
 all.push(...studioGroups.search());
 const list=$('modal').querySelector('.matches');
 function show(){list.innerHTML=all.filter(r=>norm(r[0]).includes(norm($('query').value))).map(r=>btn(r[1],r[0],r[2])).join('')||'<p>Nenhum resultado neste projeto.</p>'}
 $('query').oninput=show;$('query').onkeydown=e=>{if(e.key==='Enter')list.querySelector('button')?.click()};show();
}
function create(){
 dialog('Nova missão',`<form id="create"><label>Nome da missão<input name="name" maxlength="32" required placeholder="Ex. Conferência de estoque" autocomplete="off"></label><label>Cenário sintético<select name="source">${Object.entries(fontes).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label><label>Prioridade<select name="priority"><option value="1">Alta</option><option value="2" selected>Normal</option><option value="3">Baixa</option></select></label><p>O executor local usará dez itens fictícios. A leitura só começa após autorização.</p><button type="submit" class="primary">Criar missão ${ic('arrow')}</button></form>`)
}
function settings(){
 dialog('Preferências',`<p>As preferências valem para esta janela.</p><div class="matches">${btn('theme',dark?'Usar tema claro':'Usar tema escuro',dark?'sun':'moon')}${btn('about','Sobre o projeto','book')}${btn('exit','Encerrar Estúdio','out')}</div>`);
}
let pending=null;
document.addEventListener('submit',e=>{
 e.preventDefault();if(busy)return;
 const f=new FormData(e.target);
 if(e.target.id==='create'){
  const codigo=norm(f.get('name')).replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
  if(!codigo||codigo.length>32||codigo==='conferencia-de-lote'||data.missoes.some(m=>m.codigo===codigo)){
   $('feedback').textContent='Escolha um nome diferente com letras ou números.';return;
  }
  update({acao:'nova',codigo,fonte:f.get('source'),prioridade:Number(f.get('priority'))},{page:'focus',code:codigo,tab:'activity'},'Missão criada.');
 }else if(e.target.id==='profiles'){
  pending=Object.fromEntries(agents.map(a=>[a,{provedor:f.get(a),teto:Number(f.get(a+'Lim'))}]));
  confirmDialog('Aplicar nova configuração?',agents.map(a=>names[a]+' com '+names[pending[a].provedor]+' e teto de '+pending[a].teto+' turnos.').join(' ')+' A rodada atual será arquivada, inclusive etapas pendentes.','save','Salvar e iniciar rodada');
 }
});
const small=()=>matchMedia('(max-width: 1060px)').matches;
const mobile=()=>matchMedia('(max-width: 780px)').matches;
function hidePanels(){
 const side=document.body.classList.contains('show-side');
 const returnFocus=side||document.body.classList.contains('show-detail');
 document.body.classList.remove('show-side','show-detail');
 $('side').inert=mobile();$('context').inert=small();
 $('head').inert=$('conteudo').inert=document.querySelector('.skip').inert=false;
 if(returnFocus)$('head').querySelector('[data-act="'+(side?'sidebar':'context')+'"]')?.focus();
 navState();
}
function togglePanel(side){
 const overlay=side?mobile():small(),drawer=side?'side':'detail';
 if(overlay){
  const show=!document.body.classList.contains('show-'+drawer);
  hidePanels();
  if(show){
   document.body.classList.add('show-'+drawer);
   $('head').inert=$('conteudo').inert=document.querySelector('.skip').inert=true;
   (side?$('context'):$('side')).inert=true;
   const target=side?$('side'):$('context');target.inert=false;target.querySelector('button').focus();
  }
 }else if(document.body.classList.toggle('hide-'+drawer)){
  $('head').querySelector('[data-act="'+(side?'sidebar':'context')+'"]')?.focus();
 }
 navState();
}
function action(k,v,keyboard){
 if(k==='lab')return wolfLab.action(v);
 const p=data?.painel;
 if(connections.action(k,v))return;
 if(studioChat.action(k,v))return;
 if(studioGroups.action(k,v))return;
 switch(k){
 case 'close':$('modal').close();break;
 case 'sidebar':togglePanel(true);break;
 case 'context':togglePanel(false);break;
 case 'dismiss':hidePanels();break;
 case 'theme':dark=!dark;sessionStorage.setItem('theme',dark?'dark':'light');document.documentElement.classList.toggle('dark',dark);nav();if($('modal').open)settings();break;
 case 'refresh':if(page==='company')wolfEmpresa.abrir();else refresh();break;
 case 'search':search();break;
 case 'settings':settings();break;
 case 'about':if(desktop){dialog('WOLF Desktop','<p>Escolha os provedores, crie agentes e reúna sua equipe em grupos. O histórico de cada conversa fica neste computador. Antes de enviar, confira quais modelos recebem o texto e o contexto, inclusive nos grupos.</p>');break}dialog('WOLF · Estúdio',`<p>As missões são sintéticas. Em Conversas você pode usar assinaturas, modelos locais e APIs.</p><p>O WOLF guarda os recibos de uso. Os pedidos e as respostas são enviados aos provedores selecionados e salvos com a proteção da conta do Windows. Consulte ou apague as conversas em Histórico local.</p><p><kbd>Ctrl K</kbd> Buscar no projeto &nbsp; <kbd>Esc</kbd> Fechar</p>`);break;
 case 'exit':confirmDialog('Encerrar WOLF?',desktop?'As rotinas autorizadas continuam com a janela fechada. Para interrompê-las, abra Rotinas e escolha Pausar tudo.':'Seu progresso continuará salvo neste dispositivo.','quit','Encerrar');break;
 case 'quit':post({acao:'encerrar'}).catch(()=>{}).finally(()=>{sessionStorage.clear();window.close();document.body.textContent='WOLF encerrado. Você pode fechar esta janela.'});break;
 case 'new':create();break;
 case 'mission':$('modal').close();openMission(v);break;
 case 'go':go(v);break;
 case 'tab':tab=v;render();if(keyboard)$('conteudo').querySelector('.selected')?.focus({preventScroll:true});break;
 case 'inspect':inspectAgent(v);break;
 case 'review':review(Number(v));break;
 case 'step':update({acao:'cooperar',versao:p.versao,revisao:p.revisao,agente:v},{tab:tab==='flow'?'flow':'activity'},'Parecer salvo.').then(()=>{const s=$('conteudo').querySelector('.scroll');if(s)s.scrollTop=s.scrollHeight});break;
 case 'again':pending=Object.fromEntries(agents.map(a=>[a,{provedor:p.perfis[a].provedor,teto:p.perfis[a].teto}]));
  if(agents.some(a=>p.perfis[a].saldo===0)){action('pilot');toast('Confira os limites simulados para uma nova rodada.');break}
  confirmDialog('Criar outra rodada?','Os débitos da equipe serão preservados. O primeiro passo só será executado quando você solicitar.','save','Criar rodada');break;
 case 'save':if(pending)update({acao:'configurar',perfis:pending,versao:p.versao,revisao:p.revisao,topo:p.topo},{page:'focus',code:'',tab:'activity'},'Configuração salva.');break;
 case 'options':dialog('Outras ações','<div class="matches">'+data.detalhe.acoes.map(a=>btn('act:'+a,actions[a])).join('')+'</div>');break;
 case 'act':if(['cancelar','aprovar','transferir','expirar'].includes(v)){
  confirmDialog(actions[v]+'?',titulo(code)+' · Confira a etapa antes de confirmar.','run:'+v,'Confirmar');break}
 case 'run':update({acao:'agir',codigo:code,etapa:v,pedido:data.detalhe.pedido},null,'Etapa registrada.');break;
 }
}
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-act]');if(!el||busy)return;
 const [k,v]=el.dataset.act.split(':');
 if(!['sidebar','context','dismiss'].includes(k))hidePanels();
 action(k,v,e.detail===0);
});
window.addEventListener('resize',hidePanels);hidePanels();
window.addEventListener('keydown',e=>{
 if(busy||!data)return;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();if(!$('modal').open){hidePanels();search()}}
 if(!$('modal').open&&e.key==='Escape'){
  if(document.body.classList.contains('show-detail'))togglePanel(false);
  else if(document.body.classList.contains('show-side'))togglePanel(true);
 }
});
setInterval(()=>{if(data&&!busy)post({acao:'presenca'}).catch(()=>{})},45000);
refresh();
