'use strict';

// Só os dados retornados pelo catálogo podem habilitar a próxima execução.
const studioGroups=(()=>{
 const colors={violet:'Violeta',teal:'Verde',blue:'Azul',orange:'Laranja',rose:'Rosa',gray:'Grafite'};
 const symbols={shield:'Escudo',chart:'Gráfico',star:'Estrela',book:'Livro',bolt:'Raio',box:'Caixa'};
 const models={cobertura:'Cobertura',cadastro:'Cadastro',limiar:'Limiar',robusto:'Robusto'};
 const tools={integridade:'Integridade',variacao:'Variação'};
 const permissions={ler:'Ler lote',receber:'Receber',enviar:'Enviar'};
 const required=m=>['cobertura','cadastro'].includes(m)?'integridade':'variacao';
 const glyph=k=>({shield:'integridade',chart:'variacao'}[k]||k);
 const templates={
  conferir:{nome:'Conferente',icone:'shield',cor:'violet',provedor:'claude-code',modelo:'cobertura',
   instrucoes:'Identifique ausências e encaminhe os itens recuperados. [detalhes]',permissoes:['ler','enviar']},
  comparar:{nome:'Analista',icone:'chart',cor:'teal',provedor:'antigravity',modelo:'robusto',
   instrucoes:'Compare os itens recebidos com a base e informe os alertas. [detalhes]',permissoes:['receber']},
  revisar:{nome:'Revisor',icone:'book',cor:'blue',provedor:'codex',modelo:'cadastro',
   instrucoes:'Revise a qualidade dos cadastros encaminhados.',permissoes:['receber']}
 };
 let catalog=null, pilot=false;
 let selected=sessionStorage.getItem('selectedGroup')||'';
 const agent=id=>catalog.agentes.find(a=>a.id===id);
 const group=id=>catalog.grupos.find(g=>g.id===id);
 const icon=a=>`<span class="avatar customIcon tone-${esc(a.cor)}">${ic(glyph(a.icone),22)}</span>`;
 const modelName=a=>esc(names[a.provedor])+' · '+esc(desktop?a.modelo_real||'Escolher ao iniciar':models[a.modelo]);
 const uses=a=>catalog.grupos.filter(g=>g.membros.includes(a.id)).length;
 const tabs=()=>desktop?'':`<div class="tabs libraryTabs">${btn('library','Personalizados','team',pilot?'':'selected')}
  ${btn('pilot','Equipe piloto','flow',pilot?'selected':'')}</div>`;
 const wrap=html=>`<div class="scroll"><div class="inner page library">${html}</div></div>`;
 const heading=(title,desc,button)=>`<div class="libHead"><div><h1>${esc(title)}</h1><p>${esc(desc)}</p></div>${button}</div>`;
 const unavailable=()=>`<p role="alert">O catálogo local está indisponível. Atualize para tentar novamente.</p>${btn('refresh','Atualizar','refresh','secondary')}`;
 async function load(){
  try{catalog=await post({acao:'catalogo'})}catch{catalog=null}
 }
 function choose(id){
  selected=id||'';
  sessionStorage.setItem('selectedGroup',selected);
 }
 async function save(op,notice){
  if(busy||!catalog)return;
  busy=true;document.body.classList.add('busy');
  const modal=$('modal');
  try{
   const before=catalog;
   catalog=await post({...op,versao:before.versao});
   if(op.acao==='grupo'){
    const id=op.dados.id||catalog.grupos.find(g=>!before.grupos.some(old=>old.id===g.id))?.id;
    choose(id);
   }
   if(modal.open)modal.close();
   if(op.acao==='agente'&&page!=='groups'){pilot=false;go('team')}
   else if(op.acao==='grupo')go('groups');
   else render();
   if(op.acao==='avancar_grupo'){
    document.querySelector('.groupStage:has(.confirmada):last-of-type,.activeStage')?.scrollIntoView({block:'nearest'});
   }
   toast(notice);
  }catch(err){
   const hint=err instanceof TypeError?'Conexão interrompida. Atualize para conferir o último registro.':err.message;
   if(modal.open)$('feedback').textContent=hint;else toast(hint);
  }finally{busy=false;document.body.classList.remove('busy')}
 }
 function profileCard(a){
  const amount=uses(a);
  return `<div class="agentTile"><button class="profileCard" data-act="editAgent:${esc(a.id)}">
   <span class="identity">${icon(a)}<span><b>${esc(a.nome)}</b><small>${modelName(a)}</small></span>${ic('edit',16)}</span>
   <span class="instructions">${esc(a.instrucoes)}</span>
   ${desktop?`<span class="tags">${a.permissoes.map(t=>`<span>${esc(permissions[t])}</span>`).join('')||'<span>Sem delegação</span>'}</span>
   <span class="quota"><small>${amount} ${amount===1?'grupo':'grupos'}</small><small>${catalog.uso.agentes[a.id]||0} turnos usados</small></span>`:`
   <span class="tags">${a.ferramentas.map(t=>`<span>${esc(tools[t])}</span>`).join('')||'<span>Sem ferramenta</span>'}</span>
   <span class="quota"><small>${amount} ${amount===1?'grupo':'grupos'}</small><small>${a.gasto} de ${a.teto} turnos</small></span>`}
  </button>${btn('direct:'+a.id,'Conversar','chat','talkLink','next')}</div>`;
 }
 function library(){
  const head=heading('Agentes','Configure a identidade, a análise e os acessos de cada agente.',catalog?btn('editAgent','Novo agente','plus','primary'):'')+tabs();
  if(pilot)return wrap(head+'<p>Perfis da conferência de lote original. A simulação usa somente regras locais.</p>'+teamForm());
  if(!catalog)return wrap(head+unavailable());
  const cards=catalog.agentes.map(profileCard).join('');
  if(desktop)return wrap(head+`<div class="customGrid">${cards||empty('Nenhum agente ainda','Escolha uma conexão e defina as instruções do agente.')}</div>
   <div class="libNext"><div><b>Trabalho em grupo</b><small>Use dois a oito agentes. Para coordenação paralela, reúna pelo menos três com permissão para enviar e receber.</small></div>${btn('go:groups','Ver grupos','groups','secondary')}</div>`);
  const examples=Object.entries(templates).map(([key,a])=>`<button class="starter" data-act="template:${key}">
   ${icon(a)}<b>${a.nome}</b><small>${modelName(a)}</small><span>Personalizar ${ic('arrow',15)}</span></button>`).join('');
  return wrap(head+(cards?`<div class="customGrid">${cards}</div>`:'')+
   `<section class="examples"><h2>Começar com um perfil</h2>
    <p>Revise o modelo e as permissões antes de salvar. Os turnos são simulados.</p>
    <div class="starterGrid">${examples}</div></section>
    <div class="libNext"><div><b>Trabalho em grupo</b><small>Conecte de 2 a 8 agentes e defina a ordem das entregas.</small></div>
    ${btn('go:groups','Ver grupos','groups','secondary','next')}</div>`);
 }
 const options=(set,value)=>Object.entries(set).map(([key,text])=>`<option value="${key}" ${value===key?'selected':''}>${esc(text)}</option>`).join('');
 function choices(field,items,active){
  return `<div class="checks">${Object.entries(items).map(([key,name])=>`<label>
    <input type="checkbox" name="${field}" value="${key}" ${active.includes(key)?'checked':''}>${name}</label>`).join('')}</div>`;
 }
 function palette(field,items,value){
  return `<div class="swatches">${Object.entries(items).map(([key,name])=>`<label title="${name}">
   <input type="radio" name="${field}" aria-label="${name}" value="${key}" ${value===key?'checked':''}>
   ${field==='cor'?`<span class="paint tone-${key}">${ic('check',16)}</span>`:`<span>${ic(glyph(key),18)}</span>`}
  </label>`).join('')}</div>`;
 }
 function editAgent(id,template,preferred='codex'){
  const a=id?agent(id):{id:'',nome:'',cor:'violet',icone:'shield',instrucoes:'',provedor:preferred,
   modelo:'cobertura',teto:desktop?0:3,gasto:0,ferramentas:template?[required(template.modelo)]:[],permissoes:[],...template};
  if(!a)return;
  dialog(id?'Editar agente':'Novo agente',`<form id="agentForm" autocomplete="off">
   <div class="nameLine"><span id="preview">${icon(a)}</span>
   <label>Nome do agente<input required name="nome" maxlength="40" placeholder="Ex. Analista de catálogo" value="${esc(a.nome)}"></label></div>
   <div class="palettes"><fieldset><legend>Ícone</legend>${palette('icone',symbols,a.icone)}</fieldset>
    <fieldset><legend>Cor</legend>${palette('cor',colors,a.cor)}</fieldset></div>
   <label>Instruções<textarea name="instrucoes" required maxlength="500" rows="2" placeholder="Descreva o papel, o objetivo e os limites do agente.">${esc(a.instrucoes)}</textarea></label>
   <small>O modelo recebe as instruções. Não inclua senhas, chaves ou dados privados.</small>
   <div class="modelFields">
    <label>Provedor<select name="provedor">${connections.options(a.provedor)}</select></label>
    <label>Modelo preferido<select name="modelo_real"></select></label>
    <button id="listModels" class="secondary" type="button">Ver modelos</button>
   </div>
   <small id="providerHint" role="status"></small>
   <small id="accountHint" role="status"></small>
   ${desktop?'':`<div class="profileFields">
    <label>Regra simulada<select name="modelo">${options(models,a.modelo)}</select></label>
    <label>Turnos simulados<input type="number" name="teto" min="0" max="1000" value="${a.teto}" required></label></div>
   <fieldset><legend>Ferramentas simuladas</legend>${choices('ferramentas',tools,a.ferramentas)}</fieldset>`}
   <fieldset><legend>Permissões no grupo</legend>${choices('permissoes',desktop?{enviar:'Enviar',receber:'Receber'}:permissions,a.permissoes)}</fieldset>
   <small id="accessHint"></small>
   <div class="formFoot"><small>Confirme o modelo e os limites ao iniciar uma conversa.</small>
    <button class="primary" type="submit">Salvar agente</button></div></form>`);
  const form=$('agentForm');
  const {provedor,modelo_real}=form.elements;
  const hint=$('providerHint'),list=$('listModels');
  let conta,apiRevision;
  const accountHint=$('accountHint');
  function selectProvider(){
   conta=provedor.value===a.provedor?a.conta:null;
   apiRevision=provedor.value===a.provedor?a.conexao_api:null;
   accountHint.textContent=conta?'Conta vinculada · '+conta.slice(0,8):desktop&&connections.subscription(provedor.value)?'Clique em Ver modelos para vincular a conta conectada.':'';
   if(desktop&&connections.paid(provedor.value))accountHint.textContent=apiRevision?'Conexão vinculada · '+apiRevision.slice(0,8):'Clique em Ver modelos para conferir a conexão de API.';
   const saved=provedor.value===a.provedor&&a.modelo_real;
   modelo_real.replaceChildren(new Option('Escolher ao iniciar',''));
   if(saved)modelo_real.add(new Option(saved,saved,true,true));
   hint.textContent=connections.hint(provedor.value);
  }
  provedor.onchange=selectProvider;
  selectProvider();
  list.onclick=async()=>{
   const p=provedor.value;
   provedor.disabled=list.disabled=form.querySelector('[type=submit]').disabled=true;
   hint.textContent='Consultando o catálogo…';
   try{
    const ids=await connections.models(p,(ref,values,connection)=>{
     if(desktop&&connections.paid(p)){
      if(!connection?.configurado)throw Error('Configure a API.');
      if(apiRevision&&apiRevision!==connection.revisao&&!window.confirm('Vincular a nova configuração de '+connection.url+'? A memória anterior não será enviada.'))throw Error('Troca cancelada.');
      apiRevision=connection.revisao;
      accountHint.textContent='Conexão ao salvar · '+connection.url+' · '+apiRevision.slice(0,8);
      return;
     }
     if(!ref)return;
     if(conta&&conta!==ref&&!window.confirm('Trocar o vínculo da conta '+conta.slice(0,8)+' pela conta '+ref.slice(0,8)+'? A memória anterior não será enviada ao novo titular.'))throw Error('Troca cancelada.');
     conta=ref;
     accountHint.textContent='Conta vinculada ao salvar · '+ref.slice(0,8);
    });
    const choice=modelo_real.value;
    modelo_real.replaceChildren(new Option('Escolher ao iniciar',''));
    for(const id of ids)modelo_real.add(new Option(id,id,false,id===choice));
    hint.textContent=choice&&!ids.includes(choice)?'O modelo anterior ficou indisponível. Escolha outro.':'Selecione um modelo para usar como preferência neste agente.';
    modelo_real.focus();
   }catch(e){
    hint.textContent=(e instanceof TypeError?'Falha ao consultar o catálogo.':e.message)+' Confira a conexão na página Provedores.';
   }finally{provedor.disabled=list.disabled=form.querySelector('[type=submit]').disabled=false}
  };
  function preview(){
   const f=new FormData(form);
   $('preview').innerHTML=icon({cor:f.get('cor'),icone:f.get('icone')});
   if(desktop){$('accessHint').textContent='Habilite Enviar para delegar e Receber para aceitar tarefas. A coordenação paralela requer as duas permissões.';return}
   const t=required(f.get('modelo'));
   $('accessHint').textContent=f.getAll('ferramentas').includes(t)?
    'O primeiro agente lê o lote. Quem entrega precisa enviar e o próximo precisa receber.':
    'Este modelo precisa de '+tools[t]+'. Sem essa ferramenta, o agente não poderá executar.';
  }
  form.onchange=preview;preview();
  form.onsubmit=e=>{
   e.preventDefault();
   const f=new FormData(form);
   const dados={id:a.id,nome:f.get('nome').trim(),icone:f.get('icone'),cor:f.get('cor'),instrucoes:f.get('instrucoes').trim(),
    provedor:f.get('provedor'),modelo_real:f.get('modelo_real'),modelo:desktop?a.modelo:f.get('modelo'),teto:desktop?a.teto:Number(f.get('teto')),
    ferramentas:desktop?a.ferramentas:f.getAll('ferramentas'),permissoes:f.getAll('permissoes')};
   if(desktop&&connections.subscription(dados.provedor)){
    if(!conta){accountHint.textContent='Verifique a conta em Ver modelos antes de salvar.';return}
    dados.conta=conta;
   }
   if(desktop&&connections.paid(dados.provedor)){
    if(!apiRevision){accountHint.textContent='Confira a conexão de API em Ver modelos.';return}
    dados.conexao_api=apiRevision;
   }
   save({acao:'agente',dados},'Agente salvo.');
  };
 }
 function editGroup(id){
  const g=id?group(id):{id:'',nome:'',membros:[],passos:[]};
  if(!g)return;
  const members=[...g.membros];
  dialog(id?'Editar grupo':'Novo grupo',`<form id="groupForm" autocomplete="off">
   <label>Nome do grupo<input required maxlength="40" name="nome" placeholder="Ex. Conferência de catálogo" value="${esc(g.nome)}"></label>
   <fieldset><legend>${desktop?'Participantes':'Ordem de execução'}</legend>
    <small>${g.passos.length?'Para alterar os participantes, inicie outra rodada.':desktop?'Escolha de 2 a 8 agentes. O primeiro é o coordenador padrão.':'Escolha de 2 a 8 agentes. A entrega segue a ordem da lista.'}</small>
    <div id="memberOrder"></div><div id="pool"></div></fieldset>
   <div class="formFoot"><small id="memberCount"></small><button class="primary" type="submit">Salvar grupo</button></div>
   </form>`);
  const form=$('groupForm');
  function draw(){
   const controls=(key,label,symbol)=>`<button type="button" class="tool" data-order="${key}" aria-label="${esc(label)}" title="${esc(label)}">${ic(symbol,17)}</button>`;
   $('memberOrder').innerHTML=members.map((ref,i)=>{
    const a=agent(ref);
    return `<div class="member" data-ref="${esc(ref)}"><small>${i+1}</small>${icon(a)}
     <div><b>${esc(a.nome)}</b><small>${modelName(a)}</small></div>
     ${g.passos.length?'':(i>0?controls('up','Mover acima','down'):'')+(i<members.length-1?controls('down','Mover abaixo','down'):'')+controls('remove','Remover do grupo','x')}</div>`;
   }).join('');
   const pool=catalog.agentes.filter(a=>!members.includes(a.id));
   $('pool').innerHTML=pool.length&&members.length<8&&!g.passos.length?`<select id="candidate" aria-label="Adicionar agente">
    <option value="">Adicionar agente…</option>${pool.map(a=>`<option value="${esc(a.id)}">${esc(a.nome)}</option>`).join('')}</select>`:'';
   $('memberCount').textContent=members.length+' de 8 agentes';
   form.querySelector('[type=submit]').disabled=members.length<2;
  }
  form.onchange=e=>{
   if(e.target.id==='candidate'&&e.target.value){
    members.push(e.target.value);draw();$('candidate')?.focus();
   }
  };
  form.onclick=e=>{
   const el=e.target.closest('[data-order]');if(!el)return;
   const i=members.indexOf(el.closest('.member').dataset.ref);
   const k=el.dataset.order;
   const j=k==='up'?i-1:k==='down'?i+1:i;
   if(k==='remove')members.splice(i,1);else [members[i],members[j]]=[members[j],members[i]];
   draw();
   const row=$('memberOrder').children[j];
   (row?.querySelector('[data-order="'+k+'"]')||row?.querySelector('button')||$('candidate'))?.focus();
  };
  form.onsubmit=e=>{
   e.preventDefault();
   save({acao:'grupo',dados:{id:g.id,nome:form.elements.nome.value.trim(),membros:members}},'Grupo salvo.');
  };
  draw();
 }
 function groupStatus(g){
  if(g.passos.length===g.membros.length)return badge('concluida');
  if(g.bloqueio)return badge('bloqueada','Etapa bloqueada');
  return g.passos.length?badge('pendente'):badge('pronta');
 }
 function groups(){
  const current=catalog&&group(selected);
  if(current&&desktop)return wrap(`<div class="libBack">${btn('allGroups','Todos os grupos','groups','link')}
   <div>${btn('editGroup:'+current.id,'Editar grupo','edit','secondary')}${btn('room:'+current.id,'Conversar','chat','primary')}</div></div>
   <h1>${esc(current.nome)}</h1><ol class="groupPath">${current.membros.map(id=>{
    const a=agent(id);
    return `<li class="groupStage">${icon(a)}<div class="stepBody"><b>${esc(a.nome)}</b><small>${modelName(a)}</small>
    <p>${esc(a.instrucoes)}</p><small>${esc(a.permissoes.map(p=>permissions[p]).join(' · ')||'Sem delegação')}</small></div>${tool('editAgent:'+id,'Editar agente','edit')}</li>`;
   }).join('')}</ol>`);
  if(current)return wrap(groupDetail(current));
  const canCreate=catalog&&catalog.agentes.length>=2;
  const head=heading('Grupos','Organize como os agentes entregam os resultados entre si.',
   canCreate?btn('editGroup','Novo grupo','plus','primary'):'');
  if(!catalog)return wrap(head+unavailable());
  const list=catalog.grupos.map(g=>`<button class="groupRow" data-act="group:${esc(g.id)}">
   <span class="portraitStack">${g.membros.slice(0,3).map(id=>icon(agent(id))).join('')}</span>
   <span><b>${esc(g.nome)}</b><small>${desktop?g.membros.length+' participantes':`Rodada ${g.rodada} · ${g.passos.length} de ${g.membros.length} etapas`}</small></span>
   ${desktop?'':groupStatus(g)}${ic('next')}</button>`).join('');
  return wrap(head+(list||`<div class="firstGroup">
   <div>${icon(templates.conferir)}${ic('arrow') }${icon(templates.comparar)}</div>
   <h2>${canCreate?'Quem trabalha em cada etapa?':'Crie dois agentes para começar'}</h2>
   <p>${desktop?'Combine provedores e defina as permissões para compartilhar pedidos e respostas.':'O primeiro agente lê o lote sintético e entrega seu parecer ao próximo. Você controla cada execução.'}</p>
   ${canCreate?btn('editGroup','Montar grupo','groups','secondary'):btn('library','Configurar agentes','team','primary')}</div>`));
 }
 function groupDetail(g){
  const next=g.passos.length,complete=next===g.membros.length;
  const roster=g.membros.map((id,i)=>{
   const a=agent(id),step=g.passos[i],active=i===next;
   const title=step?step.nome:a.nome;
   return `<li class="groupStage ${active?'activeStage':''}">
    ${icon(step||a)}<div class="stepBody">
     <div class="stepTop"><b>${esc(title)}</b><small>${modelName(step||a)}</small>
      ${step?badge('confirmada','Concluída'):active?badge('pendente','Próxima etapa'):badge('idle','Em espera')}</div>
     ${step?`<p>${esc(step.resumo)}</p><small>${clock(step.instante,true)} · 1 turno simulado</small>`:
       `<p>${esc(a.instrucoes)}</p><small>${Math.max(0,a.teto-a.gasto)} turnos disponíveis</small>`}
     ${step&&i<g.membros.length-1?`<div class="handoff">${ic('arrow',16)} Entrega para ${esc(g.passos[i+1]?.nome||agent(g.membros[i+1]).nome)}</div>`:''}
    </div>${step?'':tool('editAgent:'+id,'Configurar '+esc(title),'edit')}</li>`;
  }).join('');
  return `<div class="libBack">${btn('allGroups','Todos os grupos','groups','link') }
    <div>${btn('room:'+g.id,'Conversar','chat','secondary')}${btn('groupHistory:'+g.id,'Histórico','history','secondary')}
    ${btn('editGroup:'+g.id,'Editar grupo','edit','secondary')}</div></div>
   <div class="runTitle"><h1>${esc(g.nome)}</h1>${groupStatus(g)}</div>
   <p>Rodada ${g.rodada} · ${next} de ${g.membros.length} etapas · Lote sintético</p>
   <ol class="groupPath">${roster}</ol>
   <div class="groupActions">
    ${complete?'<b>Todos os pareceres foram registrados.</b>':g.bloqueio?
      `<div class="blocked">${ic('alert')}<div><b>Etapa bloqueada</b><p>${esc(g.bloqueio)}</p></div></div>`:
      `<div><b>${esc(agent(g.membros[next]).nome)}</b><small>1 turno simulado · ${modelName(agent(g.membros[next]))}</small></div>`}
    ${complete?'':g.bloqueio?btn('library','Ver agentes','team','secondary'):btn('advanceGroup:'+g.id,'Executar etapa','play','primary')}
    ${next?btn('resetGroup:'+g.id,'Nova rodada','refresh','secondary'):''}
   </div>`;
 }
 async function groupHistory(id){
  busy=true;document.body.classList.add('busy');
  try{
   const rounds=await post({acao:'historico_grupo',grupo:id});
   const rows=rounds.map(r=>`<section><h3>Rodada ${r.rodada}</h3>
    ${r.passos.map(p=>`<div class="receipt">${icon(p)}<div><b>${esc(p.nome)}</b>
     <small>${modelName(p)} · ${clock(p.instante,true)}</small><p>${esc(p.resumo)}</p></div></div>`).join('')}</section>`).join('');
   dialog('Histórico do grupo',`<div class="groupReceipts"><small>Últimas 20 rodadas com etapas confirmadas · Somente leitura</small>
    ${rows||'<p>O grupo ainda não executou nenhuma etapa.</p>'}</div>`);
  }catch{toast('Não foi possível consultar as rodadas. Atualize o projeto.')}
  finally{busy=false;document.body.classList.remove('busy')}
 }
 function action(k,v){
  switch(k){
   case 'go':if(v==='groups')choose('');if(v==='team')pilot=false;return false;
   case 'pilot':pilot=true;go('team');break;
   case 'library':pilot=false;go('team');break;
   case 'agentWith':editAgent('',null,v);break;
   case 'editAgent':if(catalog)editAgent(v);else toast('Atualize para abrir o catálogo de agentes.');break;
   case 'template':editAgent('',templates[v]);break;
   case 'editGroup':editGroup(v);break;
   case 'allGroups':choose('');go('groups');break;
   case 'group':choose(v);go('groups');break;
   case 'groupHistory':groupHistory(v);break;
   case 'advanceGroup':save({acao:'avancar_grupo',grupo:v},'Etapa registrada.');break;
   case 'resetGroup':confirmDialog('Iniciar nova rodada?','A rodada atual será encerrada. Os turnos consumidos continuarão contabilizados.','restartGroup:'+v,'Iniciar rodada');break;
   case 'restartGroup':save({acao:'reiniciar_grupo',grupo:v},'Rodada iniciada.');break;
   default:return false;
  }
  return true;
 }
 function search(){
  if(!catalog)return [];
  return [...catalog.agentes.map(a=>[a.nome+' · '+names[a.provedor],'editAgent:'+a.id,glyph(a.icone)]),
   ...catalog.grupos.map(g=>[g.nome+' · Grupo','group:'+g.id,'groups'])];
 }
 function costs(){
  if(!catalog)return unavailable();
  return catalog.agentes.length?'<h2>Agentes personalizados · Turnos simulados</h2>'+
   table(['Agente','Limite','Usados','Saldo'],catalog.agentes.map(a=>[esc(a.nome),a.teto,a.gasto,Math.max(0,a.teto-a.gasto)])):'';
 }
 return {load,action,search,costs,icon,modelName,required,catalog:()=>catalog,content:p=>p==='team'?library():groups()};
})();
