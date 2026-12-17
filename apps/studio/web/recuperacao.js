'use strict';

window.wolfRecuperacao = async function(root, api, sessao) {
  const painel = document.createElement('div');
  root.replaceChildren(painel);
  const gestor = sessao.papel === 'gestor';
  const data = t => esc(new Date(t * 1000).toLocaleString('pt-BR'));
  const senha = (rotulo, nome = 'senha') => `<label>${rotulo}
    <input name="${nome}" type="password" required minlength="15" maxlength="256" autocomplete="new-password"></label>`;
  const botao = (acao, texto, campos = '') => `<form data-rec-form="${acao}" autocomplete="off">
    ${campos}<div class="emp-actions"><button class="primary" type="submit">${texto}</button></div></form>`;
  const medicao = r => `<p>${esc(r.confirmacoes_perdidas)} confirmações perdidas · ${esc(r.tempo_tecnico_ms)} ms de execução · ${esc(r.segundos_desde_marco)} s desde o início.</p>
    <p class="${r.dentro_da_meta_tecnica ? 'emp-ok' : 'emp-error'}">${r.dentro_da_meta_tecnica ? 'Dentro da meta técnica' : 'Meta técnica excedida'} de ${esc(r.meta_tecnica_segundos)} s.</p>`;

  function reinicio(r) {
    if (r?.estado === 'aguarda_reinicio') {
      const orientacao = {
        aguarda_prazo: 'Aguarde pelo menos 61 segundos após o corte e o reinício autorizado do Windows.',
        aguarda_reinicio: 'Ainda não foi detectado um reinício do Windows. Reinicie em uma janela autorizada e volte no mesmo perfil.',
        pode_verificar: 'O tempo de atividade indica um reinício. Já é possível verificar a fila e os recibos.',
        indisponivel: 'Confira se a instalação e o perfil do Windows são os mesmos do preparo e se o marco está íntegro.'
      }[r.janela];
      return `<p class="emp-kpi">1 resposta preservada</p>
        <p>${orientacao || 'Atualize para conferir o prazo e o reinício.'}</p>
        <p class="emp-muted">Verificação de ${data(r.verificar_apos)} até ${data(r.validade)}. Use Atualizar para rever as condições.</p>
        ${gestor ? botao('retomar', 'Verificar retomada') : ''}`;
    }
    const anterior = r?.reinicio_detectado
      ? `<p class="emp-ok">Reinício detectado · aguarda aprovação</p>
         <p>${esc(r.chamadas)} chamadas distintas · ${esc(r.entregas)} entregas · saldo ${esc(r.resultado)}</p>
         ${Number.isInteger(r.novas_chamadas) ? `<p>${esc(r.chamadas_anteriores)} recibos existentes · ${esc(r.novas_chamadas)} novas chamadas</p>` : ''}
         ${medicao(r)}${r.releitura ? '<p>Releitura. Preserve o tempo da primeira medição.</p>' : ''}`
      : r ? '<p class="emp-muted">O prazo do exercício anterior terminou.</p>' : '';
    return `${anterior}<p>Interrompa um trabalhador de teste após a primeira resposta. O computador permanece ligado.</p>
      ${gestor ? botao('preparar', r ? 'Preparar novo exercício' : 'Preparar reinício',
        '<label>Prazo para retomar em dias<input name="dias" type="number" min="1" max="7" step="1" value="1" required></label>') : ''}`;
  }

  function envio(r) {
    if (r?.estado === 'aguarda_destino') {
      return `<p>Transfira o arquivo cifrado à outra estação autorizada até ${data(r.validade)}.</p>
        <p class="emp-muted">Envie a senha separadamente. Confira a soma do arquivo por outro canal.</p>
        ${gestor ? botao('baixar', 'Baixar arquivo de teste', `<label>SHA-256 do arquivo<input readonly value="${esc(r.sha256)}"></label>`) : ''}`;
    }
    return `${r ? '<p class="emp-muted">Arquivo expirado.</p>' : ''}
      <p>Crie uma tarefa, uma nota e um recibo fictícios para testar a restauração em outra instalação.</p>
      ${gestor ? botao('exportar', 'Criar arquivo cifrado', `
        <p class="emp-muted">Use uma senha exclusiva com pelo menos 15 caracteres e até 256 bytes.</p>
        <div class="emp-grid">${senha('Senha temporária')}${senha('Repetir senha', 'confirmacao')}</div>`) : ''}`;
  }

  function destino(r) {
    return `${r ? `<p class="emp-ok">Exercício restaurado · tarefa, histórico e recibo conferidos</p>
      <p>A conta antiga e uma nova chamada sem autorização foram recusadas.</p>${medicao(r)}` : ''}
      <p>Use o arquivo da outra estação no mesmo projeto e organização. O exercício verifica a cópia em uma pasta temporária e preserva os dados em uso.</p>
      ${gestor ? botao('restaurar', 'Verificar restauração', `
        <label>Arquivo de teste · até 6 MiB<input type="file" name="arquivo" required accept=".wolf17"></label>
        <div class="emp-grid"><label>SHA-256 recebido da origem<input name="sha256" required pattern="[0-9a-fA-F]{64}" maxlength="64" spellcheck="false"></label>
        ${senha('Senha do exercício')}</div>`) : ''}`;
  }

  let estado = await api({acao: 'estado'});
  if (painel.parentNode !== root) return;
  function mostrar(aviso = '') {
    painel.innerHTML = `<div class="emp-actions"><h2>Recuperação</h2>
      <button type="button" data-rec-atualizar>${ic('refresh', 16)} Atualizar</button></div>
      <p class="emp-muted">Exercícios com dados fictícios, sem chamadas externas. ${gestor ? 'O reinício admite de 1 a 7 dias. Arquivos de transferência valem por 24 horas.' : 'Somente gestores podem executar as provas.'}</p>
      <p data-rec-aviso role="status" tabindex="-1" class="emp-ok">${esc(aviso)}</p>
      <section class="emp-card"><h3>${ic('history')} Reinício desta estação</h3>${reinicio(estado.reinicio)}</section>
      <section class="emp-card"><h3>${ic('integridade')} Preparar na origem</h3>${envio(estado.exportacao)}</section>
      <section class="emp-card"><h3>${ic('local')} Restaurar no destino</h3>${destino(estado.restauracao)}</section>`;
    painel.querySelector('[data-rec-atualizar]').onclick = () => atuar('estado');
    for (const form of painel.querySelectorAll('form')) {
      form.onsubmit = ev => {
        ev.preventDefault();
        ev.stopPropagation();
        atuar(form.dataset.recForm, form);
      };
    }
    if (aviso) painel.querySelector('[data-rec-aviso]').focus();
  }

  async function codificar(arquivo) {
    if (!arquivo?.size || arquivo.size > 6 * 1024 * 1024) throw new Error();
    const b = new Uint8Array(await arquivo.arrayBuffer());
    let s = '';
    for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192));
    return btoa(s);
  }
  function baixar(texto) {
    const bytes = Uint8Array.from(atob(texto), c => c.charCodeAt(0));
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([bytes], {type: 'application/octet-stream'}));
    a.download = 'exercicio-wolf.wolf17';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  let ocupado = false;
  async function atuar(acao, form) {
    if (ocupado) return;
    ocupado = true;
    const pedido = acao === 'estado' ? {acao} : {acao, versao: estado.versao};
    const msg = painel.querySelector('[data-rec-aviso]');
    const dados = form && new FormData(form);
    form?.reset();
    for (const el of painel.querySelectorAll('button,input')) el.disabled = true;
    msg.className = 'emp-muted';
    msg.textContent = 'Verificando o exercício…';
    try {
      if (acao === 'preparar') pedido.dias = Number(dados.get('dias'));
      if (acao === 'exportar') {
        pedido.senha = dados.get('senha');
        pedido.confirmacao = dados.get('confirmacao');
        if (pedido.senha !== pedido.confirmacao) throw new Error();
      }
      if (acao === 'restaurar') {
        pedido.senha = dados.get('senha');
        pedido.sha256 = dados.get('sha256');
        pedido.pacote = await codificar(dados.get('arquivo'));
      }
      if (painel.parentNode !== root || !painel.isConnected) return;
      const resposta = await api(pedido);
      if (painel.parentNode !== root || !painel.isConnected) return;
      if (acao === 'baixar') baixar(resposta.pacote);
      else estado = resposta;
      mostrar({
        estado: 'Situação atualizada.', preparar: 'Exercício preparado. Aguarde o reinício.',
        retomar: 'Retomada conferida.', exportar: 'Arquivo pronto para baixar.',
        baixar: 'Download solicitado.', restaurar: 'Restauração de teste conferida.'
      }[acao]);
    } catch {
      msg.className = 'emp-error';
      msg.textContent = ({
        retomar: 'Confira se o Windows foi reiniciado, se o perfil é o mesmo e se o prazo está ativo.',
        exportar: 'Confira as duas senhas e o limite de 256 bytes. Atualize a situação antes de repetir.',
        restaurar: 'Confira a outra instalação, o projeto, o arquivo, a soma, a senha e o prazo.'
      })[acao] || 'Operação indisponível. Confira a sessão e atualize a situação.';
      msg.focus();
    } finally {
      for (const el of painel.querySelectorAll('button,input')) el.disabled = false;
      ocupado = false;
    }
  }
  mostrar();
};
