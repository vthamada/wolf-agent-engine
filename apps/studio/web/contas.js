'use strict';

window.wolfContas = async function(root, api, sessao) {
 const gestor = sessao.papel === 'gestor', operador = sessao.papel === 'operador';
 const supervisor = sessao.papel === 'supervisor', auditor = sessao.papel === 'auditor';
 const global = sessao.projeto === 'administracao';
 const $ = id => root.querySelector('#ct-' + id);
 const campo = (id, nome, attrs='') =>
  `<label>${nome}<input id="ct-${id}" autocomplete="off" spellcheck="false" ${attrs}></label>`;
 const codigo = (id, nome, exemplo) => campo(id, nome, `maxlength="80" placeholder="${exemplo}" required pattern="[a-z0-9][a-z0-9._\\-]{0,79}"`);
 const numero = (id, nome, min=0, max=1e12, valor='') =>
  campo(id, nome, `type="number" min="${min}" max="${max}" step="1" value="${valor}"`);
 const lista = (id, nome, opcoes) => `<label>${nome}<select id="ct-${id}">${Object.entries(opcoes)
   .map(([k,v])=>`<option value="${esc(k)}">${esc(v)}</option>`).join('')}</select></label>`;
 const botao = (id, titulo, classe='') => `<button type="button" id="ct-${id}" class="${classe}">${titulo}</button>`;
 const confirmar = (id, titulo) => `<label><input type="checkbox" autocomplete="off" id="ct-${id}"> ${titulo}</label>`;
 const controles = html => `<div class="emp-actions">${html}</div>`;
 const grade = html => `<div class="emp-grid">${html}</div>`;
 const dica = html => `<p class="emp-muted">${html}</p>`;
 const card = (id, nome, html, oculto=false) => `<section id="ct-${id}" class="emp-card" ${oculto?'hidden':''}><h3>${nome}</h3>${html}</section>`;
 const digest = (id, nome) => campo(id, nome, 'required minlength="64" maxlength="64" pattern="[0-9a-f]{64}" placeholder="64 caracteres hexadecimais"');
 const par = () => ({grupo:ler('grupo'), agente:ler('agente')});
 const turno = () => ({...par(), missao:ler('missao'), chave:ler('chave')});
 const provedores = {codex:'Codex', 'claude-code':'Claude Code'};
 const periodos = {dia:'Dia', semana:'Semana', mes:'Mês'};
 const estados = {livre:'Sem vínculo', pendente:'Aguardando revisão', ativa:'Ativa', revogada:'Revogada', expirada:'Expirada',
  reservada:'Reservada', enviada:'Enviada', confirmada:'Confirmada', cancelada:'Cancelada', incerta:'Incerta', conciliada:'Conciliada'};
 const n = v => Number.isSafeInteger(v) ? v.toLocaleString('pt-BR') : '—';
 const quantidade = (v, singular, plural) => n(v)+' '+(v===1 ? singular : plural);
 const usd = v => v == null ? '—' : (v/1e6).toLocaleString('pt-BR',{style:'currency',currency:'USD',maximumFractionDigits:6});
 const metrica = (nome, valor) => `<div class="emp-kpi"><small>${esc(nome)}</small><strong>${esc(valor)}</strong></div>`;
 const aviso = '<p id="ct-aviso" role="status" aria-live="polite"></p>';
 const financeiro = gestor || auditor;
 const limites = gestor ? `
  <h3>Definir limite</h3>
  ${dica('O limite substitui o anterior no período e no recorte escolhidos. Zero turnos bloqueia envios. Campos opcionais vazios removem os respectivos tetos.')}
  ${grade(lista('periodo','Período',periodos)+numero('turnos','Turnos')+
     numero('tokens','Tokens · opcional')+numero('micros','Milionésimos de US$ · opcional'))}
  ${dica('O teto financeiro restringe rotas com preço conhecido. Para assinaturas, limite turnos e tokens. O provedor pode medir mais tokens que a reserva.')}
  ${confirmar('confirmar-limite','Conferi o recorte e autorizo substituir os limites deste período.')}
  ${controles(botao('limitar','Salvar limite','primary'))}` : '';
 const consumo = financeiro ? card('financeiro',global?'Consumo da organização':'Consumo do projeto',`
  ${global ? dica('Totais e limites de todos os projetos da organização. Para um recorte específico, entre no respectivo projeto.') :
   dica('Sem filtros, o limite vale para o projeto. Preencha apenas os filtros que devem ser combinados.')+
   grade(['grupo','agente','missao','dispositivo'].map((k,i)=>campo('f-'+k,['Grupo','Agente','Missão','Dispositivo'][i],
    'maxlength="80" placeholder="Todos" pattern="[a-z0-9][a-z0-9._\\-]{0,79}"')).join(''))}
  ${controles(botao('consumo','Ver consumo','primary'))}
  <div id="ct-resumo"></div>${limites}`) : '';
 const franquias = financeiro ? card('franquias-projeto','Franquias por agente',
  dica('Veja as últimas verificações feitas pelos titulares deste projeto. A lista é local e independe dos filtros de consumo.')+
  controles(botao('franquias','Consultar medições locais'))+'<div id="ct-medicoes"></div>') : '';
 const vinculo = card('vinculo','Conta do agente',
  dica('Informe os identificadores do projeto com letras minúsculas, números, ponto, hífen ou sublinhado.')+
  grade(codigo('grupo','Grupo','equipe')+codigo('agente','Agente','lia'))+
  controles(botao('estado','Consultar vínculo','primary'))+'<div id="ct-rota"></div>');
 const proposta = operador ? card('nova','Propor assinatura',`
   ${dica('Use a conta ativa do titular no cliente oficial. Buscar modelos ou propor o vínculo consulta o cliente, sem enviar mensagens. Apenas Codex e Claude Code permitem verificar o titular nesta modalidade.')}
   ${grade(lista('provedor','Provedor',provedores)+campo('modelo','Modelo','required list="ct-catalogo" placeholder="Identificador do modelo" maxlength="80"'))}
   <datalist id="ct-catalogo"></datalist>
   ${controles(botao('modelos','Buscar modelos no cliente'))}
   ${grade(campo('conta','Referência da conta','required pattern="ref-[a-f0-9]{16}" maxlength="20" placeholder="ref-0123456789abcdef"')+
     numero('dias','Validade em dias',1,31,7)+numero('capacidade','Complexidade aceita · 1 a 5',1,5,3)+numero('qualidade','Qualidade declarada · 0 a 100',0,100,75))}
   ${dica('Use uma referência interna com prefixo ref- e 16 caracteres hexadecimais. Nunca informe e-mail, senha ou chave de API.')}
   ${confirmar('confirmar-proposta','Autorizo consultar o cliente e submeter esta conta à supervisão.')}
   ${controles(botao('propor','Propor vínculo','primary'))}`, true) : '';
 const revisao = supervisor ?
   card('revisar','Revisão da conta',digest('evidencia','SHA-256 do comprovante de titularidade')+
    confirmar('confirmar-revisao','Conferi a autorização e a titularidade. Autorizo verificar a conta no cliente oficial.')+
    controles(botao('atestar','Aprovar vínculo','primary')), true)+
   card('cancelar','Revogação',confirmar('confirmar-revogacao','Quero impedir novos envios e leituras com esta conta.')+
    controles(botao('revogar','Revogar vínculo','danger')), true) : '';
 const envio = operador ? `
   ${confirmar('mostrar','Exibir a resposta nesta tela privada.')}
   ${controles(botao('consultar','Consultar recibo local'))}
   <div id="ct-recebido"></div>
   <details><summary>Enviar uma mensagem pública</summary><div>
    ${dica('Este envio usa a assinatura. Salve os identificadores da missão e da etapa para recuperar o recibo. Não altere a chave para repetir um envio incerto.')}
    ${grade(codigo('dispositivo','Dispositivo','estacao-1')+numero('teto','Reserva de tokens',1)+
       numero('complexidade','Complexidade · 1 a 5',1,5,1)+numero('minimo','Qualidade mínima · 0 a 100',0,100,0))}
    <label>Texto público<textarea id="ct-texto" maxlength="12000" required spellcheck="false" autocomplete="off" rows="4"></textarea></label>
    ${confirmar('sem-excedente','Conferi que créditos extras estão desativados.')}
    ${confirmar('confirmar-envio','Autorizo um envio pela assinatura exibida. O texto contém apenas dados públicos.')}
    ${controles(botao('enviar','Enviar pela assinatura','primary'))}
   </div></details>` : '';
 const auditoria = auditor ? controles(botao('recibo','Localizar recibo'))+'<div id="ct-recebido"></div>'+
  card('acerto','Conciliar com extrato',
   dica('Use a revisão do recibo original. Sem valor comprovado, mantenha a pendência. Um valor zero precisa de comprovação. A conciliação não reenvia a mensagem.')+
   digest('referencia','SHA-256 da referência do lançamento')+
   grade(numero('pago','Custo em milionésimos de US$')+numero('medidos','Tokens medidos · opcional'))+
   confirmar('confirmar-acerto','Conferi a referência e o valor no extrato do provedor.')+
   controles(botao('conciliar','Registrar conciliação','primary')),true) : '';
 const despachar = operador || auditor ? card('turno',operador?'Turno por assinatura':'Recibo da missão',
   grade(codigo('missao','Missão','lote-1')+codigo('chave','Chave da etapa','passo-1'))+envio+auditoria,operador) : '';
 root.innerHTML = `<div id="ct-painel">${aviso}${consumo}${franquias}${vinculo}${proposta}${revisao}${despachar}</div>`;
 const painel = $('painel');
 let conta, recibo, ocupado = false;
 function ler(id, opcional=false) {
  const el = $(id);
  if (!el.checkValidity() || (!opcional && !el.value.trim())) {
   el.focus();
   el.reportValidity();
   throw new Error('Confira o campo “'+el.labels[0].firstChild.textContent.trim()+'”.');
  }
  return el.type==='number' ? (el.value==='' ? null : el.valueAsNumber) : el.value.trim();
 }
 function exigir(id) {
  if (!$(id).checked) {
   $(id).focus();
   throw new Error('Confira e marque a confirmação necessária.');
  }
  return true;
 }
 function ocultar(id, sim) {
  if ($(id)) $(id).hidden = sim;
 }
 function avisar(msg, erro=false) {
  const alvo = $('aviso');
  alvo.className = erro ? 'emp-error' : 'emp-ok';
  alvo.textContent = msg;
 }
 function limparTurno() {
  recibo = null;
  if ($('recebido')) $('recebido').replaceChildren();
  ocultar('acerto', true);
  for (const id of ['referencia','pago','medidos']) if ($(id)) $(id).value='';
 }
 function limparVinculo() {
  conta = null;
  $('rota').replaceChildren();
  for (const id of ['nova','revisar','cancelar']) ocultar(id, true);
  if (operador) {
   $('texto').value='';
   ocultar('turno',true);
  }
  if ($('evidencia')) $('evidencia').value='';
  limparTurno();
 }
 function apresentar(r) {
  conta = r;
  const c = r.rota;
  $('rota').innerHTML = grade(metrica('Vínculo',estados[r.estado])+metrica('Revisão',r.versao)+
   (c ? metrica('Provedor',provedores[c.provedor]||c.provedor)+metrica('Modelo',c.modelo)+
    metrica('Referência',c.conta)+metrica('Modalidade',c.modalidade)+
    metrica('Válido até',r.validade ? new Date(r.validade*1000).toLocaleString('pt-BR'):'—')+
    metrica('Complexidade máxima',c.capacidade)+metrica('Qualidade declarada',c.qualidade) : ''))+
    (c ? dica('Informações locais. A disponibilidade da assinatura é verificada no envio.') : '')+
    (operador && r.estado==='ativa' && c?.modalidade==='assinatura' ?
     dica('A verificação salva a última medição para o gestor e o auditor deste projeto. Nenhuma mensagem será enviada.')+
     controles(botao('verificar','Verificar titular e franquia no cliente'))+'<div id="ct-saldo"></div>' : '');
  ocultar('nova',r.estado==='ativa');
  ocultar('revisar',r.estado!=='pendente');
  ocultar('cancelar',!['ativa','pendente'].includes(r.estado));
  if (operador) ocultar('turno',r.estado!=='ativa' || c?.modalidade!=='assinatura' ||
     !['codex','claude-code'].includes(c?.provedor));
 }
 function apresentarUso(resumo) {
  const saldos = resumo.disponiveis;
  $('resumo').innerHTML = grade(metrica('Turnos disponíveis',n(saldos.turnos))+
   metrica('Tokens disponíveis',n(saldos.tokens))+metrica('Saldo financeiro',usd(saldos.micros)))+
   dica('Estes saldos são do WOLF. Prevalece o menor teto aplicável. Um traço indica medição ou limite ausente.')+
   grade(Object.entries(periodos).map(([k,t])=>{
    const p=resumo.periodos[k];
    return `<div><h3>${t}</h3>`+
      `<p>${quantidade(p.turnos,'turno','turnos')} · ${quantidade(p.reservas,'reserva','reservas')} · ${n(p.enviadas)} em curso · ${quantidade(p.incertas,'incerto','incertos')}</p>`+
      `<p>${quantidade(p.tokens_medidos,'token medido','tokens medidos')} · ${quantidade(p.tokens_comprometidos,'comprometido','comprometidos')} · ${n(p.sem_medicao)} sem medição</p>`+
      `<p>${usd(p.micros_comprovados)} comprovados · ${n(p.sem_extrato)} sem extrato</p>`+
      (p.acima_reserva?`<p class="emp-error" role="alert">${quantidade(p.acima_reserva,'turno acima da reserva','turnos acima da reserva')} · ${n(p.tokens_excedentes)} tokens excedentes. Revise os limites antes do próximo envio.</p>`:'')+
      (p.acima_estimativa?`<p class="emp-error" role="alert">APIs · ${usd(p.micros_excedentes)} acima das estimativas em ${n(p.acima_estimativa)} cobranças.</p>`:'')+
      dica('Início em '+new Date(p.inicio_utc*1000).toLocaleString('pt-BR',{timeZone:'UTC'})+' UTC')+'</div>';
   }).join(''));
 }
 function apresentarFranquias(r) {
  const estadosConsulta = {falha:'Verificação inconclusiva', sem_medicao:'Cliente sem medição',
   atividade:'Há atividade no projeto', antiga:'Medição antiga'};
  const hora = t => new Date(t*1000).toLocaleString('pt-BR');
  const conteudo = $('medicoes');
  conteudo.innerHTML = dica('Consulta local em '+hora(r.instante)+'. Até '+r.maximo+' vínculos consultados neste projeto. A lista omite vínculos sem verificação, vencidos ou revogados.')+
   (r.limite_geral?'':'<p class="emp-error">O gestor precisa definir o limite geral da organização antes dos envios.</p>')+
   (r.vinculos.length ? grade(r.vinculos.map((v,i)=>{
    const janela = v.percentuais_livres?.map((p,j)=>'Janela '+(j+1)+' · '+p+'% livres').join(' / ');
    return `<div class="emp-kpi">
      <small>${esc(v.grupo)} · ${esc(v.agente)} · revisão ${n(v.versao)}</small>
      <b>${esc(provedores[v.provedor])} · ${esc(v.modelo)}</b>
      <small>${esc(v.conta)}</small>
      <p id="ct-medicao-${i}">${esc(janela || estadosConsulta[v.estado])}</p>
      <small>Verificação em ${hora(v.instante)}</small>
      <p>Saldo WOLF · ${quantidade(v.turnos,'turno','turnos')} · ${quantidade(v.tokens,'token','tokens')}</p>
     </div>`;
   }).join('')) : dica('Nenhuma consulta disponível. O titular pode verificar a franquia em Conta do agente.'))+
   dica('Os limites de missão e dispositivo podem reduzir estes saldos. Uma mesma conta ou limite pode atender a vários agentes. Não some os saldos dos cartões. Percentuais expiram em cinco minutos. Atualize a lista após cada operação.');
  r.vinculos.forEach((v,i)=>{
   if(v.estado==='recente') {
    const el=$('medicao-'+i);
    setTimeout(()=>{if(el.isConnected)el.textContent=estadosConsulta.antiga}, Math.max(0,300+v.instante-r.instante)*1000);
   }
  });
 }
 function apresentarRecibo(r) {
  recibo = r;
  const pendente = ['incerta','enviada','reservada'].includes(r.estado);
  $('recebido').innerHTML = grade(metrica('Situação',estados[r.estado]||r.estado)+metrica('Tokens',n(r.tokens))+
    metrica('Custo comprovado',usd(r.pago))+metrica('Revisão',r.politica)+metrica('Referência',r.conta)+
    metrica('Provedor',provedores[r.provedor]||r.provedor)+metrica('Modelo',r.modelo))+
   (pendente ? dica('Consulte a mesma chave. Se o envio permanecer incerto, peça a conciliação ao auditor.') : '');
  if (r.texto) {
   const resposta=document.createElement('p');
   resposta.textContent=r.texto;
   $('recebido').append(resposta);
   delete r.texto;
  }
  ocultar('acerto',!['incerta','confirmada'].includes(r.estado));
 }
 function filtro() {
  const f={};
  if (!global) for(const k of ['grupo','agente','missao','dispositivo']) {
   const valor=ler('f-'+k,true);
   if(valor) f[k]=valor;
  }
  return f;
 }
 function pedido(acao) {
  switch(acao) {
   case 'franquias': return {acao};
   case 'estado': return {acao,...par()};
   case 'verificar': return {acao,...par(),versao:conta.versao,confirmar:true};
   case 'consumo': return {acao,filtro:filtro()};
   case 'limitar': return {acao, filtro:filtro(), periodo:ler('periodo'), turnos:ler('turnos'),
     tokens:ler('tokens',true), micros:ler('micros',true), confirmar:exigir('confirmar-limite')};
   case 'modelos': return {acao, provedor:ler('provedor'), confirmar:true};
   case 'propor': return {acao,...par(),versao:conta.versao, provedor:ler('provedor'), modelo:ler('modelo'),
     conta:ler('conta'), capacidade:ler('capacidade'), qualidade:ler('qualidade'), dias:ler('dias'),
     confirmar:exigir('confirmar-proposta')};
   case 'atestar': return {acao,...par(),versao:conta.versao, evidencia:ler('evidencia'), confirmar:exigir('confirmar-revisao')};
   case 'revogar': return {acao,...par(),versao:conta.versao, confirmar:exigir('confirmar-revogacao')};
   case 'recibo': return {acao,...turno()};
   case 'consultar': return {acao,...turno(),versao:conta.versao, mostrar:$('mostrar').checked};
   case 'enviar': return {acao,...turno(),versao:conta.versao, mostrar:$('mostrar').checked, dispositivo:ler('dispositivo'),
     teto:ler('teto'), complexidade:ler('complexidade'), qualidade:ler('minimo'), texto:ler('texto'),
     sem_excedente:exigir('sem-excedente'), confirmar:exigir('confirmar-envio')};
   case 'conciliar': return {acao,...turno(),versao:recibo.politica, conta:recibo.conta, provedor:recibo.provedor,
     referencia:ler('referencia'), micros:ler('pago'), tokens:ler('medidos',true), confirmar:exigir('confirmar-acerto')};
   default: throw new Error('Ação indisponível.');
  }
 }
 function desmarcar() {
  for(const campo of painel.querySelectorAll('input[type=checkbox]')) campo.checked=false;
 }
 painel.addEventListener('input',e=>{
  const id=e.target.id.slice(3);
  $('aviso').textContent='';
  if(e.target.type!=='checkbox') desmarcar();
  if(['grupo','agente'].includes(id)) limparVinculo();
  if(['missao','chave'].includes(id)) limparTurno();
  if(id==='mostrar' && !$('mostrar').checked) limparTurno();
  if(id.startsWith('f-')) $('resumo').replaceChildren();
  if(id==='provedor') {
   $('modelo').value='';
   $('catalogo').replaceChildren();
  }
 });
 painel.addEventListener('click', async e=>{
  const botao=e.target.closest('button');
  if(!botao || ocupado) return;
  const acao=botao.id.slice(3);
  let p;
  const secao=botao.closest('section');
  botao.closest('.emp-actions').after($('aviso'));
  try { p=pedido(acao); }
  catch(err) { avisar(err.message,true); return; }
  const campos=[...painel.querySelectorAll('input,select,textarea,button')].filter(el=>!el.disabled);
  ocupado=true;
  for(const el of campos) el.disabled=true;
  desmarcar();
  if(acao==='enviar') $('texto').value='';
  if(['enviar','consultar','recibo','conciliar'].includes(acao)) limparTurno();
  if(['estado','atestar','propor','revogar'].includes(acao)) limparVinculo();
  if(['consumo','limitar'].includes(acao)) $('resumo').replaceChildren();
  if(acao==='verificar'||acao==='enviar') $('saldo')?.replaceChildren();
  if(['franquias','limitar','conciliar'].includes(acao)) $('medicoes').replaceChildren();
  if(secao.closest('[hidden]')) (acao==='conciliar'?$('turno'):$('vinculo')).append($('aviso'));
  avisar(acao==='enviar'?'Aguardando o cliente da assinatura…':'Consultando…');
  try {
   let r=await api(p);
   if($('painel')!==painel) return;
   if(['atestar','propor','revogar'].includes(acao)) {
    r=await api({acao:'estado',grupo:p.grupo,agente:p.agente});
    if($('painel')!==painel) return;
   }
   if(['estado','atestar','propor','revogar'].includes(acao)) {
    apresentar(r);
    avisar('Vínculo consultado. '+estados[r.estado]+'.');
   } else if(acao==='franquias') {
    apresentarFranquias(r);
    avisar('Medições locais consultadas.');
   } else if(acao==='verificar') {
    $('saldo').innerHTML=(r.percentuais_livres
      ?grade(r.percentuais_livres.map((v,i)=>metrica('Franquia livre · janela '+(i+1),v+'%')).join(''))
      :dica('Percentuais de franquia não informados pelo cliente.'))+
     dica('Consulta em '+new Date(r.instante*1000).toLocaleString('pt-BR')+'. Estes percentuais não representam saldo em dinheiro nem garantem ausência de excedentes.');
    const saldo=$('saldo'), conteudo=saldo.firstChild;
    if(r.percentuais_livres)setTimeout(()=>{
     if(saldo.isConnected && saldo.firstChild===conteudo)saldo.textContent='Medição antiga. Verifique novamente.';
    },300000);
    avisar('Titular e modalidade verificados sem enviar mensagem.');
   } else if(acao==='modelos') {
    $('catalogo').replaceChildren(...r.modelos.map(m=>new Option(m,m)));
    $('modelo').value=r.modelos[0];
    avisar('Modelos disponíveis no campo Modelo. Confira sua escolha antes de propor.');
   } else if(acao==='limitar' || acao==='consumo') {
    apresentarUso(r);
    avisar(acao==='limitar'?'Limite salvo.':'Consumo atualizado.');
   } else {
    apresentarRecibo(r);
    avisar('Situação do turno · '+(estados[r.estado]||r.estado), r.estado==='incerta');
   }
  } catch {
   if($('painel')!==painel) return;
   avisar(acao==='enviar'?'Envio sem confirmação. Consulte o recibo pela mesma chave antes de qualquer nova tentativa.':
    'Operação indisponível. Confira o papel, os identificadores e o estado atual antes de tentar novamente.', true);
  } finally {
   ocupado=false;
   for(const el of campos) el.disabled=false;
   if($('painel')===painel) {
    const alvo=botao.closest('[hidden]') ? $('aviso') : botao;
    alvo.tabIndex=alvo===botao ? 0 : -1;
    alvo.focus({preventScroll:true});
    $('aviso').scrollIntoView({block:'nearest'});
   }
  }
 });
};
