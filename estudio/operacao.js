'use strict';
window.wolfOperacao=async function(root,api,{papel}){
 const nomes={sem_avaliacao:'Sem avaliação empresarial',treinamento:'Treinamento',preparada:'Etapa preparada',
  observacao:'Percurso em andamento',observada:'Aguardando conferência',conferida:'Aguardando auditoria',
  auditada:'Aguardando decisão',piloto:'Piloto aceito',concluida:'Avaliação concluída',
  suspensa:'Etapa suspensa',incidente:'Incidente aberto',corrigir:'Correção solicitada',
  interromper:'Piloto interrompido',cadastro_alterado:'Etapa desatualizada'};
 const kpi=(nome,valor)=>`<div class="emp-kpi"><small>${nome}</small><strong>${esc(String(valor))}</strong></div>`;
 async function atualizar(pedido){
  root.inert=true;
  try{mostrar(await api(pedido))}
  catch(err){root.innerHTML='<section class="emp-card"><p role="alert" class="emp-error">'+esc(err.message)+'</p><button data-consultar>Consultar estado</button></section>'}
  finally{root.inert=false}
 }
 function mostrar(r){
  const ativo=r.liberado, emUso=!!r.versao;
  const titulo=nomes[r.estado]||'Confira a avaliação';
  const aviso=emUso?(ativo?
   'Somente os operadores selecionados podem fazer novos envios por assinatura neste projeto.':
   'Novos envios por assinatura estão bloqueados neste projeto. Os recibos continuam disponíveis.'):
   'Os vínculos e limites do projeto continuam valendo. Para controlar quem pode enviar por etapa, prepare uma avaliação empresarial em Homologação.';
  const prazo=r.estado==='incidente'?r.parada+r.metas.rto_s-r.agora:null;
  let corpo=`<section class="emp-card" data-operacao="${esc(r.estado)}">
    <div class="emp-actions"><h2>${titulo}</h2><button data-consultar>Atualizar</button></div>
    ${r.estado==='cadastro_alterado'?'<p>O cadastro, o diário ou a instalação mudou. Confira a equipe, a versão instalada e o diário antes de uma nova avaliação.</p>':''}
    <p class="emp-hint">${aviso}</p>
    ${prazo!==null?`<p role="alert" class="emp-error">Alerta de ${esc(r.alerta)} · ${prazo<0?'Prazo de recuperação excedido em '+(-prazo):'Prazo restante de '+prazo} s na última consulta. Acione o plantão e registre a recuperação em Homologação.</p>`:''}
    ${emUso?`<div class="emp-grid">${kpi('Alcance autorizado',r.percentual+'%')}${kpi('Operadores liberados',r.alcance+' de '+r.total)}${kpi('Máximo nesta etapa',r.limite)}</div>
    <p>Revisão <code>${esc(r.revisao)}</code> · Evento ${r.versao}</p>
    ${r.instalacao?`<p>Instalação verificada <code>${esc(r.instalacao.slice(0,12))}</code></p>`:''}
    ${r.observacao_ate?`<p>Observação mínima até ${esc(new Date(r.observacao_ate*1000).toLocaleString('pt-BR'))}. Para ampliar, todos os selecionados precisam ter um envio confirmado nesta etapa.</p>`:''}
    ${r.medicao?`<div class="emp-grid">${kpi('Operadores com uso confirmado',r.medicao.observados+' de '+r.alcance)}${kpi('Recibos pendentes no projeto',r.medicao.pendentes)}${kpi('Desfecho incerto',r.medicao.incertas)}</div>
     ${r.medicao.pendentes?'<p role="alert" class="emp-error">A ampliação está bloqueada. Aguarde o fim dos envios e confira os recibos incertos antes de qualquer nova tentativa.</p>':''}`:
     r.medicao===null?'<p role="alert">Medição indisponível. Confira o livro de consumo antes de ampliar a etapa.</p>':''}
    ${r.incluidos?`<p>Operadores incluídos · ${r.incluidos.map(esc).join(', ')}</p>`:''}
    ${ativo&&papel==='operador'?'<p>'+(r.selecionado?'Seu acesso foi incluído nesta etapa.':'Seu acesso ficou fora desta etapa.')+'</p>':''}
    ${r.limite===0?'<p>O percentual autorizado ainda não cobre um operador inteiro. Revise o alcance com o responsável antes de prosseguir.</p>':''}
    <h3>Metas do projeto</h3><div class="emp-grid">${kpi('Disponibilidade mínima',(r.metas.disponibilidade_bp/100).toLocaleString('pt-BR')+'%')}${kpi('Recuperação em até',r.metas.rto_s+' s')}${kpi('Perda máxima',r.metas.rpo_s+' s')}</div>`:''}
   </section>`;
  if(r.pode_liberar)corpo+=`<form class="emp-card"><h3>Liberar operadores</h3>
    <p>Selecione até ${r.limite}. A lista vale para esta etapa. Mudanças na equipe exigem nova avaliação.</p>
    <div class="emp-grid">${r.operadores.map(n=>`<label><input type="checkbox" name="operador" value="${esc(n)}">${esc(n)}</label>`).join('')}</div>
    <label><input required type="checkbox">Conferi a revisão, os responsáveis, o suporte e o procedimento de interrupção.</label>
    <div class="emp-actions"><button class="primary" disabled>Confirmar liberação</button><output aria-live="polite"></output></div></form>`;
  root.innerHTML=corpo+`<section class="emp-card"><h3>Como interromper</h3>
    <p>Em Homologação, registre um incidente ou solicite a suspensão ao supervisor. Consulte os recibos antes de repetir um pedido. A interrupção não cancela chamadas em andamento, agendas ou conversas individuais.</p>
    <button data-area="diario">Abrir homologação</button></section>`;
  const form=root.querySelector('form');
  if(!form)return;
  const lista=()=>new FormData(form).getAll('operador');
  form.onchange=()=>{
   const n=lista().length;
   form.querySelector('output').textContent=n+' de '+r.limite;
   form.querySelector('button').disabled=!n||n>r.limite||!form.checkValidity();
  };
  form.onsubmit=e=>{
   e.preventDefault();
   if(!root.inert&&form.checkValidity()&&lista().length&&lista().length<=r.limite)
    atualizar({acao:'liberar',versao:r.versao,revisao:r.revisao,operadores:lista(),confirmar:true});
  };
 }
 root.onclick=e=>{if(!root.inert&&e.target.closest('[data-consultar]'))atualizar({acao:'estado'})};
 await atualizar({acao:'estado'});
};
