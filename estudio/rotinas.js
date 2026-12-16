'use strict';
const wolfRotinas=(()=>{
 const types={
  lembrete:['Lembrete','Lembre de um compromisso aqui no WOLF.','clock'],
  pagina:['Página pública','Saiba se um texto mudou ou um termo apareceu.','search'],
  git:['Repositório Git','Acompanhe mudanças no HEAD local.','folder']
 };
 const labels={ativa:'Ativa',pausada:'Pausada',incerta:'A conferir',concluida:'Concluída',revogada:'Revogada'};
 let timer, generation=0, writing=false;
 const when=t=>new Date(t*1000).toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'});
 const op=(name,title,style='secondary',icon='')=>
  `<button type="button" class="${style}" data-routine="${esc(name)}">${icon?ic(icon):''}${esc(title)}</button>`;

 function content(){
  return `<div class="scroll"><div class="inner page" id="routinesPage">
   <div class="rtLine"><h1>Rotinas</h1>${op('nova','Nova rotina','primary','plus')}</div>
   <p>Avisos só neste painel, sem notificações do Windows. A sugestão por IA local é opcional. Este computador precisa estar ligado, com a sessão ativa. A janela do WOLF pode ficar fechada.</p>
   <div class="rtLine rtService"><span role="status" id="rtStatus">Consultando executor…</span><div class="rtActions"><button class="secondary" id="rtRestart" data-routine="iniciar" hidden>Iniciar executor</button>${op('parar','Pausar tudo')}</div></div>
   <div id="rtData"></div>
  </div></div>`;
 }

 function suggestion(s){
  if(!s)return '';
  if(s.incerta)return '<small>Geração local incerta · consumo desconhecido</small>';
  return '<small>Sugestão de '+esc(s.modelo)+' · '+(s.entrada&&s.saida?esc(s.entrada)+' tokens de entrada e '+esc(s.saida)+' de saída':'consumo desconhecido')+'</small><p>'+esc(s.texto)+'</p>';
 }

 function card(r){
  const active=r.estado==='ativa', paused=r.estado==='pausada', uncertain=r.estado==='incerta';
  const kind=types[r.tipo][0];
  let actions='';
  if(active)actions+=op('pausar','Pausar');
  if(paused)actions+=op('retomar','Retomar');
  if(uncertain)actions+=op('conciliar','Conferir');
  if(active||paused||uncertain)actions+=op('revogar','Revogar','rtRevoke');
  const schedule=r.intervalo?'A cada '+r.intervalo+' min':'Uma vez';
  const detail=r.executando?'Verificando agora…':active?'Próxima execução em '+when(r.proxima):uncertain?'Resultado incerto. Confira antes de continuar.':'';
  return `<section class="rtRow" data-id="${esc(r.id)}" data-version="${esc(r.versao)}">
   <div class="rtLine"><h3>${esc(r.nome)}</h3>${badge(active?'known':uncertain?'incerta':'idle',labels[r.estado])}</div>
   <p>${esc(kind)} · ${esc(r.agente)} · ${esc(schedule)}${active||paused||uncertain?' · Execuções restantes '+esc(r.restantes):''}</p>
   ${active||paused||uncertain?'<small>Autorização até '+esc(when(r.validade))+'</small>':''}
   ${r.ia?'<small>Sugestões locais · '+esc(r.ia.provedor)+' · '+esc(r.ia.modelo)+'</small>':''}
   ${r.alvo?'<small>'+esc(r.alvo)+(r.termo?' · Termo “'+esc(r.termo)+'”':'')+'</small>':''}
   ${r.ultimo?'<small>'+esc(r.ultimo)+'</small>':''}
   <div class="rtLine"><span>${esc(detail)}</span><div class="rtActions">${actions}</div></div>
  </section>`;
 }

 function show(data){
  const {executor,rotinas,avisos}=data;
  const active=rotinas.filter(r=>r.estado==='ativa').length;
  $('rtRestart').hidden=!!executor||!active;
  const status=(executor?'Executor ligado':active?'Executor sem sinal':'Executor parado')+' · '+active+' '+(active===1?'ativa':'ativas');
  if($('rtStatus').textContent!==status)$('rtStatus').textContent=status;
  const start=Object.entries(types).map(([key,[name,desc,icon]])=>
    `<button type="button" data-routine="${key}">${ic(icon,22)}<strong>${name}</strong><span>${desc}</span></button>`).join('');
  const notices=avisos.map(a=>`<li><div><b>${esc(a.nome)}</b><p>${esc(a.resumo)}</p>${suggestion(a.sugestao)}</div><time>${esc(when(a.quando))}</time></li>`).join('');
  const html=(rotinas.length?'':'<h2>O que você quer acompanhar?</h2><div class="rtStart">'+start+'</div>')+
    '<h2>Avisos recentes</h2>'+(avisos.length?'<ul class="rtNotices">'+notices+'</ul>':'<p>Os próximos avisos aparecerão aqui.</p>')+
    (rotinas.length?'<h2>Suas rotinas</h2>'+rotinas.map(card).join(''):'');
  const body=$('rtData');
  if(body._snapshot===html)return;
  const button=document.activeElement;
  const row=button.closest('[data-id]');
  body.innerHTML=html;
  body._snapshot=html;
  if(row&&row.classList.contains('rtRow')){
   const target=[...body.querySelectorAll('[data-id]')].find(el=>el.dataset.id===row.dataset.id);
   const next=[...target?.querySelectorAll('button')||[]].find(el=>el.dataset.routine===button.dataset.routine);
   (next||$('routinesPage').querySelector('[data-routine="nova"]')).focus({preventScroll:true});
  }
 }

 async function poll(){
  const id=++generation;
  clearTimeout(timer);
  if(!$('rtStatus'))return;
  try{
   const data=await post({acao:'painel'},'/rotinas');
   if(id===generation)show(data);
  }catch{
   if(id===generation)$('rtStatus').textContent='Sem atualização. Verifique a conexão local.';
  }finally{
   if(id===generation)timer=setTimeout(poll,5000);
  }
 }

 async function save(data,form){
  if(writing)return toast('Uma operação está em andamento. Confira o painel e tente novamente.');
  writing=true;
  generation++;
  clearTimeout(timer);
  if(form)form.querySelector('button[type="submit"]').disabled=true;
  try{
   const panel=await post(data,'/rotinas');
   if(form?.isConnected)$('modal').close();
   if($('rtData'))show(panel);
   toast(({criar:'Rotina criada.',parar:'Pausa solicitada para todas as rotinas.'})[data.acao]||'Rotina atualizada.');
  }catch(e){
   const hint=e instanceof TypeError?'Confira o painel antes de repetir a ação.':e.message;
   if(form?.isConnected)$('feedback').textContent=hint;
   else toast(hint);
  }finally{
   writing=false;
   if(form)form.querySelector('button[type="submit"]').disabled=false;
   poll();
  }
 }

 function create(initial){
  dialog('Nova rotina',`<form id="rtForm" autocomplete="off">
   <label>Atividade<select name="tipo">${Object.entries(types).map(([k,[label]])=>`<option value="${k}">${label}</option>`).join('')}</select></label>
   <div class="rtGrid">
    <label>Nome da rotina<input name="nome" maxlength="70" required></label>
    <label>Nome do monitor<input name="agente" value="WOLF" maxlength="40" required></label>
   </div>
   <div id="rtTarget"></div>
   <div class="rtGrid">
    <label>Iniciar em quantos minutos?<input type="number" required name="atraso" min="0" max="10080" value="0"><small>Use 0 para começar agora.</small></label>
    <label>Frequência<select name="frequencia"><option value="unica">Uma vez</option><option value="repetir">Repetir</option></select></label>
   </div>
   <div class="rtGrid" id="rtRecurrence" hidden>
    <label>Intervalo em minutos<input type="number" required name="intervalo" min="5" max="10080" value="60"><small>De 5 a 10.080 minutos.</small></label>
    <label>Total de execuções<input type="number" required name="limite" min="2" max="100" value="2"><small>De 2 a 100 execuções.</small></label>
   </div>
   <label class="rtConsent"><input type="checkbox" name="usarIA">Quero uma sugestão de IA local a cada novo aviso</label>
   <div id="rtAI" hidden>
    <label>Objetivo<input name="objetivo" maxlength="240" placeholder="Ex. Planejar minha próxima sessão de estudos"></label>
    <div class="rtGrid">
     <label>Servidor local<select name="provedor"><option value="ollama">Ollama</option><option value="lmstudio">LM Studio</option><option value="llamacpp">llama.cpp</option></select></label>
     <label>Modelo instalado<input name="modelo" maxlength="100" placeholder="Identificador local"></label>
    </div>
    <p>Use um servidor de confiança já ligado, sem repasse externo. O WOLF envia o objetivo e o tipo de aviso, sem o conteúdo da fonte. Até uma geração por execução, no máximo 20 por rotina. O consumo aparece nos avisos, separado das conversas.</p>
   </div>
   <label class="rtConsent"><input type="checkbox" required name="confirmar">Autorizo esta rotina neste computador, inclusive com a janela do WOLF fechada. Posso pausar ou revogar em Rotinas. A autorização vence 24 horas após o último horário previsto, mesmo em pausa.</label>
   <button type="submit" class="primary">Ativar rotina</button>
  </form>`);
  const form=$('rtForm'), fields=form.elements;
  fields.usarIA.onchange=()=>{
   const use=fields.usarIA.checked;
   $('rtAI').hidden=!use;
   fields.modelo.required=fields.objetivo.required=use;
   fields.limite.max=use?'20':'100';
   fields.limite.nextElementSibling.textContent=use?'De 2 a 20 execuções.':'De 2 a 100 execuções.';
  };
  fields.tipo.value=initial;
  const type=()=>{
   fields.nome.placeholder={lembrete:'Ex. Revisar o plano de estudos',pagina:'Ex. Acompanhar inscrições',git:'Ex. Conferir revisão local'}[fields.tipo.value];
   $('rtTarget').innerHTML=({
    pagina:`<label>Página HTTPS pública<input type="url" required maxlength="1024" name="alvo" placeholder="https://…"><small>Use um endereço público, sem login, parâmetros, fragmentos ou segredos. O monitor consulta somente texto estático.</small></label>
     <label>Termo opcional<input name="termo" maxlength="80"><small>Deixe vazio para acompanhar qualquer mudança no texto.</small></label>`,
    git:`<label>Pasta local do repositório<input name="alvo" required maxlength="1024" placeholder="C:\\Projetos\\meu-repositorio"><small>Informe o caminho completo. O monitor lê a referência HEAD sem executar comandos Git.</small></label>`,
    lembrete:'<p>O aviso usará o nome da rotina. Consulte os lembretes nesta página.</p>'
   })[fields.tipo.value];
  };
  type();
  fields.tipo.onchange=type;
  const repeat=()=>{
   const once=fields.frequencia.value==='unica';
   $('rtRecurrence').hidden=once;
   fields.intervalo.disabled=fields.limite.disabled=once;
  };
  repeat();
  fields.frequencia.onchange=repeat;
  let id=crypto.randomUUID();
  form.oninput=event=>{
   if(event.target!==fields.confirmar){
    fields.confirmar.checked=false;
    id=crypto.randomUUID();
   }
  };
  form.onsubmit=event=>{
   event.preventDefault();
   const read=key=>fields.namedItem(key)?.value.trim()||'';
   const once=fields.frequencia.value==='unica';
   const options=fields.usarIA.checked?{ia:{provedor:read('provedor'),modelo:read('modelo'),objetivo:read('objetivo'),confirmar:true}}:{};
   save({acao:'criar',id,...options,nome:read('nome'),agente:read('agente'),tipo:read('tipo'),
    alvo:read('alvo'),termo:read('termo'),intervalo:once?0:Number(read('intervalo')),
    limite:once?1:Number(read('limite')),atraso:Number(read('atraso')),confirmar:fields.confirmar.checked},form);
  };
 }

 function handle(event){
  const button=event.target.closest('[data-routine]');
  if(!button)return;
  const acao=button.dataset.routine;
  if(acao==='nova'||Object.hasOwn(types,acao))return create(acao==='nova'?'lembrete':acao);
  if(acao==='parar'||acao==='iniciar')return save({acao});
  const row=button.closest('[data-id]');
  const payload={acao,id:row.dataset.id,versao:Number(row.dataset.version)};
  if(acao==='pausar')return save(payload);
  const [verb,detail]=({
   conciliar:['Conciliar','A ocorrência incerta será consumida sem repetir a consulta. Se houver execuções restantes, a rotina ficará pausada até você retomá-la.'],
   revogar:['Revogar','Esta autorização será encerrada. Para voltar a acompanhar, crie outra rotina.'],
   retomar:['Retomar','O monitor voltará a trabalhar neste computador, inclusive com a janela fechada.']
  })[acao];
  dialog(verb+' rotina?',`<form id="rtConfirm"><strong>${esc(row.querySelector('h3').textContent)}</strong>
   <p>${detail}</p><button type="submit" class="primary">${verb}</button></form>`);
  const form=$('rtConfirm');
  form.onsubmit=e=>{e.preventDefault();save(payload,form)};
 }

 function mount(){
  const host=$('routinesPage');
  if(host)host.onclick=handle;
  poll();
 }
 return {content,mount};
})();
