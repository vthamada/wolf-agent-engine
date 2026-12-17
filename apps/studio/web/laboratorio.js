'use strict';
const wolfLab=(()=>{
 const areas={evolution:'Evolução',mcp:'Missão MCP',estoque:'Conferência',fila:'Fila da equipe',memoria:'Conhecimento',biblioteca:'Skills'};
 const scopes={organizacao:'Organização',projeto:'Projeto',grupo:'Grupo',agente:'Agente'};
 const levels=['Desativada','Observação','Recomendação','Experimentação','Adaptação controlada','Evolução avançada'];
 const label={aprender:'Analisar exemplos',avaliar:'Testar proposta',aprovar:'Aprovar',rejeitar:'Rejeitar',reverter:'Reverter versão',monitorar:'Monitorar',diagnosticar:'Diagnosticar',configurar:'Limites de autonomia',adaptar:'Ajuste automático',feedback:'Correção',reverter_regressao:'Reversão por regressão',executar:'Executar leitura',autorizar:'Autorizar por 15 minutos',ajustar:'Pedir ajuste',avancar:'Avançar',pausar:'Pausar',retomar:'Retomar',cancelar:'Cancelar',conciliar:'Conferir tentativa'};
 Object.assign(label,{esquecer:'Excluir correções',expirar:'Correções expiradas'});
 const namesOf={individual:'Individual',grupo:'Grupo',projeto:'Projeto',empresa:'Empresa',conversa:'Conversa do Estúdio'};
 const classes={nota:'Nota',documento:'Documento',conversa:'Conversa',episodio:'Episódio',procedimento:'Procedimento'};
 const choices=(o,sel)=>Object.entries(o).map(([k,v])=>`<option value="${esc(k)}" ${String(sel)===k?'selected':''}>${esc(v)}</option>`).join('');
 const button=(key,title,style='secondary',icon='')=>btn('lab:'+key,title,icon,style);
 const metrics=items=>'<div class="labMetrics">'+items.map(([k,v])=>`<div><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join('')+'</div>';
 const buttons=html=>'<div class="labActions">'+html+'</div>';
 const card=(title,body)=>`<section class="labCard"><h2>${esc(title)}</h2>${body}</section>`;
 const hint=t=>'<p>'+esc(t)+'</p>';
 let area='evolution', projeto='alpha', loja='alpha', state, serial=0;
 function summary(m){
  return m?metrics([['Acertos anteriores',m.antes+'/'+m.total],['Novos acertos',m.depois+'/'+m.total],['Regressões',m.regressoes],['Omissões',m.omissoes]]):'';
 }
 function evolution(s){
  const p=s.proposta, a=s.acoes;
  const controls=a.filter(k=>!['configurar','feedback'].includes(k)).map(k=>button(k,label[k],['aprender','avaliar','aprovar'].includes(k)?'primary':'secondary')).join('');
  const select=Object.entries(scopes).map(([k,v])=>`<label>${v}<select id="lab-${k}">${choices(levels.map((x,j)=>j+' · '+x),s.niveis[k])}</select></label>`).join('');
  return metrics([['Nível efetivo',s.nivel+' · '+levels[s.nivel]],['Experiências',s.experiencias],['Versão ativa','v'+s.ativa]])+
   card('Autonomia do analista',hint('O menor limite prevalece. Para testar uma proposta sem ativação automática, escolha 3 em todos os campos.')+
   `<div class="labGrid">${select}</div><label class="labCheck"><input id="lab-auto" type="checkbox" ${s.automatico?'checked':''}> Permitir somente o ajuste de 18 para 10 unidades após aprovação nos testes (níveis 4 e 5).</label>`+
   buttons(button('configurar','Salvar limites','primary','check')+button('pausarCiclo','Desativar evolução')))+
   card('Competência · Priorizar divergências',hint('A regra ativa destaca diferenças de '+s.limiar+' unidades ou mais. O teste usa casos diferentes dos exemplos de treinamento. Nenhuma assinatura é acionada.')+
   (s.expira?hint('Correções válidas até '+clock(s.expira,true)+'. Ao expirar, o ciclo volta à regra inicial.'):'')+
   (p?`<h3>v${p.versao} · ${esc(p.estado)}</h3>${hint(p.descricao)}${summary(p.metricas)}`:'')+
   buttons(controls+(a.includes('monitorar')?button('regressao','Simular regressão'):'')+button('tab-estoque','Ver efeito no estoque','secondary','arrow'))+
   (s.monitoramento?'<h3>Último monitoramento</h3>'+summary(s.monitoramento):'')+(s.diagnostico?hint(s.diagnostico):''))+
   card('Histórico de decisões',s.historico.length?table(['Data','Ação','Origem'],s.historico.slice(0,20).map(h=>[esc(clock(h.instante,true)),esc(label[h.acao]||h.acao),esc(h.autor)])):hint('As decisões registradas aparecerão aqui.'));
 }
 function mcp(s){
  const actions={pronta:['executar'],ajuste:['executar'],aguarda_aprovacao:['autorizar'],revisao:['aprovar','ajustar','rejeitar']};
  const nome={negada:'Sem permissão',aguarda_aprovacao:'Acesso pendente',ajuste:'Ajuste solicitado',revisao:'Aguardando decisão'};
  const perfis=Object.fromEntries(s.catalogo.map(a=>[a.id,a.nome]));
  return card('Consulta de itens · read_item',hint('O agente selecionado faz a coleta. Apenas perfis com permissão de leitura aparecem aqui. O Conferente recebe identificadores e qualidade. O Coordenador prepara a proposta.')+
   `<div class="labGrid"><label>Projeto<select id="labProject">${choices({alpha:'Alpha · 10 itens',beta:'Beta · 1 item'},s.projeto)}</select></label>
   <label>Agente<select id="labAgente">${choices(perfis,s.agente)}</select></label>
   <label>Permissão<select id="labPolicy">${choices({negar:'Negar',leitura:'Permitir leitura',aprovacao:'Exigir aprovação'},perfis[s.agente]?s.modo:'negar')}</select></label></div>`+
   buttons(button('politica','Atribuir e aplicar permissão'))+hint('Organização '+s.contrato.organizacao+' · atribuído a '+(perfis[s.agente]||'perfil revogado')))+
   card(nome[s.estado]||states[s.estado]||s.estado,hint(s.origem+' · '+s.responsavel)+
    metrics([['Confirmados',s.confirmados+'/'+s.total],['Consultas',s.consultas],['Sem valor',s.ausentes],['Zeros',s.zeros],['Falhas',s.falhas],['Inferências',s.inferencias]])+
    (s.espera?hint('HTTP 429 · aguarde '+s.espera+' s e atualize para continuar.'):'')+
    hint(s.proposta||({negada:'A consulta está bloqueada. Escolha uma permissão para este projeto.',aguarda_aprovacao:'Confirme a autorização temporária para este projeto.',pronta:'Execute a leitura para consultar apenas os itens pendentes.'}[s.estado]||'O progresso fica salvo neste projeto.'))+
    (s.decisao?hint('Decisão registrada · '+(label[s.decisao]||s.decisao)):'')+
    buttons((actions[s.estado]||[]).map((k,j)=>button(k,s.estado==='ajuste'?'Revisar proposta':label[k],j?'secondary':'primary')).join('')+button('atualizar','Atualizar','secondary','refresh')))+
   (s.evidencias.length?card('Evidências',table(['Item','Qualidade','Valor'],s.evidencias.map(e=>[esc(e.item),esc(states[e.qualidade]||e.qualidade),esc(e.valor??'—')]))):'')+
   (s.recibos.length?card('Recibos',table(['Item','Agente','Tentativa','Desfecho'],s.recibos.map(r=>[esc(r.item),esc(perfis[r.agente]||'—'),r.tentativa,esc(states[r.desfecho]||r.desfecho)]))):'');
 }
 function estoque(s){
  const alpha=s.projeto==='alpha';
  const regra=alpha?'Regra v'+s.ativa:'Regra fixa · disponível após reserva de 2 unidades por variante';
  const ajustes=s.itens.map((v,i)=>{
   const a=v.ajuste;
   if(!a)return '';
   const nome=esc(v.sku+' · '+v.variante);
   if(a.recibo)return '<h3>'+nome+'</h3>'+hint('Simulação confirmada · saldo '+a.saldo+' · recibo '+a.recibo);
   return '<h3>'+nome+' · '+v.canal+' → '+v.mestre+'</h3>'+
    (a.autorizado?hint('Autorizado até '+clock(a.validade,true))+buttons(button('aplicar-'+i,'Simular ajuste','primary')+button('revogar-'+i,'Revogar')):
     buttons(button('autorizar-'+i,'Autorizar simulação por 5 minutos')));
  }).join('');
  return card('Conferência por SKU e variante','<label>Projeto<select id="labLoja">'+choices({alpha:'Alpha · saldo integral',beta:'Beta · saldo com reserva'},s.projeto)+'</select></label>'+
   hint('Cadastro mestre e canal fictícios · '+s.lote+'. '+regra+' · limite de '+s.limiar+' unidades.')+
   hint('Amostra de 14/12/2026 · mestre às 09h00 e canal às 09h05 (Brasília). Confira ausências e falhas antes de propor ajustes.')+
   metrics([['Variantes',s.itens.length],['Comparáveis',s.itens.filter(r=>r.diferenca!==null).length],['Correções',s.feedbacks]])+
   table(['SKU','Tam.','Mestre','Canal','Variação','Revisão','Sua avaliação'],s.itens.map((v,i)=>[esc(v.sku),esc(v.variante),v.mestre??'—',v.canal??'—',v.diferenca??'—',
    v.prioridade===null?esc(states[v.qualidade]):v.prioridade?'Priorizar':'Regular',
    s.pode&&v.prioridade!==null?buttons(button('sim-'+i,'Priorizar')+button('nao-'+i,'Regular')):'—']))+
   (alpha?hint('Use o nível 1 ou superior para registrar avaliações. Um novo parecer sobre a mesma variante substitui a avaliação anterior.')+buttons(button('tab-evolution','Abrir evolução','secondary','arrow')):''))+
   card('Simulador de ajustes',hint('Somente uma cópia local recebe o saldo disponível do mestre. As fontes permanecem intactas. Cada autorização vale para uma variante e um valor exato.')+ajustes+buttons(button('atualizar','Atualizar','secondary','refresh')));
 }
 function fila(s){
  const c=s.comparacao;
  const modo=r=>r.solo?'Individual':'Equipe';
  const w=s.servico;
  return (w&&w.saude!=='desativado'?card('Executor · '+esc(w.saude),metrics([['Agendas',w.agendas],['Avaliações',w.avaliacoes],['Último sinal',w.ultimo?clock(w.ultimo,true):'—']])+w.alertas.map(a=>hint(a.estado+' · '+a.motivo)).join('')):'')+
   card('Conselho · Conferência de livros',hint('Teste a sequência de 12 livros, entrada de 7, venda de 3 e devolução de 2. O grupo simula uma falha e duas correções. Cada avanço executa uma etapa.')+
   metrics([['Teto de turnos',s.uso.teto],['Consumidos',s.uso.consumido],['Reservados',s.uso.reservado]])+
   `<div class="labGrid"><label>Grupo<select id="labGrupo">${choices({alpha:'alpha',beta:'beta'},c?.grupo)}</select></label><label>Prioridade<select id="labPeso">${choices({1:'Baixa',5:'Normal',9:'Alta'},5)}</select></label></div>`+
   buttons(button('criar','Nova missão em grupo','primary','plus')+button('solo','Agente único')+(s.missoes.some(m=>m.estado==='pronta')?button('proxima','Avançar por prioridade'):'')+
   (s.observacao||c?button('comparar','Comparar recibos'):'')))+
   (c?card('Resultados · '+esc(c.grupo),hint(c.parecer)+hint('Última missão aprovada de cada modo. A falha na equipe é proposital. Nenhum perfil foi alterado.')+
   (c.amostras.length?table(['Missão','Modo','Acertou','Turnos'],c.amostras.map(r=>[r.id,modo(r),r.correto?'Sim':'Não',r.turnos]))+
   table(['Modo','Agente','Entregas','Falhas'],c.participantes.map(r=>[modo(r),esc(r.agente),r.entregas,r.falhas])):'')):'')+
   s.missoes.map(m=>card('Missão '+m.id+' · '+m.grupo+' · '+(states[m.estado]||m.estado),
    hint([m.agente,m.etapa,m.tentativas+(m.tentativas===1?' tentativa':' tentativas'),m.entregas+(m.entregas===1?' entrega':' entregas')].filter(Boolean).join(' · '))+
    (m.alerta?hint(m.alerta):'')+(m.resultado!=null?'<h3>Saldo de '+esc(m.resultado)+' livros</h3>':'')+
    buttons(m.acoes.map((k,i)=>button(k+'-'+m.id,label[k]||k,i?'secondary':'primary')).join(''))+
    (m.historico.length?table(['Etapa','Autor','Provedor simulado','Estado'],m.historico.map(h=>[h.etapa,h.agente,h.provedor,h.estado].map(esc))):''))).join('');
 }
 function biblioteca(s){
  const rotulos={propor:'Propor versão',testar:'Testar',aprovar:'Aprovar',instalar:'Instalar',executar:'Testar com amostra',desativar:'Desativar',reverter:'Restaurar anterior',rejeitar:'Rejeitar'};
  return (s.resultado?card('Resultado',hint(s.resultado)):'')+s.itens.map(i=>card(esc(i.titulo),
   metrics([['Em uso',i.ativa?'v'+i.ativa:'Inativa'],['Candidata',i.candidata?'v'+i.candidata:'—'],['Estado',i.estado]])+
   (i.acoes.includes('propor')?`<label>Limite ${i.nome==='margem'?'em %':'em unidades'}<input type="number" min="1" max="100" id="limite-${esc(i.nome)}" value="${i.limite||i.limite_ativo||(i.nome==='margem'?20:5)}"></label>`:hint('Limite da candidata · '+i.limite))+
   buttons(i.acoes.map((k,j)=>button(k+'-'+i.nome,rotulos[k],j?'secondary':'primary')).join('')))).join('')+
   (s.historico.length?card('Histórico de versões',table(['Data','Skill','Versão','Ação','Autor'],s.historico.map(r=>[esc(clock(r.instante,true)),esc(r.nome),r.versao,esc(r.acao),esc(r.autor)]))):'');
 }
 function memoria(s){
  return card('Conhecimento do projeto',hint('Notas de exemplo protegidas pelo perfil do Windows. Use apenas dados fictícios. Nenhuma nota é enviada aos provedores.')+
   '<div class="labGrid"><label>Buscar texto ou conceito<input id="labBusca" maxlength="120"></label>'+buttons(button('buscar','Buscar','secondary','search')+button('atualizar','Limpar')+button('nova','Nova nota','primary','plus'))+'</div>')+
   hint(s.total+' registros · até 25 por consulta')+buttons(button('reconstruir','Reconstruir índice'))+
   s.itens.map(n=>card(namesOf[n.tipo]+' · '+n.fonte,hint(n.resumo||n.texto)+hint([classes[n.classe],n.estado,'Confiança '+n.confianca+'%',n.evidencia,'Revisão '+n.revisao,'Expira em '+clock(n.expira,true)].filter(Boolean).join(' · '))+buttons((n.estado==='pendente'?button('aprovar-'+n.codigo,'Aprovar','primary'):'')+button('editar-'+n.codigo,'Corrigir')+button('excluir-'+n.codigo,'Excluir')))).join('');
 }
 function edit(n){
  dialog(n?'Corrigir nota':'Nova nota',`<label>Fonte<input id="labFonte" maxlength="120" value="${esc(n?.fonte||'')}"></label>
   ${n?'':'<label>Classe<select id="labClasse">'+choices(classes,'nota')+'</select></label>'}
   <label>Conhecimento<textarea id="labTexto" maxlength="16000" rows="5">${esc(n?.texto||'')}</textarea></label>
   <label>Evidência (obrigatória para episódio ou procedimento)<input id="labEvidencia" maxlength="120" value="${esc(n?.evidencia||'')}"></label>
   <label>Confiança em %<input id="labConfianca" type="number" min="0" max="100" value="${n?.confianca??50}"></label>
   ${n?'':'<label>Escopo<select id="labTipo">'+choices(namesOf,'individual')+'</select></label>'}
   <label>Validade em dias<input id="labDias" type="number" min="1" max="365" value="30"></label>
   ${buttons(button('salvar-'+(n?.codigo||0),'Salvar nota','primary'))}`);
  if(!n)$('labClasse').onchange=()=>{const c=$('labClasse').value==='conversa';$('labTipo').value=c?'conversa':'individual';$('labTipo').disabled=c};
 }
 function paint(){
  const el=$('labBody');
  if(!el)return;
  el.innerHTML=({evolution,mcp,estoque,memoria,fila,biblioteca})[area](state);
  el.querySelector('#labAgente')?.addEventListener('change',e=>{$('labPolicy').value=state.catalogo.find(a=>a.id===e.target.value)?.modo||'negar'});
  el.querySelector('#labProject')?.addEventListener('change',e=>{projeto=e.target.value;abrir();});
  el.querySelector('#labLoja')?.addEventListener('change',e=>{loja=e.target.value;abrir();});
 }
 async function load(pedido={acao:'estado'}){
  const token=++serial;
  if(area==='mcp')pedido.projeto=projeto;
  if(area==='estoque')pedido.projeto=loja;
  const el=$('labBody');
  if(!el)return;
  el.setAttribute('aria-busy','true');
  const box=$('labStatus');
  box.textContent='Consultando o projeto…';
  try{
   const reply=await post({area,pedido},'/laboratorio');
   if(token!==serial||el!==$('labBody'))return;
   state=reply;
   if($('labTexto')&&$('modal').open)$('modal').close();
   paint();
   box.textContent=pedido.acao==='estado'?'':pedido.acao==='buscar'?state.total+' resultados':'Operação concluída';
  }catch(e){
   if(token!==serial||el!==$('labBody'))return;
   box.textContent=e.message;
   if($('modal').open&&$('feedback'))$('feedback').textContent=e.message;
   if(!state)el.innerHTML=button('atualizar','Tentar novamente');
  }finally{if(token===serial)el.removeAttribute('aria-busy')}
 }
 function abrir(){
  state=null;
  $('conteudo').innerHTML=`<div class="scroll"><div class="inner page lab"><h1>WOLF Evolution</h1>
   <p>Laboratório local · dados sintéticos · sem consumo de assinaturas</p>
   <div class="labNav" role="navigation" aria-label="Áreas do Evolution">${Object.entries(areas).map(([k,t])=>button('tab-'+k,t,area===k?'selected':'')).join('')}</div>
   <small role="status" id="labStatus"></small><div id="labBody"></div></div></div>`;
  document.querySelector('.labNav .selected')?.setAttribute('aria-current','page');
  load();
 }
 function action(key){
  if(page!=='evolution'||!key)return;
  const [k,id]=key.split('-');
  if(k==='tab'&&Object.hasOwn(areas,id)){if(id==='estoque'&&area==='evolution')loja='alpha';area=id;abrir();document.querySelector('.labNav .selected')?.focus();return}
  if($('labBody').hasAttribute('aria-busy'))return;
  if(k==='atualizar'){load();return}
  if(!state)return;
  const d={acao:k,versao:state.versao};
  if(area==='evolution'){
   if(k==='esquecer'){confirmDialog('Excluir as correções?','A regra voltará à versão inicial. Apenas o histórico de decisões será mantido.','lab:esquecimento','Excluir');return}
   if(k==='esquecimento'){$('modal').close();d.acao='esquecer'}
   if(['configurar','pausarCiclo'].includes(k)){
    d.acao='configurar';
    d.niveis=Object.fromEntries(Object.keys(scopes).map(x=>[x,k==='pausarCiclo'?0:Number($('lab-'+x).value)]));
    d.automatico=k==='configurar'&&$('lab-auto').checked;
    if(d.automatico&&Math.min(...Object.values(d.niveis))<4){$('labStatus').textContent='A adaptação exige nível 4 ou superior em todos os campos.';return}
   }
   if(k==='regressao'){d.acao='monitorar';d.cenario='mudanca'}
  }else if(area==='mcp'){
   if(k==='politica')Object.assign(d,{acao:'atribuir',agente:$('labAgente').value,ferramenta:'read_item',modo:$('labPolicy').value});
   if(['aprovar','rejeitar','ajustar'].includes(k)){d.acao='decidir';d.decisao=k}
  }else if(area==='estoque'){
   if(['autorizar','revogar','aplicar'].includes(k)){load({acao:k,chave:state.itens[Number(id)].ajuste.chave});return}
   d.acao='feedback';d.linha=Number(id);d.prioridade=k==='sim';
  }else if(area==='fila'){
   if(k==='comparar'){load({acao:k,grupo:$('labGrupo').value});return}
   if(k==='conciliar'){confirmDialog('Confirmar tentativa sem resposta?','O turno continuará contabilizado. A missão ficará bloqueada, sem reenvio.','lab:conferida-'+id,'Confirmar');return}
   if(k==='conferida'){$('modal').close();d.acao='conciliar'}
   if(['criar','solo'].includes(k)){
    d.acao='criar';d.grupo=$('labGrupo').value;d.prioridade=Number($('labPeso').value);
    d.evento='livros-'+crypto.randomUUID().slice(0,12);d.solo=k==='solo';
   }else if(k==='proxima'){load({acao:k});return}
   else{d.id=Number(id);d.versao=state.missoes.find(m=>m.id===d.id)?.versao}
  }else if(area==='biblioteca'){
   d.nome=id;
   if(k==='propor')d.limite=Number($('limite-'+id).value);
  }else if(area==='memoria'){
   delete d.versao;
   const n=state.itens.find(v=>v.codigo===Number(id));
   if(k==='editar'||k==='nova'){edit(n);return}
   if(k==='buscar'){load({acao:k,consulta:$('labBusca').value});return}
   if(k==='excluir'){confirmDialog('Excluir nota?','A nota deixará de aparecer nas buscas locais.','lab:remover-'+id,'Excluir');return}
   if(n){d.codigo=n.codigo;d.revisao=n.revisao}
   if(k==='remover'){$('modal').close();d.acao='excluir'}
   if(k==='salvar'){
    d.acao=n?'corrigir':'registrar';
    if(!n){d.tipo=$('labTipo').value;d.classe=$('labClasse').value}
    d.evidencia=$('labEvidencia').value.trim();d.confianca=Number($('labConfianca').value);
    if((n?.classe||d.classe)==='nota'&&$('labTexto').value.length>1200){$('feedback').textContent='Notas têm até 1200 caracteres. Escolha Documento para um texto maior.';return}
    d.texto=$('labTexto').value.trim();d.fonte=$('labFonte').value.trim();d.dias=Number($('labDias').value);
    if(!d.texto||!d.fonte||!Number.isInteger(d.dias)||d.dias<1||d.dias>365){$('feedback').textContent='Informe fonte, texto e validade de 1 a 365 dias.';return}
   }
  }
  load(d);
 }
 return {abrir,action};
})();
