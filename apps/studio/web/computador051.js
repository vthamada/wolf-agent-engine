'use strict';
const wolfComputador=(()=>{
 let timer,selected='',epoch=0;
 const action=(key,label,primary=false)=>`<button type="button" class="${primary?'primary':'secondary'}" data-computer="${key}">${label}</button>`;
 function content(){
  const list=studioGroups.catalog()?.agentes||[];
  if(!list.some(a=>a.id===selected))selected=list[0]?.id||'';
  return `<div class="scroll"><div class="inner page" id="computerPage">
   <div class="rtLine"><h1>Computador</h1>${action('stop','Pausar tudo')}</div>
   <p>Escolha o agente e autorize cada ação. Estas ferramentas não enviam conteúdo aos modelos.</p>
   ${list.length?`<label class="pcSelect">Agente<select id="pcAgent">${list.map(a=>`<option value="${esc(a.id)}" ${selected===a.id?'selected':''}>${esc(a.nome)}</option>`).join('')}</select></label>
   <div id="pcStatus" role="status"></div><div id="pcTools"><div id="pcVM"></div><div id="pcLegacy"></div></div>`:`<div class="pcEmpty">${ic('computer',40)}<h2>Crie seu primeiro agente</h2><p>Cada sessão fica vinculada ao perfil escolhido.</p>${btn('editAgent','Novo agente','plus','primary')}</div>`}
   </div></div>`;
 }
 const block=(icon,title,detail,body)=>`<section class="pcBlock"><div class="pcIcon">${ic(icon,21)}</div><div><h2>${title}</h2><p>${detail}</p>${body}</div></section>`;
 const row=buttons=>`<div class="rtActions">${buttons}</div>`;
 const apps={inicio:'Início',notas:'Notas',calculadora:'Calculadora',navegador:'Navegador'};
 function vmControls(v){
  if(v.pendente)return `<div class="vmReview"><strong>Leitura interrompida</strong>
   <p>Confira o que foi consultado antes de prosseguir. Reconhecer a interrupção libera a estação sem repetir a busca.</p>
   ${action('vm-reconcile','Reconhecer sem repetir',true)}</div>`;
  const tabs=Object.entries(apps).map(([key,label])=>
    `<button type="button" data-computer="vm-${key}" aria-pressed="${key===v.app}">${label}</button>`).join('');
  let panel='';
  if(v.app==='notas')panel=`<form id="pcVmNote" autocomplete="off">
   <label>Nota do agente<textarea name="nota" rows="4" maxlength="500" spellcheck="false">${esc(v.nota)}</textarea></label>
   <small>Até 500 caracteres. Salve antes de trocar de aplicativo. Evite informações sensíveis.</small>
   <button type="submit" class="primary">Salvar nota</button></form>`;
  if(v.app==='calculadora')panel=`<form id="pcVmCalc" autocomplete="off">
   <label>Cálculo<input name="conta" required maxlength="40" spellcheck="false" placeholder="12.5 * 4" value="${esc(v.conta)}"></label>
   <small>Use dois números e um operador (+, -, * ou /).</small>
   <button type="submit" class="primary">Calcular</button>
   ${v.resultado!==''&&v.resultado!=null?`<output>Resultado <strong>${esc(v.resultado)}</strong></output>`:''}</form>`;
  if(v.app==='navegador')panel=`<form id="pcVmSearch" autocomplete="off">
   <label>Página pública de confiança<input name="url" type="url" maxlength="1024" required placeholder="https://…" spellcheck="false"></label>
   <label>Termo de busca<input name="termo" maxlength="120" required spellcheck="false"></label>
   <small>O WOLF lê até três páginas do mesmo domínio pelo computador local, sem login. Autorize apenas páginas de consulta. O termo fica no computador.</small>
   <button type="submit" class="primary">Autorizar pesquisa</button></form>
   ${v.paginas?`<div class="vmResult" role="status"><strong>${v.encontrado?'Termo encontrado':'Termo não encontrado'}</strong>
   <small>${esc(v.titulo)} · ${esc(v.paginas)} ${v.paginas===1?'página consultada':'páginas consultadas'}</small>
   <p>${esc(v.texto)}</p></div>`:''}`;
  return `<div class="vmApps" role="group" aria-label="Aplicativos da estação">${tabs}</div>${panel}`;
 }
 function vm(v){
  if(!v)return '';
  const labels={indisponivel:'Indisponível',desligada:'Desligada',iniciando:'Iniciando…',pronta:'Pronta',processando:'Processando…',parando:'Desligando…',erro:'Verifique a estação'};
  const canStart=v.estado==='desligada'||(v.estado==='erro'&&!v.sessao);
  const canStop=v.sessao&&!['desligada','indisponivel','parando'].includes(v.estado);
  let body='';
  if(v.estado==='indisponivel')body='<p>Consulte o guia de instalação para preparar o pacote local da máquina virtual. Não há download automático.</p>';
  else if(canStart)body='<p>Uma área de trabalho Linux para o agente escolhido. Os aplicativos funcionam sem acesso direto à rede.</p>'+action('vm-open','Iniciar máquina virtual',true);
  else if(v.estado==='erro')body='<p>Desligue a estação e confira o pacote local antes de tentar novamente.</p>';
  else if(v.estado==='iniciando')body='<p>Preparando a área de trabalho. A primeira inicialização pode demorar.</p>';
  else if(v.estado==='parando')body='<p>Aguarde o encerramento da sessão.</p>';
  else {
   const nome=Object.hasOwn(apps,v.app)?apps[v.app]:'Área de trabalho';
   const revision=Number.isSafeInteger(v.versao)?`<small class="vmRevision">Versão ${v.versao}${Number.isSafeInteger(v.anterior)?' · Anterior no disco '+v.anterior:''}</small>`:'';
   body=`<div class="vmDisplay"><img id="pcVmScreen" alt="Tela Linux · ${nome}" width="800" height="480" hidden>
     <span>Aguardando a tela da estação…</span></div>`+revision+
    (v.estado==='pronta'?vmControls(v):'<p>Atualizando a estação…</p>');
  }
  return `<section class="vmPanel" aria-labelledby="pcVmTitle">
   <div class="vmBar"><h2 id="pcVmTitle">${ic('computer',21)}Máquina virtual Linux</h2>
   <span class="vmStatus${v.estado==='pronta'?' ready':''}" role="status">${esc(labels[v.estado]||'Aguardando')}</span>
   ${canStop?action('vm-stop','Desligar'):''}</div>${body}</section>`;
 }
 function frame(png){
  const img=$('pcVmScreen');
  if(!img)return;
  const data=typeof png==='string'?png:'';
  if(data.length>2100000||!/^iVBORw0KGgo[A-Za-z0-9+/]+=*$/.test(data)){
   img.hidden=true;
   img.removeAttribute('src');
   return;
  }
  const src='data:image/png;base64,'+data;
  if(img.getAttribute('src')!==src)img.src=src;
  img.hidden=false;
 }
 function web(j){
  if(!j)return `<form id="pcWeb" autocomplete="off"><label>Endereço HTTPS de confiança<input type="url" name="url" required maxlength="1024" placeholder="https://…" spellcheck="false"></label>
   <small>Janela de 10 minutos. Entre apenas no site. Não inclua senhas no endereço. Serviços que usam outros domínios podem não funcionar.</small>
   <button type="submit" class="primary">Abrir janela privada</button></form>`;
  const manual=j.estado==='manual';
  return `<b>${esc(j.origem)}</b><p>${manual?'Controle manual. Entre diretamente na janela.':'Assistência ativa. A ampliação exige um clique seu.'}</p>`+
   row((manual?action('assistir','Autorizar assistência',true):action('ampliar','Maximizar janela',true)+action('assumir','Assumir controle'))+action('fechar','Encerrar sessão'));
 }
 function editor(e){
  if(e.estado==='ocupado')return '<small>Outro agente usa a janela. Volte a ele para encerrá-la.</small>';
  if(e.estado==='encerrado')return row(action('open','Abrir rascunho'));
  const preview=e.texto?`<pre>${esc(e.texto)}</pre>`:'';
  let body='';
  if(e.estado==='confirmar'){
   const op=({escrever:'Acrescentar este texto?',desfazer:'Desfazer a última edição?',limpar:'Limpar o rascunho?'})[e.acao_pendente];
   body=`<strong>${op}</strong><small>Confirme em até 60 segundos.</small>`+(e.trecho?`<pre>${esc(e.trecho)}</pre>`:'')+row(action('confirmar','Confirmar',true)+action('cancelar','Cancelar'));
  }else if(e.estado==='manual')body=row(action('retomar','Retomar controle assistido'));
  else body=`<form id="pcText"><label>Adicionar ao rascunho<textarea name="texto" required maxlength="500" rows="3" placeholder="Até 500 caracteres"></textarea></label>
   <div class="rtActions"><button type="submit" class="primary">Revisar texto</button>${e.desfazer?action('desfazer','Desfazer'):''}${e.texto?action('limpar','Limpar'):''}</div></form>`;
  return preview+body+row((e.estado!=='manual'?action('pause','Pausar ações'):'')+action('encerrar','Descartar e fechar'));
 }
 function route(r){
  if(r.estado==='indisponivel')return '<small>Requer Node.js e o pacote verificado do Playwright Core. Consulte o guia Windows.</small>';
  if(r.estado==='fechado')return `<form id="pcRoute" autocomplete="off"><label>Portal HTTPS de confiança<input name="portal" type="url" required maxlength="1024" placeholder="https://…"></label>
   <small>Entre diretamente na nova janela. Use um site autorizado que mantenha o login no mesmo domínio.</small>
   <button type="submit" class="primary">Abrir para login</button></form>`;
  const status={abrindo:'Preparando janela…',executando:'Consultando os links autorizados…',login:'Login necessário ou redirecionamento bloqueado.',bloqueado:'Leitura bloqueada. Confira o site e o acesso.',limite:'O portal limitou as consultas. Aguarde antes de iniciar outra sessão.',alvo:'Link ausente ou ambíguo. Confira o caminho.',encontrado:'Título encontrado na última página.',ausente:'A página não apresentou um único título visível com esse nome.',interrompido:'Sessão encerrada.',incerto:'Consulta interrompida. Confira no portal antes de repetir.'};
  const plan=`<form id="pcPlan" autocomplete="off"><label>Caminhos de leitura, um por linha<textarea name="caminhos" rows="3" maxlength="724" placeholder="/relatorios&#10;/relatorios/resumo" required></textarea></label>
   <label>Título que deve aparecer no destino<input name="titulo" maxlength="100" required></label>
   <small>Após entrar, confira os caminhos. Até quatro links visíveis no mesmo domínio, sem parâmetros. Autorize apenas páginas que não alteram dados. A janela fecha ao terminar.</small>
   <button class="primary" type="submit">Autorizar e percorrer os links</button></form>`;
  return `<b>${esc(r.origem)}</b>`+(r.estado==='manual'?plan:`<p role="status">${esc(status[r.estado]||'Confira a sessão.')} ${r.total?r.passos+' de '+r.total+' etapas confirmadas.':''}</p>`)+row(action('endRoute',['manual','abrindo','executando'].includes(r.estado)?'Interromper e fechar':'Dispensar resultado'));
 }
 function reader(r){
  if(r.estado==='ocupado')return '<small>Outro agente está usando o leitor.</small>';
  if(r.estado==='encerrado')return `<form id="pcReader"><label>Texto para leitura<textarea name="documento" rows="3" required maxlength="12000" placeholder="Até 12.000 caracteres"></textarea></label>
   <button class="primary" type="submit">Abrir no leitor</button></form>`;
  return `<b>Página ${r.pagina} de ${r.paginas} · ${r.zoom}%</b>`+row((r.estado==='manual'?action('ler-retomar','Retomar assistência'):
   (r.pagina>1?action('ler-anterior','Anterior'):'')+(r.pagina<r.paginas?action('ler-proxima','Próxima'):'')+
   (r.zoom<150?action('ler-ampliar','Ampliar'):'')+(r.zoom>100?action('ler-reduzir','Reduzir'):'')+action('ler-assumir','Pausar leitor'))+action('ler-encerrar','Fechar leitor'));
 }
 function desk(w){
  if(w.estado==='aberta')return `<form id="pcNote" autocomplete="off"><label>Nota de trabalho · versão ${w.versao}<textarea rows="4" name="nota" maxlength="1000" spellcheck="false">${esc(w.texto)}</textarea></label>
   <small>Até 1.000 bytes em UTF-8. Evite dados sensíveis. Fechar mantém a nota no volume.</small>
   <div class="rtActions"><button class="primary" type="submit">Salvar no volume</button>${action('endDesk','Fechar estação')}</div></form>`;
  if(w.estado==='ocupada')return '<small>Conferindo o volume…</small>'+row(action('endDesk','Interromper'));
  const info={incerto:'Gravação incerta. Reabra a estação e confira a versão antes de salvar.',indisponivel:'Confira o Docker, a imagem e o volume conforme o guia.'};
  return (info[w.estado]?'<small>'+info[w.estado]+'</small>':'')+row(action('openDesk','Abrir ou criar estação'));
 }
 function sandbox(a){
  const r=a.resultado;
  const result=r?(r.valido?`Sintaxe válida · ${r.linhas} linha(s) · ${r.funcoes} função(ões) · ${r.classes} classe(s) · ${r.imports} importação(ões)`:`Erro de sintaxe na linha ${r.linha}, coluna ${r.coluna}.`):
   ({analisando:'Análise em andamento…',cancelado:'Análise cancelada.',incerto:'Remoção incerta. Confira o Docker antes de continuar.',indisponivel:'Confira o Docker local, a versão e a imagem indicados no guia.'})[a.estado];
  return (result?`<p role="status"><b>${esc(result)}</b></p>`:'')+(a.ativo?row(action('cancelDocker','Interromper análise')):a.estado==='incerto'?'':`<form id="pcCode" autocomplete="off">
   <label>Trecho Python<textarea name="codigo" required rows="5" spellcheck="false" maxlength="32768" placeholder="Cole o código aqui"></textarea></label>
   <small>Até 32 KiB e 4.096 linhas. Evite segredos. Requer Docker e a imagem local verificada.</small>
   <button class="primary" type="submit">Analisar no contêiner</button></form>`);
 }
 function mount(){
  clearTimeout(timer);
  const root=$('computerPage');
  const generation=++epoch;
  if(!root)return;
  let state=null,last='',lastVm='',serial=0,vmPending=false;
  function dispatchVm(acao,campos={}){
   const v=state?.vm;
   if(!active()||!v||(!v.sessao&&acao!=='abrir'))return;
   if(acao==='parar')return run('vm',{acao,sessao:v.sessao});
   if(vmPending)return;
   if(acao==='abrir')return run('vm',{acao,confirmar:true});
   if(v.estado!=='pronta'||Boolean(v.pendente)!==(acao==='conciliar'))return;
   return run('vm',{acao,sessao:v.sessao,versao:v.versao,confirmar:true,id:crypto.randomUUID(),...campos});
  }
  const active=()=>root.isConnected&&epoch===generation;
  const show=msg=>{if(active()&&$('pcStatus'))$('pcStatus').textContent=msg};
  const request=(ferramenta,pedido)=>post({agente:selected,ferramenta,pedido},'/computador');
  function paint(s){
   const prev=state;
   state=s;
   const panel=vm(s.vm);
   if(panel!==lastVm){
    const before=document.activeElement;
    const key=$('pcVM').contains(before)?before.dataset.computer:null;
    const field=before?.form?.id?.startsWith('pcVm')&&prev?.vm?.sessao===s.vm?.sessao?before:null;
    $('pcVM').innerHTML=panel;
    if(field){
     const next=$('pcVM').querySelector('[name="'+field.name+'"]');
     if(next){
      if(field.defaultValue===next.defaultValue)next.value=field.value;
      next.focus({preventScroll:true});
      if(field.selectionStart!==null)next.setSelectionRange(field.selectionStart,field.selectionEnd);
     }
    }
    if(key&&prev?.vm?.sessao===s.vm?.sessao){
     const next=Array.from($('pcVM').querySelectorAll('[data-computer]')).find(b=>b.dataset.computer===key);
     next?.focus({preventScroll:true});
    }
    lastVm=panel;
   }
   frame(s.vm?.png);
   const html=(s.roteiro?block('search','Roteiro de leitura','Faça o login em um perfil temporário e autorize uma sequência de consultas. O resultado indica se o título foi encontrado.',route(s.roteiro)):'')+
    (s.leitor?block('book','Leitor do Windows','Cada botão autoriza uma ação na janela do leitor. Sessão de até dez minutos.',reader(s.leitor)):'')+
    block('computer','Estação do agente','Guarde uma nota cifrada no disco do agente. Cada operação usa um contêiner Linux temporário sem rede. Requer Docker.',desk(s.estacao))+
    (s.navegador?block('search','Navegador','Perfil temporário separado por agente. A assistência não lê o conteúdo do site.',web(s.janela)):'')+
    (s.rascunho?block('edit','Rascunho do Windows','Controle apenas a janela do WOLF. O texto é descartado ao fechar ou após 10 minutos.',editor(s.editor)):'')+
    block('computer','Ambiente Linux','Verifique a sintaxe e a estrutura de um trecho Python sem executar o código. Contêiner descartável, sem rede ou pastas compartilhadas.',sandbox(s.ambiente));
   if(html!==last){
    const fields=Array.from($('pcLegacy').querySelectorAll('input,textarea')).filter(f=>f.name!=='nota'||(prev?.estacao.estado==='aberta'&&prev.estacao.versao===s.estacao.versao));
    const saved=fields.map(f=>[f.name,f.value,f===document.activeElement,f.selectionStart,f.selectionEnd]);
    $('pcLegacy').innerHTML=html;
    for(const [name,val,focus,start,end] of saved){
     const f=$('pcLegacy').querySelector('[name="'+name+'"]');
     if(f){f.value=val;if(focus){f.focus({preventScroll:true});if(start!==null)f.setSelectionRange(start,end)}}
    }
    last=html;
   }
  }
  async function refresh(){
   const seq=++serial;
   clearTimeout(timer);
   try{
    const s=await request('computador',{acao:'estado'});
    if(active()&&seq===serial)paint(s);
   }catch{if(active()&&seq===serial)show('Não foi possível atualizar. Confira o cadastro do agente.')}
   if(active()&&seq===serial)timer=setTimeout(refresh,['iniciando','processando','parando'].includes(state?.vm?.estado)?1000:3000);
  }
  async function run(tool,d){
   show('');
   if(tool==='vm'){
    vmPending=true;
    $('pcVM').setAttribute('aria-busy','true');
    show(d.acao==='abrir'?'Solicitando a inicialização…':d.acao==='parar'?'Solicitando o desligamento…':'Enviando ação à estação…');
   }
   if(tool==='estacao'&&d.acao!=='parar')paint({...state,estacao:{estado:'ocupada'}});
   if(tool==='ambiente'&&d.acao==='analisar')paint({...state,ambiente:{ativo:true,id:d.id,estado:'analisando'}});
   try{await request(tool,d);if(tool==='vm')show('')}
   catch(e){show(e.message)}
   if(active())await refresh();
   if(tool==='vm'&&active()){
    vmPending=false;
    $('pcVM').removeAttribute('aria-busy');
   }
  }
  root.onchange=e=>{
   if(e.target.id!=='pcAgent')return;
   selected=e.target.value;
   $('pcVM').removeAttribute('aria-busy');
   $('pcVM').replaceChildren();
   $('pcLegacy').replaceChildren();
   show('');
   mount();
  };
  root.onsubmit=e=>{
   e.preventDefault();
   const f=e.target;
   if(!state)return;
   if(f.id==='pcVmNote')return dispatchVm('anotar',{nota:f.elements.nota.value});
   if(f.id==='pcVmCalc')return dispatchVm('calcular',{conta:f.elements.conta.value.trim()});
   if(f.id==='pcVmSearch')return dispatchVm('pesquisar',{url:f.elements.url.value.trim(),termo:f.elements.termo.value.trim()});
   f.querySelector('button').disabled=true;
   if(f.id==='pcReader')run('leitor',{acao:'abrir',confirmar:true,texto:f.elements.documento.value});
   if(f.id==='pcRoute')run('roteiro',{acao:'abrir',confirmar:true,url:f.elements.portal.value.trim()});
   if(f.id==='pcPlan')run('roteiro',{acao:'consultar',confirmar:true,sessao:state.roteiro.sessao,caminhos:f.elements.caminhos.value.trim().split(/\r?\n/).map(x=>x.trim()),titulo:f.elements.titulo.value.trim()});
   if(f.id==='pcNote'){
    const texto=f.elements.nota.value;
    if(new TextEncoder().encode(texto).length>1000)show('Reduza a nota para até 1.000 bytes.');
    else run('estacao',{acao:'salvar',confirmar:true,texto,versao:state.estacao.versao,id:crypto.randomUUID()});
   }
   if(f.id==='pcWeb')run('navegador',{acao:'abrir',url:f.elements.url.value.trim(),confirmar:true});
   if(f.id==='pcCode')run('ambiente',{acao:'analisar',id:crypto.randomUUID(),codigo:f.elements.codigo.value,confirmar:true});
   if(f.id==='pcText')run('rascunho',{acao:'preparar',operacao:'escrever',trecho:f.elements.texto.value,sessao:state.editor.sessao,versao:state.editor.versao});
   setTimeout(()=>{if(f.isConnected)f.querySelector('button').disabled=false},1500);
  };
  root.onclick=async e=>{
   const k=e.target.closest('[data-computer]')?.dataset.computer;
   if(!k)return;
   if(k==='stop'){
    try{await post({acao:'parar'},'/rotinas');toast('Rotinas e assistência pausadas. Cancelamento das análises solicitado.')}
    catch(err){toast(err.message)}
    if(active()&&selected)refresh();
    return;
   }
   if(!state)return;
   if(k==='vm-open')return dispatchVm('abrir');
   if(k==='vm-stop')return dispatchVm('parar');
   if(k==='vm-reconcile')return dispatchVm('conciliar');
   if(k.startsWith('vm-')&&Object.hasOwn(apps,k.slice(3))){
    if(state.vm.app!==k.slice(3))return dispatchVm('aplicativo',{app:k.slice(3)});
    return;
   }
   const j=state.janela,r=state.editor;
   if(k==='openDesk')return run('estacao',{acao:'abrir',confirmar:true});
   if(k==='endDesk')return run('estacao',{acao:'parar'});
   if(k==='endRoute')return run('roteiro',{acao:'encerrar',sessao:state.roteiro.sessao});
   if(k.startsWith('ler-'))return run('leitor',{acao:k.slice(4),sessao:state.leitor.sessao,versao:state.leitor.versao,confirmar:true});
   if(k==='cancelDocker')return run('ambiente',{acao:'cancelar',id:state.ambiente.id});
   if(['assistir','assumir','fechar','ampliar'].includes(k))return run('navegador',{acao:k,sessao:j.sessao,...(['assumir','fechar'].includes(k)?{}:{versao:j.versao,confirmar:true})});
   if(k==='open')return run('rascunho',{acao:'abrir',confirmar:true});
   const d={sessao:r.sessao,versao:r.versao};
   if(['desfazer','limpar'].includes(k))return run('rascunho',{...d,acao:'preparar',operacao:k});
   run('rascunho',{...d,acao:k==='pause'?'assumir':k,...(k==='confirmar'?{confirmar:true}:{})});
  };
  if(selected)refresh();
 }
 return {content,mount};
})();
