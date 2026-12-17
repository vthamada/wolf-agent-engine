'use strict';

const wolfNavegacao=(()=>{
 const call=(body,keep=false)=>post(body,'/navegacao',keep);
 const button=(id,name,primary=false)=>`<button type="button" data-nv="${id}" class="${primary?'primary':'secondary'}">${name}</button>`;
 function abrir(){
  dialog('Navegação assistida',`<div id="nvRoot">
   <small>Sessão privada de 10 minutos. Só texto público e links do mesmo site. Para trocar de site, encerre esta sessão. Sem login, formulários ou scripts da página. Ao fechar, a sessão é descartada.</small>
   <div id="nvState" role="status">Preparando sessão…</div>
   <div id="nvWork"></div>
  </div>`);
  const root=$('nvRoot'), work=$('nvWork'), status=$('nvState'), modal=$('modal');
  let current=null,serial=0,timer,closed=false;
  const active=()=>!closed&&modal.open&&root.isConnected;
  // Um evento close do diálogo anterior pode chegar após a reabertura.
  function onClose(){if(!active())end()}
  function end(){
   if(closed)return;
   closed=true;
   serial++;
   clearTimeout(timer);
   removeEventListener('pagehide',end);
   modal.removeEventListener('close',onClose);
   const session=current?.sessao;
   current=null;
   root.replaceChildren();
   if(session)call({acao:'encerrar',sessao:session},true).catch(()=>{});
  }
  modal.addEventListener('close',onClose);
  addEventListener('pagehide',end);
  timer=setTimeout(()=>{
   if(active())modal.close();
   end();
  },600000);

  function render(){
   const {pagina,estado,alvo,salvo,voltar,restantes}=current;
   const manual=estado==='manual';
   const confirm=estado==='confirmar';
   const waiting=estado==='lendo';
   status.textContent=manual?'Controle manual · consultas bloqueadas':waiting?'Lendo página…':confirm?'Confirme o endereço em até 60 segundos':`Consultas disponíveis · ${restantes} de 12`;
   const toolbar=`<div class="nvActions">
     ${voltar&&!manual&&!waiting&&!confirm?button('voltar','Voltar') : ''}
     ${manual?button('retomar','Retomar leitura',true):button('assumir',waiting?'Interromper e assumir':'Assumir controle')}
     ${button('fim','Encerrar sessão')}
    </div>`;
   const instructions=manual?'<small>Você pode pesquisar a cópia já lida. O WOLF não fará novas consultas até você retomar a leitura. Se o site pedir login, encerre e use seu navegador pessoal.</small>':'';
   const preview=confirm?`<div class="nvPreview">
     <strong>${salvo?'Reabrir cópia da sessão?':'Autorizar uma consulta pública?'}</strong>
     <code dir="ltr">${esc(alvo)}</code>
     <small>${salvo?'O conteúdo já está nesta sessão.':'Uma leitura HTTPS sem credenciais. Revise o destino antes de continuar.'}</small>
     <div class="nvActions">${button('cancelar','Cancelar')}${button('abrir',salvo?'Usar cópia':'Autorizar e ler',true)}</div>
    </div>`:'';
   const start=!pagina&&!manual&&!confirm&&!waiting?`<form id="nvForm" autocomplete="off">
     <label>Endereço público<input id="nvURL" type="url" placeholder="https://…" spellcheck="false" maxlength="1024" required></label>
     <small>Sem parâmetros, fragmentos ou dados privados.</small>
     <button type="submit" class="primary">Conferir endereço</button>
    </form>`:'';
   const links=pagina&&!manual&&!confirm&&!waiting?pagina.links.map((url,i)=>`<button type="button" data-link="${i}" dir="ltr">${esc(url)}</button>`).join(''):'';
   const body=pagina?`<div class="nvBody">
     <code dir="ltr">${esc(pagina.url)}</code>
     <label>Buscar nesta página<input id="nvSearch" type="search" maxlength="80" autocomplete="off"></label>
     ${manual||waiting||confirm?'':button('rotina','Criar rotina com esta página')}
     <small id="nvFound" role="status"></small>
     <div id="nvText" tabindex="0" role="region" aria-label="Texto da página"></div>
     ${manual||waiting||confirm?'':`<h3>Links disponíveis · ${pagina.links.length}</h3>
     <div id="nvLinks">${links||'<small>Nenhum link compatível nesta página.</small>'}</div>`}
    </div>`:'';
   work.innerHTML=toolbar+instructions+preview+start+body;
   if(pagina){
    const dest=$('nvText'),input=$('nvSearch'),found=$('nvFound');
    dest.textContent=pagina.texto;
    input.oninput=()=>{
     const term=input.value.trim();
     dest.textContent=pagina.texto;
     found.textContent='';
     if(!term)return;
     const rx=new RegExp(term.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'giu');
     const fragment=document.createDocumentFragment();
     let count=0,start=0;
     for(const match of pagina.texto.matchAll(rx)){
      const mark=document.createElement('mark');
      mark.textContent=match[0];
      fragment.append(pagina.texto.slice(start,match.index),mark);
      start=match.index+match[0].length;
      if(++count===200)break;
     }
     fragment.append(pagina.texto.slice(start));
     dest.replaceChildren(fragment);
     dest.scrollTop=0;
     const first=dest.querySelector('mark');
     if(first)dest.scrollTop=Math.max(0,first.offsetTop-15);
     found.textContent=count===200?'Primeiras 200 ocorrências destacadas':`Ocorrências · ${count}`;
    };
   }
   if(start){
    $('nvForm').onsubmit=e=>{e.preventDefault();run('preparar',{url:$('nvURL').value.trim()})};
    $('nvURL').focus();
   }
   if(confirm)work.querySelector('[data-nv=cancelar]').focus();
   if(waiting)work.querySelector('[data-nv=assumir]').focus();
   modal.scrollTop=0;
  }

  async function run(acao,extra={}){
   const n=++serial;
   const pedido={acao,...extra};
   if(current){
    pedido.sessao=current.sessao;
    if(acao!=='assumir')pedido.versao=current.versao;
   }
   $('feedback').textContent='';
   if(acao==='abrir'){
    current={...current,estado:'lendo'};
    render();
   }else{
    work.querySelectorAll('button,input').forEach(el=>el.disabled=true);
   }
   try{
    const response=await call(pedido);
    if(!active()||n!==serial){
     if(acao==='nova')call({acao:'encerrar',sessao:response.sessao},true).catch(()=>{});
     return;
    }
    current=response;
    render();
   }catch{
    if(!active()||n!==serial)return;
    try{
     if(!current)throw Error();
     const state=await call({acao:'estado',sessao:current.sessao});
     if(!active()||n!==serial)return;
     current=state;
     render();
     $('feedback').textContent='Operação indisponível. Confira o endereço, a conexão e as permissões. Nenhuma leitura foi repetida.';
    }catch{
     if(!active()||n!==serial)return;
     status.textContent='Sessão indisponível. Feche e abra novamente.';
     work.replaceChildren();
    }
   }
  }
  work.onclick=e=>{
   const b=e.target.closest('button');
   if(!b||b.disabled)return;
   if(b.hasAttribute('data-link'))return run('preparar',{link:Number(b.dataset.link)});
   const a=b.dataset.nv;
   if(a==='rotina'){
    const url=current.pagina.url,term=$('nvSearch').value.trim();
    end();
    modal.close();
    wolfRotinas.acompanhar(url,term);
    return;
   }
   if(a==='fim'){modal.close();end();return}
   if(a==='abrir')return run(a,{url:current.alvo,confirmar:true});
   if(a)run(a);
  };
  run('nova');
 }
 return {abrir};
})();
