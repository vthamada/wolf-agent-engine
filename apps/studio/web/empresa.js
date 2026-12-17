'use strict';
const wolfEmpresa = (() => {
 let token='', perfil=null, painel='inicio', geracao=0, expira, verifica, avisos, pendentes=0;
 const secoes={
  inicio:['Visão geral','missions'],conversas:['Conversas protegidas','chat'],contas:['Contas e consumo','cost'],diario:['Homologação','report'],
  operacao:['Operação','integridade'],piloto:['Aprovações','done'],recuperacao:['Recuperação','refresh'],equipe:['Equipe','team'],auditoria:['Auditoria','history'],senha:['Senha','integridade']
 };
 const papeis={gestor:'Gestor',operador:'Operador',supervisor:'Supervisor',auditor:'Auditor'};
 const letra='[a-z0-9][a-z0-9\\-]{0,31}';
 const campo=(nome,titulo,valor='')=>`<label>${titulo}<input name="${nome}" value="${esc(valor)}" pattern="${letra}" maxlength="32" autocapitalize="off" spellcheck="false" placeholder="Identificador" title="Minúsculas, números e hífens, até 32 caracteres" required></label>`;
 const senha=(nome='senha',titulo='Senha')=>`<label>${titulo}<input name="${nome}" type="password" minlength="15" maxlength="256" autocomplete="off" required></label>`;
 const aviso='<p class="emp-error" role="alert" data-erro></p>';
 function mostrarErro(raiz,e){
  const alvo=raiz.querySelector('[data-erro]');
  if(alvo){alvo.textContent=e.message;alvo.scrollIntoView({block:'nearest'})}
 }
 async function transporte(area,corpo,chave,keepalive=false){
  const headers={'Content-Type':'application/json','X-Wolf':auth};
  if(chave)headers['X-Projeto']=chave;
  let r;
  try{r=await fetch('/empresa/'+area,{method:'POST',headers,body:JSON.stringify(corpo),keepalive,cache:'no-store'})}
  catch{throw Error('Conexão interrompida. Consulte o estado antes de repetir a operação.')}
  if(r.status===401||r.status===410){
   if(token===chave&&chave){fechar();if(page==='company')entrada(false,'Sessão encerrada. Entre novamente.')}
   throw Error('Sessão encerrada.');
  }
  const d=await r.json().catch(()=>null);
  if(!r.ok||!d)throw Error(d?.erro||'Operação sem confirmação. Confira o estado antes de repetir.');
  return d;
 }
 function fechar(){
  geracao++;clearTimeout(avisos);clearTimeout(expira);clearInterval(verifica);
  const anterior=token;token='';perfil=null;painel='inicio';
  if(anterior)transporte('acesso',{acao:'sair'},anterior,true).catch(()=>{});
 }
 function conectar(d){
  const {token:chave,...info}=d;
  token=chave;perfil=Object.freeze(info);
  expira=setTimeout(()=>{fechar();if(page==='company')entrada(false,'Sessão expirada. Entre novamente.')},Math.max(0,info.validade*1000-Date.now()));
  verifica=setInterval(()=>{
   if(chave===token&&!pendentes&&painel!=='conversas')transporte('acesso',{acao:'estado'},chave).catch(()=>{});
  },30000);
  painel='inicio';abrir();
 }
 function entrada(nova=false,mensagem=''){
  const id=++geracao;
  $('conteudo').innerHTML=`<div class="scroll emp"><div class="emp-login">
    <section class="emp-intro">
     <span class="emp-tag">${ic('integridade',16)} WOLF Empresa</span>
     <h1>Operação por projeto</h1>
     <p>Acompanhe o consumo dos agentes, confira as evidências do piloto e decida quando avançar.</p>
     <ul>${[['team','Permissões por função'],['history','Histórico de decisões'],['refresh','Testes de recuperação']].map(([i,t])=>'<li>'+ic(i,17)+t+'</li>').join('')}</ul>
    </section>
    <form id="emp-login" class="emp-card" autocomplete="off">
     <h2>${nova?'Criar organização':'Entrar no projeto'}</h2>
     <p class="emp-muted">${nova?'Use uma pasta empresarial vazia. O primeiro gestor terá acesso ao projeto administracao.':'Use os identificadores locais da organização e do projeto.'}</p>
     ${campo('organizacao','Organização')}${nova?'':campo('projeto','Projeto')}${campo('usuario',nova?'Usuário gestor':'Usuário')}
     ${senha()}${nova?senha('repetir','Confirmar senha')+'<small>Use de 15 caracteres a 256 bytes. Guarde a senha em local seguro.</small>':''}
     ${aviso}<button type="submit" class="primary">${nova?'Criar e entrar':'Entrar'}${ic('arrow',17)}</button>
     <button type="button" id="emp-troca">${nova?'Já tenho acesso':'Configurar primeira organização'}</button>
    </form></div></div>`;
  const f=$('emp-login');
  f.querySelector('[data-erro]').textContent=mensagem;
  $('emp-troca').onclick=()=>{entrada(!nova);$('emp-login').elements.organizacao.focus()};
  f.onsubmit=async e=>{
   e.preventDefault();if(f.inert)return;
   const p=Object.fromEntries(new FormData(f));
   if(nova&&p.senha!==p.repetir)return mostrarErro(f,Error('As senhas precisam ser iguais.'));
   delete p.repetir;
   if(nova)p.projeto='administracao';
   f.inert=true;
   f.querySelectorAll('input[type=password]').forEach(i=>i.value='');
   try{
    const d=await transporte('acesso',{...p,acao:nova?'instalar':'entrar'},'');
    if(id!==geracao||page!=='company'){transporte('acesso',{acao:'sair'},d.token,true).catch(()=>{});return}
    conectar(d);
   }catch(err){mostrarErro(f,err)}finally{f.inert=false}
  };
 }
 function opcoes(){
  const gestor=perfil.papel==='gestor';
  const participante=perfil.papel==='operador'&&perfil.projeto!=='administracao';
  return Object.keys(secoes).filter(k=>k==='conversas'?participante:k==='equipe'?gestor:k==='auditoria'?gestor||perfil.papel==='auditor':true);
 }
 function resumo(root){
  const descricoes={
   conversas:'Leia os pareceres e resultados entregues pelas suas missões.',
   contas:'Vincule agentes às assinaturas, consulte limites e confira recibos.',
   operacao:'Confira alertas e escolha quem pode usar as assinaturas em cada etapa.',
   piloto:'Ensaie propostas, aprovações e reversões em uma cópia de estoque, preço e publicação.',
   diario:'Registre metas, tempos e resultados de cada etapa do piloto.',
   recuperacao:'Ensaie um reinício ou uma restauração com dados sintéticos.',
   equipe:'Cadastre usuários, atribua papéis e suspenda acessos.',
   auditoria:'Consulte as últimas operações registradas neste projeto.'
  };
  if(perfil.projeto==='administracao')descricoes.equipe='Crie projetos e gerencie o acesso à administração.';
  root.innerHTML=`<section class="emp-hint">${ic('integridade',20)}<div><strong>Projeto protegido</strong><p>Os controles se aplicam apenas a este projeto. Ao sair de Empresa, a sessão será encerrada. Conversas e missões do piloto individual ficam separadas.</p></div></section>
   <div class="emp-links">${opcoes().filter(k=>descricoes[k]).map(k=>`<button data-area="${k}"><span>${ic(secoes[k][1],21)}</span><strong>${secoes[k][0]}</strong><small>${descricoes[k]}</small>${ic('next',16)}</button>`).join('')}</div>`;
 }
 function conversas(root,api){
  const pagina=geracao;
  const ativa=()=>pagina===geracao&&page==='company'&&root.isConnected;
  root.innerHTML=`<section class="emp-card">
   <div class="emp-title"><h2>Conversas protegidas</h2><button data-atualizar>${ic('refresh',16)} Atualizar</button></div>
   <p class="emp-muted">Os pareceres e resultados das suas missões aparecem aqui automaticamente. Abrir uma resposta não consome outro turno.</p>
   <small data-estado role="status">Buscando mensagens…</small>${aviso}
   <div data-conversas></div></section>`;
  const atualizar=root.querySelector('[data-atualizar]'),lista=root.querySelector('[data-conversas]');
  const estado=root.querySelector('[data-estado]'),erro=root.querySelector('[data-erro]');
  let anterior='',ocupado=false;
  function exibir(itens){
   const conteudo=JSON.stringify(itens);
   if(anterior===conteudo)return;
   lista.innerHTML=itens.map(c=>`<section class="emp-thread">
    <div class="emp-title"><h3>Missão ${esc(c.missao)}</h3><small>${esc(c.estado)} · Conversa ${esc(c.geracao)}</small></div>
    ${c.mensagens.map(m=>`<article>
     <div class="emp-actions"><strong>${m.tipo==='resultado'?'Resultado':'Parecer'} · ${esc(m.autor)}</strong><small>${esc(clock(m.instante,true))}</small></div>
     <p dir="auto">${esc(m.texto)}</p>
     <small>Versão ${esc(m.versao)} · Recibo ${esc(m.id)}</small>
    </article>`).join('')||'<p class="emp-muted">Aguardando novas entregas.</p>'}
    <button data-reiniciar>Reiniciar conversa</button>
    <form hidden><p>Reiniciar a conversa da missão <b>${esc(c.missao)}</b>? Você perderá acesso ao histórico desta conversa. Os retornos pendentes continuarão vinculados à conversa anterior.</p>
    <div class="emp-actions"><button type="button">Cancelar</button><button class="danger">Confirmar reinício</button></div></form>
   </section>`).join('')||'<p class="emp-muted">Nenhuma conversa neste projeto.</p>';
   lista.querySelectorAll('.emp-thread').forEach((secao,i)=>{
    const {missao,geracao}=itens[i],botao=secao.querySelector('[data-reiniciar]'),form=secao.querySelector('form');
    const cancelar=form.querySelector('[type=button]');
    botao.onclick=()=>{botao.hidden=true;form.hidden=false;cancelar.focus()};
    cancelar.onclick=()=>{form.hidden=true;botao.hidden=false;botao.focus()};
    form.onsubmit=e=>{e.preventDefault();ler({acao:'reiniciar',missao,geracao})};
   });
   anterior=conteudo;
  }
  function agendar(){
   if(ativa())avisos=setTimeout(()=>pendentes?agendar():ler(),15000);
  }
  async function ler(pedido={acao:'listar'}){
   if(!ativa()||ocupado)return;
   clearTimeout(avisos);
   ocupado=true;atualizar.disabled=true;lista.inert=pedido.acao==='reiniciar';
   try{
    const d=await api(pedido);
    if(!ativa())return;
    exibir(d.conversas);
    erro.textContent='';
    estado.textContent=pedido.acao==='reiniciar'?'Conversa reiniciada.':'Atualizado às '+clock(Date.now()/1000);
   }catch(e){
    if(!ativa())return;
    anterior='';lista.replaceChildren();estado.textContent='';
    erro.textContent=e.message;
   }finally{
    ocupado=false;atualizar.disabled=false;lista.inert=false;
    agendar();
   }
  }
  atualizar.onclick=()=>ler();
  return ler();
 }
 async function equipe(root,api){
  const {operadores}=await api({acao:'equipe'});
  root.innerHTML=`<section class="emp-card"><h2>Usuários do projeto</h2>
   <div class="emp-people">${operadores.map(op=>`<div><span><b>${esc(op.nome)}</b> · ${papeis[op.papel]}</span><small>${op.ativo?'Ativo':'Suspenso'}</small>${op.nome===perfil.usuario?'<small>Você</small>':`<button data-usuario="${esc(op.nome)}" data-op="${op.ativo?'suspender':'reativar'}">${op.ativo?'Suspender':'Reativar'}</button>`}</div>`).join('')}</div>
  <form id="emp-revisar" hidden></form>${aviso}</section>
  <form id="emp-criar" class="emp-card" autocomplete="off"><h2>Adicionar usuário</h2>
    <div class="emp-grid">${campo('usuario','Usuário')}<label>Papel<select name="papel">${['operador','supervisor','auditor','gestor'].map(k=>`<option value="${k}">${papeis[k]}</option>`).join('')}</select></label>${senha('senha','Senha inicial')}</div>
    <p class="emp-muted">O operador solicita, o supervisor decide e o auditor confere. O gestor administra a equipe e os limites.</p>
    <button class="primary">Adicionar ao projeto</button>${aviso}</form>
  ${perfil.projeto==='administracao'?`<form id="emp-projeto" class="emp-card" autocomplete="off"><h2>Novo projeto</h2>
    <p class="emp-muted">Cada projeto tem equipe própria. Depois de criar, saia e entre com o novo acesso.</p>
    <div class="emp-grid">${campo('projeto','Projeto')}${campo('usuario','Gestor do projeto')}${senha('senha','Senha do gestor')}${senha('repetir','Confirmar senha')}</div>
    <button class="primary">Criar projeto</button>${aviso}</form>`:''}`;
  const revisao=root.querySelector('#emp-revisar');
  for(const b of root.querySelectorAll('[data-usuario]'))b.onclick=()=>{
   revisao.hidden=false;
   revisao.innerHTML=`<p>${esc(b.textContent)} o acesso de <b>${esc(b.dataset.usuario)}</b> neste projeto?</p><div class="emp-actions"><button class="primary">Confirmar</button><button type="button">Cancelar</button></div>${aviso}`;
   revisao.querySelector('[type=button]').onclick=()=>revisao.hidden=true;
   revisao.querySelector('button').focus();
   revisao.onsubmit=e=>executar(e,api,b.dataset.op,{usuario:b.dataset.usuario});
  };
  root.querySelector('#emp-criar').onsubmit=e=>executar(e,api,'criar');
  if($('emp-projeto'))$('emp-projeto').onsubmit=e=>executar(e,api,'projeto');
 }
 async function executar(e,api,acao,pedido){
  e.preventDefault();const f=e.currentTarget;if(f.inert)return;
  const dados=pedido||Object.fromEntries(new FormData(f));
  if('repetir' in dados&&dados.senha!==dados.repetir)return mostrarErro(f,Error('As senhas precisam ser iguais.'));
  delete dados.repetir;
  f.inert=true;f.querySelectorAll('input[type=password]').forEach(i=>i.value='');
  try{
   await api({acao,...dados});
   if(acao==='senha'){fechar();entrada(false,'Senha atualizada. Entre novamente.');return}
   if(acao==='projeto'){fechar();entrada(false);$('emp-login').elements.projeto.value=dados.projeto;toast('Projeto criado. Entre com o novo gestor.');return}
   abrir();toast('Equipe atualizada.');
  }catch(err){mostrarErro(f,err)}finally{f.inert=false}
 }
 async function auditoria(root,api){
  const {eventos}=await api({acao:'auditoria'});
  root.innerHTML=`<section class="emp-card"><h2>Atividade recente</h2><p class="emp-muted">Até 100 eventos deste projeto, do mais recente ao mais antigo.</p><div class="emp-table"><table><thead><tr><th>Data e hora</th><th>Usuário</th><th>Ação</th><th>Resultado</th></tr></thead><tbody>${eventos.map(e=>`<tr><td>${clock(e.instante,true)}</td><td>${esc(e.usuario)}</td><td>${esc(e.acao.replaceAll('_',' '))}</td><td>${esc(e.resultado)}</td></tr>`).join('')}</tbody></table></div></section>`;
 }
 function trocar(root,api){
  root.innerHTML=`<form class="emp-card" autocomplete="off"><h2>Alterar minha senha</h2><p class="emp-muted">Use ao menos 15 caracteres. A troca encerra a sessão deste projeto.</p>${senha('senha','Nova senha')}${senha('repetir','Repetir nova senha')}<button class="primary">Alterar e sair</button>${aviso}</form>`;
  root.querySelector('form').onsubmit=e=>executar(e,api,'senha');
 }
 async function abrir(){
  clearTimeout(avisos);
  if(!perfil){entrada();return}
  const id=++geracao,chave=token;
  const area=painel;
  $('conteudo').innerHTML=`<div class="scroll emp"><div class="emp-wrap">
   <header class="emp-title"><div><div class="emp-org">${ic('company',16)}${esc(perfil.organizacao)}</div>
    <h1>${esc(perfil.projeto)}</h1></div><div class="emp-id"><span><b>${esc(perfil.usuario)}</b><small>${papeis[perfil.papel]} · até ${clock(perfil.validade)}</small></span><button id="emp-sair">${ic('out',16)} Sair</button></div></header>
   <nav aria-label="Controles da empresa">${opcoes().map(k=>`<button data-area="${k}"${area===k?' aria-current="page"':''}>${secoes[k][0]}</button>`).join('')}</nav>
   <div id="emp-detalhes" tabindex="-1"><p role="status">Consultando projeto…</p></div></div></div>`;
  const root=$('emp-detalhes');
  $('emp-sair').onclick=()=>{fechar();entrada();$('emp-login').elements.organizacao.focus()};
  root.parentElement.onclick=e=>{
   const k=e.target.closest('[data-area]')?.dataset.area;
   if(k&&opcoes().includes(k)){painel=k;abrir();$('emp-detalhes')?.focus({preventScroll:true})}
  };
  const api=async pedido=>{
   if(id!==geracao||chave!==token)throw Error('Tela desatualizada.');
   pendentes++;
   try{
    const d=await transporte(['conversas','contas','diario','recuperacao','piloto','operacao'].includes(area)?area:'acesso',pedido,chave);
    if(id!==geracao||chave!==token)throw Error('Tela desatualizada.');
    return d;
   }finally{pendentes--}
  };
  try{
   await ({inicio:resumo,conversas,operacao:window.wolfOperacao,contas:window.wolfContas,diario:window.wolfDiario,piloto:window.wolfAprovacoes,recuperacao:window.wolfRecuperacao,equipe,auditoria,senha:trocar})[area](root,api,perfil);
  }catch(e){if(id===geracao)root.innerHTML='<p class="emp-error" role="alert">'+esc(e.message)+'</p>'}
 }
 window.addEventListener('pagehide',fechar);
 return {abrir,fechar};
})();
