'use strict';
window.wolfAprovacoes=async function(root,api,{papel}){
 const campos={estoque:'Estoque',preco_centavos:'Preço em centavos',publicado:'Publicação'};
 const nomes={preparar:'Preparar piloto',validar:'Validar treinamento',liberar:'Liberar simulação',suspender:'Suspender piloto',
  propor:'Propor mudança',aprovar:'Aprovar',recusar:'Recusar',aplicar:'Aplicar na cópia',conferir:'Conferir resultado',reverter:'Propor reversão'};
 const fases={desativado:'Desativado',treinamento:'Em treinamento',revisado:'Revisado',simulacao:'Em simulação',suspenso:'Suspenso'};
 const fluxos={gestor:{desativado:'preparar',suspenso:'preparar'},auditor:{treinamento:'validar'},supervisor:{revisado:'liberar'}};
 const valor=(k,v)=>k==='publicado'?(v?'Publicado':'Não publicado'):String(v);
 const botao=(a,i='')=>`<button type="button" data-piloto="${a}" data-linha="${i}">${nomes[a]}</button>`;
 let estado,pendente=false;
 function acoes(p,i){
  if(papel==='auditor'&&p.estado==='aplicada')return botao('conferir',i);
  if(estado.estado!=='simulacao')return '';
  if(papel==='operador'&&p.estado==='conferida')return botao('reverter',i);
  if(papel==='operador'&&p.estado==='aprovada'&&p.validade>Date.now()/1000)return botao('aplicar',i);
  if(papel==='supervisor'&&p.estado==='proposta')return botao('aprovar',i)+botao('recusar',i);
  if(papel==='supervisor'&&p.estado==='aprovada')return botao('recusar',i);
  return '';
 }
 const detalhe=p=>`${esc(p.codigo)} · ${campos[p.campo]} · ${valor(p.campo,p.anterior)} → ${valor(p.campo,p.novo)}`;
 const codigo='<label>Código único<input name="codigo" pattern="[a-z][a-z0-9\\-]{0,47}" maxlength="48" placeholder="ajuste-01" required></label>';
 function render(d){
  estado=d;
  const etapa=fluxos[papel]?.[d.estado];
  root.innerHTML=`<section class="emp-card"><h2>Aprovações · ${fases[d.estado]}</h2>
    <p class="emp-muted">Somente dados fictícios. A cópia local não altera anúncios nem envia alterações aos canais.</p>
    <div class="emp-grid">${Object.entries(campos).map(([k,v])=>`<div class="emp-kpi"><small>${v}</small><strong>${valor(k,d.copia[k])}</strong></div>`).join('')}</div>
    <p>O gestor prepara, o auditor valida e o supervisor libera o exercício. Cada alteração precisa de uma aprovação separada, válida por cinco minutos.</p>
    <div class="emp-actions">${etapa?botao(etapa):''}${papel==='supervisor'&&!['desativado','suspenso'].includes(d.estado)?botao('suspender'):''}<button type="button" data-reler>Atualizar</button></div>
   </section>
   ${papel==='operador'&&d.estado==='simulacao'?`<form class="emp-card" data-proposta><h3>Nova proposta</h3><div class="emp-grid">${codigo}<label>Campo<select name="campo">${Object.entries(campos).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('')}</select></label><label>Novo valor<input name="novo" type="number" min="0" max="1000000" step="1" required></label></div><p class="emp-muted">Preço em centavos, maior que zero. Para publicação, use 0 para ocultar ou 1 para publicar.</p><button>Revisar proposta</button></form>`:''}
   <form class="emp-card" hidden data-revisao></form>
   <section class="emp-card"><h3>Últimas propostas</h3>
   ${d.propostas.map((p,i)=>`<div><b>${detalhe(p)}</b><p>${esc(p.estado)} · revisão ${p.revisao}${p.validade&&p.estado==='aprovada'?' · até '+clock(p.validade,true):''}</p>${p.recibo?'<small>Recibo '+esc(p.recibo)+'</small>':''}<div class="emp-actions">${acoes(p,i)}</div></div>`).join('')||'<p class="emp-muted">Nenhuma proposta registrada.</p>'}
   </section>`;
  const f=root.querySelector('[data-proposta]');
  if(f)f.onsubmit=e=>{
   e.preventDefault();
   const p=Object.fromEntries(new FormData(f));p.novo=Number(p.novo);
   revisar({acao:'propor',...p},detalhe({...p,anterior:d.copia[p.campo]}));
  };
 }
 function revisar(pedido,texto){
  const form=root.querySelector('[data-revisao]');
  form.hidden=false;
  form.innerHTML=`<h3>${nomes[pedido.acao]}</h3><p>${texto}</p>${pedido.acao==='reverter'?codigo:''}
   <div class="emp-actions"><button class="primary">Confirmar</button><button type="button" data-cancelar>Cancelar</button></div><p class="emp-error" role="alert"></p>`;
  form.querySelector('[data-cancelar]').onclick=()=>{form.hidden=true};
  form.onsubmit=async e=>{
   e.preventDefault();if(pendente)return;pendente=true;
   const corpo={...pedido,...Object.fromEntries(new FormData(form))};
   form.inert=true;
   try{render(await api(corpo))}
   catch(err){form.querySelector('[role=alert]').textContent=err.message}
   finally{pendente=false;form.inert=false}
  };
  form.querySelector('input,button').focus();
 }
 root.onclick=async e=>{
  if(pendente)return;
  if(e.target.closest('[data-reler]')){
   pendente=true;
   try{render(await api({acao:'estado'}))}catch(err){root.textContent=err.message}finally{pendente=false}
   return;
  }
  const b=e.target.closest('[data-piloto]');if(!b)return;
  const {piloto:acao,linha}=b.dataset;
  if(!linha)return revisar({acao,versao:estado.versao,confirmar:true},'Ação na cópia sintética da versão '+estado.versao+'.');
  const p=estado.propostas[Number(linha)];
  if(acao==='reverter')return revisar({acao,origem:p.codigo},'Reverter a mudança · '+detalhe(p));
  const {codigo,campo,anterior,novo,revisao,versao}=p;
  revisar({acao,codigo,campo,anterior,novo,revisao,versao},detalhe(p));
 };
 render(await api({acao:'estado'}));
};
