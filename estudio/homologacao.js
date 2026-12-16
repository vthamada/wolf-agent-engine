'use strict';

window.wolfDiario = async function (root, api, sessao) {
  const estados = {
    inicial: 'Sem avaliação', preparada: 'Pronta para observação', observacao: 'Percurso em andamento',
    observada: 'Percurso registrado', conferida: 'Conferência registrada', auditada: 'Auditoria concluída',
    piloto: 'Piloto aceito', concluida: 'Avaliação concluída', corrigir: 'Correção solicitada',
    interromper: 'Piloto interrompido', incidente: 'Incidente aberto', suspensa: 'Avaliação suspensa'
  };
  const papeis = {gestor: 'Gestor', operador: 'Operador', auditor: 'Auditor', supervisor: 'Supervisor'};
  const proximos = {
    inicial: 'gestor', preparada: 'operador', observacao: 'operador', observada: 'auditor',
    conferida: 'auditor', auditada: 'supervisor', piloto: 'gestor', corrigir: 'gestor',
    interromper: 'gestor', suspensa: 'gestor', incidente: 'auditor'
  };
  const etapas = {
    preparar: 'Preparar etapa', iniciar: 'Iniciar percurso', concluir: 'Concluir percurso',
    passo: 'Registrar etapa', prever: 'Revisar métricas', conferir: 'Importar conferência',
    auditar: 'Registrar auditoria', decidir: 'Registrar decisão',
    incidente: 'Registrar incidente', resolver: 'Registrar recuperação', suspender: 'Suspender avaliação'
  };
  const dificuldades = {
    responsavel: 'Identificar o responsável', fonte: 'Localizar a fonte', tentativa: 'Verificar a tentativa',
    retomada: 'Retomar a missão', decisao: 'Indicar a decisão'
  };
  const roteiro = {
    responsavel: 'Localize a missão e identifique quem está trabalhando nela.',
    fonte: 'Abra a proposta e confira a origem dos dados e a hora da leitura.',
    tentativa: 'Confira o estado da chamada e o tempo de espera. Se o resultado for incerto, consulte o recibo antes de repetir.',
    retomada: 'Confira o que já foi concluído e retome apenas as etapas autorizadas. Verifique se as confirmações foram preservadas.',
    decisao: 'Indique o encaminhamento da missão. A decisão de aceite cabe ao supervisor após a auditoria.'
  };
  const indicacoes = {prosseguir:'Prosseguir', corrigir:'Solicitar correção', interromper:'Interromper'};
  const motivos = {
    cobertura:'Cobertura abaixo da meta', classes_treino:'Faltam classes no treino', classes_teste:'Faltam classes no teste',
    ganho:'Sem ganho de acertos', omissoes:'Aumento de omissões', divergencia_sem_previsao:'Divergência sem previsão'
  };
  const causas = {
    rede: 'Rede', disco: 'Disco', indisponibilidade: 'Indisponibilidade', acesso: 'Acesso',
    divergencia: 'Divergência', custo: 'Custo', outro: 'Outro'
  };
  const provas = {
    treinamento: 'Treinamento', carga: 'Teste de carga', rede: 'Falha de rede', disco: 'Espaço em disco',
    restauracao: 'Restauração', parada: 'Interrupção', suporte: 'Suporte e plantão'
  };
  const bloqueios = {
    disponibilidade: 'Disponibilidade abaixo da meta', recuperacao: 'Recuperação acima do prazo',
    perda: 'Perda acima do limite', tempo: 'Percurso acima do prazo', percurso: 'Erros ou dificuldades do operador',
    cobertura: 'Cobertura insuficiente', referencia: 'Revisão manual desfavorável ou incompleta',
    tempo_manual: 'Tempo manual ausente ou inválido', custo: 'Custo desconhecido',
    etapas: 'O diário precisa de cinco etapas com duração, erros, dificuldades e indicação final coerentes',
    indicacao: 'O operador indicou correção ou interrupção'
  };
  const painel = document.createElement('div');
  root.replaceChildren(painel);
  const nota = texto => `<p class="emp-muted">${esc(texto)}</p>`;
  const cartao = (titulo, conteudo) => `<section class="emp-card"><h3>${esc(titulo)}</h3>${conteudo}</section>`;
  const grupo = itens => `<div class="emp-grid">${itens.join('')}</div>`;
  const botao = (nome, classe='primary') => `<button class="${classe}" type="submit">${esc(nome)}</button>`;
  const campo = (nome, titulo, attrs='') => `<label>${esc(titulo)}<input name="${nome}" required ${attrs}></label>`;
  const numero = (nome, titulo, min=0, max=1e9, passo=1) =>
    campo(nome, titulo, `type="number" min="${min}" max="${max}" step="${passo}"`);
  const arquivo = (nome, titulo, ext='.txt') => campo(nome, titulo, `type="file" accept="${ext}"`);
  const marcar = (nome, rotulo, opcoes='') =>
    `<label><input type="checkbox" name="${nome}" ${opcoes}> ${esc(rotulo)}</label>`;
  const selecionar = (nome, rotulo, opcoes) => `<label>${esc(rotulo)}<select name="${nome}" required>
    <option value="">Escolha…</option>${Object.entries(opcoes).map(([k,v]) =>
      `<option value="${esc(k)}">${esc(v)}</option>`).join('')}</select></label>`;
  const acao = (tipo, conteudo, validar='', classe='primary') => `<form autocomplete="off" data-diario="${tipo}">
    ${conteudo}${validar ? marcar('confirmar', validar, 'required') : ''}
    <div class="emp-actions">${botao(etapas[tipo], classe)}</div></form>`;
  const porcentagem = n => (n / 100).toLocaleString('pt-BR') + '%';
  const data = n => new Date(n * 1000).toLocaleString('pt-BR');
  const segundos = n => n == null ? 'Sem medição' : n + ' s';

  function preparar(e) {
    const ampliar = e.estado === 'piloto';
    const equipe = ['operador', 'auditor', 'supervisor'];
    const lista = papel => e.responsaveis.filter(p => p.papel === papel).map(p => p.nome);
    const faltam = equipe.filter(papel => !lista(papel).length);
    if (faltam.length) return nota('Cadastre os responsáveis ativos para continuar. Faltam ' +
                                    faltam.map(p => papeis[p].toLowerCase()).join(', ') + '.');
    const metas = [
      numero('disponibilidade', 'Disponibilidade mínima (%)', 0.01, 100, 0.01),
      numero('cobertura', 'Cobertura conclusiva mínima (%)', 0.01, 100, 0.01),
      numero('rto_s', 'Prazo de recuperação (s)', 1), numero('rpo_s', 'Perda máxima (s)'),
      numero('tempo_s', 'Tempo máximo do percurso (s)', 1)
    ];
    return acao('preparar',
      nota(ampliar ? 'Amplie o alcance mantendo o modo e a revisão. Use uma nova avaliação manual.' :
        'A primeira etapa deve abranger de 1% a 99% do público. Confira as duas somas com uma fonte independente.') +
      grupo([
        ampliar ? nota('Mesmo modo e revisão do piloto') : e.modo === 'empresarial' ? nota('Modalidade empresarial mantida') :
          selecionar('modo', 'Modalidade', {treino: 'Treinamento', empresarial: 'Empresarial'}),
        numero('percentual', 'Alcance proposto (%)', ampliar ? e.percentual + 1 : 1, ampliar ? 100 : 99),
        ...equipe.map(p => selecionar(p, papeis[p], Object.fromEntries(lista(p).map(n => [n, n])))),
        ampliar ? '' : campo('revisao', 'Revisão Git', 'pattern="[a-f0-9]{40}" maxlength="40" placeholder="40 dígitos hexadecimais"'),
        campo('relatorio', 'SHA-256 do relatório HTML', 'pattern="[a-f0-9]{64}" maxlength="64" placeholder="64 dígitos hexadecimais"')
      ]) +
      nota('Preparar uma avaliação empresarial bloqueia novos despachos protegidos no projeto até o aceite e a liberação em Operação. O projeto permanece empresarial. O treinamento fica separado e não altera despachos.') +
      '<h3>Metas de serviço</h3>' + grupo(metas) +
      marcar('avaliar_regra', 'Autorizo o ensaio isolado do Evolution com classificações após a conferência.') +
      nota('A revisão da candidata exige cobertura suficiente, duas classes no treino e no teste, mais acertos e nenhuma omissão adicional. Divergências sem previsão impedem a recomendação. A interrupção, a falta de tempo medido ou a ausência de pares conclusivos impede o ensaio. O ensaio não ativa regras. O treinamento não registra aceite empresarial.'),
      'Conferi a modalidade, o efeito sobre os despachos, os responsáveis e as metas.');
  }

  function proximaEtapa(e) {
    const papel = proximos[e.estado];
    if (!papel) return '';
    if (sessao.papel !== papel) return nota('A próxima etapa cabe ao ' + papeis[papel].toLowerCase() + '.');
    switch (e.estado) {
      case 'preparada':
        return acao('iniciar', nota('O tempo das cinco etapas inclui pausas. Se sair de Empresa, volte ao mesmo projeto para continuar do último registro.'));
      case 'observacao': {
        const i = e.passos?.length || 0;
        const k = Object.keys(roteiro)[i];
        return acao('passo', nota('Início em ' + data(e.inicio)) +
          '<h3>' + (i + 1) + ' de 5 · ' + esc(dificuldades[k]) + '</h3>' + nota(roteiro[k]) +
          grupo([numero('erros', 'Erros nesta etapa'),
            k === 'decisao' ? selecionar('decisao', 'Indicação do operador', indicacoes) : '']) +
          marcar('dificuldade', 'Tive dificuldade nesta etapa.'));
      }
      case 'observada':
        return acao('prever',
          nota('Selecione o HTML original de até 1 MiB e a avaliação manual de até 16 KiB. A prévia confere a soma e recalcula as métricas sem registrar a avaliação nem iniciar o Evolution.') +
          nota('No relatório, clique em Iniciar conferência antes de revisar. Compare as linhas, indique a decisão e use Salvar avaliação. O auditor precisa do arquivo avaliacao-wolf.json gerado.') +
          grupo([arquivo('relatorio', 'Relatório original', '.html'), arquivo('avaliacao', 'Avaliação manual', '.json'),
            '<label>Custo comprovado da missão (US$)<input name="custo" type="number" min="0" max="1000000" step="0.000001" placeholder="Desconhecido"></label>']) +
          nota('Informe zero apenas com comprovação. Em branco, o custo permanece desconhecido e impede o aceite.'),
          'Verifiquei a origem e a autorização para usar estes arquivos.');
      case 'conferida':
        return acao('auditar', grupo([numero('janela_s', 'Janela observada (s)', 1),
          numero('indisponivel_s', 'Indisponibilidade (s)'), numero('recuperacao_s', 'Maior recuperação (s)'),
          numero('perda_s', 'Maior perda (s)')]) +
          nota('Anexe as sete evidências em TXT de até 1 MiB cada. Retire dados pessoais e segredos. O diário conserva as somas dos arquivos.') +
          grupo(Object.entries(provas).map(([k,v]) => arquivo(k,v))),
          'Conferi as medições e os documentos de suporte.');
      case 'auditada': {
        const opcoes = {corrigir: 'Solicitar correção', interromper: 'Interromper o piloto'};
        if (!e.pendencias.length) opcoes.aceitar = e.modo === 'treino' ? 'Aceitar no treinamento' : 'Aceitar a etapa';
        return acao('decidir', selecionar('decisao', 'Decisão do supervisor', opcoes),
                    'Confirmo a decisão para esta etapa. O registro não ativa serviços.');
      }
      case 'incidente':
        return acao('resolver', grupo([numero('perda_s', 'Perda observada (s)'),
          arquivo('recuperacao', 'Evidência de recuperação (TXT, até 1 MiB)')]),
          'Validei a recuperação. A avaliação continuará suspensa.');
      default: return preparar(e);
    }
  }

  function indicadores(e) {
    const m = e.metas, p = e.percurso, c = e.conferencia, r = e.medicao;
    if (!m) return '';
    const indice = (titulo, valor) => `<div class="emp-kpi"><span class="emp-muted">${esc(titulo)}</span><strong>${esc(valor)}</strong></div>`;
    let html = '';
    if (e.alerta) {
      html += cartao('Alerta de ' + causas[e.alerta].toLowerCase(),
        nota('Registrado em ' + data(e.parada) + '. Avise o plantão pelo canal acordado.') +
        (e.dentro_das_metas == null ? '' : nota(`Recuperação em ${e.recuperacao_s} s, perda de ${e.perda_s} s. ` +
          (e.dentro_das_metas ? 'Metas atendidas.' : 'Metas excedidas.'))));
    }
    if (e.passos?.length) html += cartao('Etapas registradas',
      '<ol>' + e.passos.map(s => '<li>' + esc(dificuldades[s.etapa]) + ' · ' + segundos(s.segundos) +
        ' · Erros ' + s.erros + (s.dificuldade ? ' · Com dificuldade' : '') + '</li>').join('') + '</ol>');
    if (p) html += cartao('Percurso observado', grupo([
      indice('Tempo', segundos(p.segundos)), indice('Erros', p.erros),
      indice('Dificuldades', p.dificuldades.length)]) +
      (p.dificuldades.length ? nota(p.dificuldades.map(k => dificuldades[k]).join(' · ')) : '') +
      (p.indicacao ? nota('Indicação do operador · ' + indicacoes[p.indicacao]) : ''));
    if (c) {
      const t = c.metricas, a = c.ensaio;
      const custo = c.custo_micros_usd == null ? 'Desconhecido' :
        (c.custo_micros_usd / 1e6).toLocaleString('pt-BR', {style:'currency', currency:'USD', maximumFractionDigits:6});
      html += cartao(c.previa ? 'Prévia da conferência' : 'Conferência manual', grupo([
        indice('Acertos', t.acertos), indice('Omissões', t.omissoes), indice('Falsos positivos', t.falsos_positivos),
        indice('Inconclusivos', t.inconclusivos), indice('Pendentes', t.pendentes),
        indice('Tempo manual', segundos(c.segundos)), indice('Custo', custo)]) +
        nota(`${c.total} itens · Parecer informado pelo responsável · ${c.decisao_informada}`) +
        (c.cobertura_bp == null ? '' : nota('Cobertura conclusiva de ' + porcentagem(c.cobertura_bp) +
          ' para uma meta de ' + porcentagem(m.cobertura_bp) + '.')) +
        (c.sem_previsao_com_referencia?.divergente ? nota('Divergências identificadas pelo responsável sem previsão do sistema · ' +
          c.sem_previsao_com_referencia.divergente) : '') +
        (t.pendentes || c.decisao_informada === 'pendente' ?
          nota('A conferência está pendente. Importar assim bloqueia o aceite e o ensaio do Evolution.') : ''));
      if (c.previa) return html;
      if (e.avaliar_regra && !a) html += nota('Ensaio do Evolution não executado. Confira as decisões, o tempo e a cobertura da revisão.');
      if (a) html += cartao('Evolution · Ensaio isolado',
        nota(`${a.treino} pares de treino e ${a.teste} de teste. ` +
          (a.ambas_classes ? 'As duas classes aparecem no teste.' : 'Faltam classes no teste.')) +
        grupo([indice('Acertos da referência', a.referencia.acertos), indice('Acertos da candidata', a.candidata.acertos),
          indice('Omissões da referência', a.referencia.omissoes), indice('Omissões da candidata', a.candidata.omissoes),
          indice('Falsos positivos da referência', a.referencia.falsos_positivos),
          indice('Falsos positivos da candidata', a.candidata.falsos_positivos)]) +
        (a.impedimentos?.length ? nota(a.impedimentos.map(k => motivos[k]).join(' · ')) : '') +
        nota((a.recomendar_revisao ? 'Revisão recomendada.' : 'Sem recomendação de mudança.') + ' A regra ativa foi preservada.'));
    }
    html += cartao('Metas e resultados', grupo([
      indice('Disponibilidade mínima', porcentagem(m.disponibilidade_bp)),
      indice('Cobertura mínima', porcentagem(m.cobertura_bp)),
      indice('Prazo de recuperação', segundos(m.rto_s)), indice('Perda tolerada', segundos(m.rpo_s)),
      indice('Tempo do percurso', segundos(m.tempo_s))]) +
      (r ? nota(`Em ${r.janela_s} s, ${r.indisponivel_s} s indisponíveis. ` +
        `Disponibilidade de ${porcentagem(e.disponibilidade_bp)} e cobertura de ${porcentagem(e.cobertura_bp)}. ` +
        `Recuperação em até ${r.recuperacao_s} s, perda de até ${r.perda_s} s.`) : '') +
      (e.pendencias?.length ? '<h3>O que impede o aceite</h3><ul>' +
        e.pendencias.map(k => '<li>' + esc(bloqueios[k]) + '</li>').join('') + '</ul>' : '') +
      `<details><summary>Dados da etapa</summary>${nota('Revisão Git · ' + e.revisao)}
      ${nota('SHA-256 do relatório · ' + e.relatorio)}${nota(e.avaliar_regra ?
        'Ensaio do Evolution autorizado.' : 'Ensaio do Evolution desativado.')}</details>`);
    return html;
  }

  function alertas(e) {
    if (['inicial','incidente','suspensa','interromper'].includes(e.estado)) return '';
    const alerta = tipo => acao(tipo, selecionar('motivo', 'Motivo', causas),
      tipo === 'incidente' ? 'Confirmo o incidente e o bloqueio de decisões.' : 'Confirmo a suspensão.', 'danger');
    return `<details class="emp-card"><summary>Incidentes e suspensão</summary>
      ${nota(e.modo === 'empresarial' ?
        'Incidente ou suspensão bloqueia novos despachos protegidos deste projeto. Avise o plantão. Chamadas em andamento, clientes individuais e demais agendas exigem intervenção separada.' :
        'O registro apenas interrompe o exercício. Em um incidente real, avise o plantão.')}
      ${alerta('incidente')}${sessao.papel === 'supervisor' ? alerta('suspender') : ''}</details>`;
  }

  function mostrar(e) {
    const h = e.evento;
    const titulo = (h ? 'Evento ' + e.versao + ' · ' : '') + estados[e.estado];
    const contexto = e.modo ? (e.modo === 'treino' ? 'Treinamento' : 'Empresarial') +
      ' · Alcance de ' + e.percentual + '% · Registro ' + e.versao : 'Defina as metas e o grupo que participará do piloto.';
    painel.innerHTML = `<div data-diario-estado="${esc(e.estado)}">
      <section class="emp-card">
        <div class="emp-actions"><h2>${esc(titulo)}</h2>
          <button type="button" data-diario-atualizar>${h ? 'Voltar ao estado atual' : 'Atualizar'}</button></div>
        ${nota(contexto)}
        ${h ? nota([data(h.instante), papeis[h.papel], etapas[h.acao], 'Somente leitura'].join(' · ')) : ''}
        ${nota(e.aceite_registrado ? 'Aceite empresarial registrado. Consulte a liberação dos despachos em Operação.' :
          'Sem aceite empresarial. Este diário não ativa serviços nem envia alertas externos.')}
      </section>
      ${indicadores(e)}
      ${!h && proximos[e.estado] ? cartao('Próximo passo', proximaEtapa(e)) : ''}
      ${h ? '' : alertas(e)}
      ${!h && e.versao ? cartao('Histórico', `<form data-diario="historico">
        ${numero('evento', 'Número do evento (1 a ' + e.versao + ')', 1, e.versao)}
        <div class="emp-actions">${botao('Consultar evento','')}</div></form>`) : ''}
    </div>`;
  }

  async function lerArquivo(f, nome) {
    if (!f.size || f.size > (nome === 'avaliacao' ? 16384 : 1048576)) {
      throw new Error('Selecione arquivos preenchidos dentro do tamanho indicado.');
    }
    const dados = new Uint8Array(await f.arrayBuffer());
    let texto = '';
    for (let i = 0; i < dados.length; i += 16384) texto += String.fromCharCode(...dados.subarray(i,i+16384));
    return btoa(texto);
  }

  async function pedido(form, e) {
    const tipo = form.dataset.diario;
    const f = new FormData(form);
    const n = k => Number(f.get(k));
    if (tipo === 'historico') return {acao:'estado', evento:n('evento')};
    const d = {acao:tipo, versao:e.versao};
    if (f.has('confirmar')) d.confirmar = true;
    if (tipo === 'preparar') {
      for (const k of ['operador','auditor','supervisor','relatorio']) d[k] = f.get(k);
      d.modo = f.get('modo') ?? e.modo;
      d.revisao = f.get('revisao') ?? e.revisao;
      d.percentual = n('percentual');
      d.avaliar_regra = f.has('avaliar_regra');
      d.metas = {disponibilidade_bp:Math.round(n('disponibilidade')*100), cobertura_bp:Math.round(n('cobertura')*100),
        rto_s:n('rto_s'),rpo_s:n('rpo_s'),tempo_s:n('tempo_s')};
    } else if (tipo === 'passo') {
      d.etapa = Object.keys(roteiro)[e.passos?.length || 0];
      d.erros = n('erros');
      d.dificuldade = f.has('dificuldade');
      if (d.etapa === 'decisao') d.decisao = f.get('decisao');
    } else if (tipo === 'decidir') d.decisao = f.get('decisao');
    else if (tipo === 'incidente' || tipo === 'suspender') d.motivo = f.get('motivo');
    else if (tipo === 'prever' || tipo === 'conferir' || tipo === 'auditar' || tipo === 'resolver') {
      let nomes;
      if (tipo === 'prever' || tipo === 'conferir') {
        if (tipo === 'conferir') d.previa = form.dataset.previa;
        d.custo_micros_usd = f.get('custo') === '' ? null : Math.round(n('custo')*1e6);
        nomes = ['relatorio','avaliacao'];
      } else if (tipo === 'auditar') {
        nomes = Object.keys(provas);
        for (const k of ['janela_s','indisponivel_s','recuperacao_s','perda_s']) d[k] = n(k);
        if (d.indisponivel_s > d.janela_s) throw new Error('A indisponibilidade supera a janela observada.');
      } else {
        nomes = ['recuperacao'];
        d.perda_s = n('perda_s');
      }
      d.arquivos = {};
      for (const k of nomes) d.arquivos[k] = await lerArquivo(f.get(k), k);
    }
    return d;
  }

  let atual, ocupado = false;
  async function atualizar(form) {
    if (ocupado) return;
    ocupado = true;
    if (form) form.inert = true;
    painel.setAttribute('aria-busy', 'true');
    const anterior = painel.querySelector('[role="alert"]');
    if (anterior) anterior.remove();
    const botoes = painel.querySelectorAll('button');
    botoes.forEach(b => b.disabled = true);
    let enviado = false;
    try {
      const d = form ? await pedido(form, atual) : {acao:'estado'};
      if (!painel.isConnected) return;
      enviado = true;
      const resultado = await api(d);
      if (!painel.isConnected) return;
      if (d.acao === 'prever') {
        const area = document.createElement('section');
        area.innerHTML = indicadores({metas:atual.metas, conferencia:resultado.conferencia}) +
          marcar('revisado', 'Conferi as métricas e o custo e quero registrar esta avaliação.', 'required') +
          '<div class="emp-actions">' + botao(etapas.conferir) + '</div>';
        form.dataset.diario = 'conferir';
        form.dataset.previa = resultado.conferencia.previa;
        const anterior = form.querySelector('button[type="submit"]');
        anterior.hidden = true;
        form.append(area);
        const invalidar = ev => {
          if (area.contains(ev.target)) return;
          form.removeEventListener('input', invalidar);
          form.dataset.diario = 'prever';
          delete form.dataset.previa;
          area.remove();
          anterior.hidden = false;
        };
        form.addEventListener('input', invalidar);
        form.inert = false;
        area.querySelector('h3').tabIndex = -1;
        area.querySelector('h3').focus();
        return;
      }
      atual = resultado;
      mostrar(atual);
      if (form) {
        const titulo = painel.querySelector('h2');
        titulo.tabIndex = -1;
        titulo.focus();
      }
    } catch (erro) {
      if (!painel.isConnected) return;
      const msg = document.createElement('p');
      msg.className = 'emp-error';
      msg.setAttribute('role','alert');
      msg.textContent = enviado ? 'Não foi possível confirmar a operação. Atualize o diário e confira a etapa, o acesso e as evidências antes de repetir.' :
        'Confira o tamanho dos arquivos e os valores dos campos.';
      if (!atual) painel.innerHTML = '<button type="button" data-diario-atualizar>Tentar novamente</button>';
      if (form) { form.inert = false; form.prepend(msg); }
      else painel.prepend(msg);
      msg.tabIndex = -1;
      msg.focus();
    } finally {
      ocupado = false;
      if (form) form.inert = false;
      painel.removeAttribute('aria-busy');
      botoes.forEach(b => b.disabled = false);
    }
  }
  painel.addEventListener('submit', ev => {
    ev.preventDefault();
    ev.stopPropagation();
    atualizar(ev.target);
  });
  painel.addEventListener('click', ev => {
    if (ev.target.closest('[data-diario-atualizar]')) atualizar();
  });
  painel.innerHTML = '<p role="status">Consultando o diário…</p>';
  await atualizar();
};
