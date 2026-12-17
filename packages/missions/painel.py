"""Relatório HTML estático. Apenas a projeção autorizada de quatro execuções locais."""

from html import escape


_CSS = """
:root{color-scheme:light;--ink:#142b30;--green:#096753;--hint:#4a666b;--line:#d8e2e1;--lime:#d2fc84}
*{box-sizing:border-box}body{background:#f2f5f3;color:var(--ink);margin:0;font:15px/1.48 'Segoe UI',system-ui,sans-serif}
main,.bar{width:min(1140px,92%);margin:auto}header{background:#102d32;color:white}.bar,.row,.brand,.num{display:flex;align-items:center;gap:12px}
.bar,.row{justify-content:space-between}.bar{padding:19px 0}.brand{font-size:18px;font-weight:760;letter-spacing:2px}
.brand span{font-size:12px;color:#c1d0d1;font-weight:500;border-left:1px solid #487173;padding-left:16px;letter-spacing:1px}
.offline{color:var(--lime);font-size:12px;font-weight:650}.offline:before{content:'●';padding-right:8px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(26px,4vw,37px);letter-spacing:-1.2px}h2{font-size:19px;letter-spacing:-.45px}
h3{font-size:16px}main{padding:32px 0}p,.muted,small{color:var(--hint)}p{margin-top:5px}small{font-size:13px}
.tabs{display:flex;gap:22px;border-bottom:1px solid #c5d5d2;margin:25px 0 21px;overflow:auto}
label{white-space:nowrap;color:var(--hint);cursor:pointer;font-weight:600;padding:9px 4px 13px;border-bottom:3px solid transparent}
label:hover{color:#0c211f;border-color:#9bb4af}label span,.meta,code,time{font:600 12px/1.4 Consolas,monospace}
label span{margin-right:7px}.meta{text-transform:uppercase;letter-spacing:1px;color:#54737a}
input{position:absolute;left:-9999px}article{display:none}
.hero{background:#14383c;border-radius:15px;color:white;padding:20px 25px 24px}.hero .meta{color:#b1c7c5}
.hero h2{font-size:22px}.hero p,.hero small{color:#d3e0df}.hero b{color:var(--lime)}
.stats,.columns{display:grid;gap:18px}.stats{grid-template-columns:repeat(4,1fr);border-top:1px solid #416165;margin-top:20px;padding-top:17px}
.num{margin-top:2px;font-size:30px;font-weight:630;line-height:1.3;font-variant-numeric:tabular-nums}
.columns{grid-template-columns:1fr 1.15fr;margin:18px 0;align-items:start}.card{background:white;border:1px solid var(--line);border-radius:15px;padding:21px}
.card+.card{margin-top:18px}.card p{font-size:14px}
.badge{display:inline-block;background:#d7f2df;color:#14513b;white-space:nowrap;padding:5px 10px;border-radius:20px;font-size:12px;font-weight:650}
.warn{background:#ffedc0;color:#78420d}.bad{background:#f7deda;color:#81342c}
ol{list-style:none;margin:12px 0 0;padding:0}li{display:flex;gap:13px;position:relative;padding:9px 0}
time{margin-top:4px;min-width:36px;text-align:right}li:before{content:'';position:absolute;width:1px;background:#a7cbc1;left:54px;top:20px;bottom:-20px}
li:last-child:before{display:none}li i{position:relative;margin-top:6px;background:var(--green);border:2px solid white;outline:1px solid #9dcabc;border-radius:50%;width:11px;height:11px}
li i.wait{background:#c37510;outline-color:#f5c579}li strong{display:block;font-weight:600}li small{display:block}
table{border-collapse:collapse;width:100%;text-align:left;margin:12px 0 0;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid #e6ece9;padding:8px 6px;font-size:14px}th{font-weight:550;font-size:12px;color:var(--hint);background:#f4f7f6}
tr:last-child td{border:none}td code{font-size:14px}td:last-child,th:last-child{text-align:right}
details{margin-top:16px;border-top:1px solid var(--line);padding-top:15px}summary{cursor:pointer;color:var(--green);font-weight:600}
.note{margin-top:14px;border-left:3px solid #168169;background:#eff8f3;padding:11px 14px}
footer{font-size:13px;color:var(--hint);padding:5px 0 20px}.scroll{overflow-x:auto}
@media(max-width:740px){.columns{grid-template-columns:minmax(0,1fr)}.stats{grid-template-columns:1fr 1fr}.row{align-items:start;flex-wrap:wrap}.card,.hero{padding:16px}.brand span{display:none}.tabs{display:grid;grid-template-columns:1fr 1fr;gap:3px 10px}.tabs label{font-size:14px;white-space:normal;padding:8px 2px}main{padding:22px 0}.num{font-size:25px}li i{flex-shrink:0}}
@media print{.tabs,header{display:none}article{display:block;break-before:page}.hero,.hero p,.hero small,.hero .meta,.hero b{background:white;color:#111}.columns{display:block}.card{break-inside:avoid}}
"""

_ESTADOS = {"pronta": "Leitura autorizada", "espera": "Aguardando a fonte",
            "delegada": "Revisão delegada", "coletada": "Coleta encerrada",
            "conferida": "Cobertura conferida", "aprovacao": "Aguardando aprovação",
            "concluida": "Relatório aprovado", "revisao": "Revisão necessária"}
_QUALIDADES = {"known": "Conhecido", "missing": "Ausente", "failed": "Falha"}
_MOTIVOS = {"dado_ausente": "Revisar cadastro", "consulta_falhou": "Revisar consulta",
            "valor_zero": "Conferir valor zero"}
_MODOS = {"deterministico": "Conferência local", "delegado": "Revisor delegado", "central": "Revisão central"}
_TENTATIVAS = {"tardia_descartada": "Resposta tardia descartada", "ok": "Resposta aceita",
               "quota": "Cota esgotada", "timeout": "Tempo esgotado", "invalida": "Resposta inválida"}


def _e(x):
    return escape(str(x))


def _tabela(colunas, linhas):
    cabecalho = "".join(f"<th>{_e(h)}</th>" for h in colunas)
    corpo = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in linha) + "</tr>" for linha in linhas)
    return f'<div class="scroll"><table><thead><tr>{cabecalho}</tr></thead><tbody>{corpo}</tbody></table></div>'


def _cenario(i, s):
    org, projeto, tarefa, versao = map(_e, s["escopo"])
    pendente = s["estado"] != "concluida"
    parcial = s["coleta"] == "partial"
    estado = "Revisão necessária" if pendente else "Coleta parcial" if parcial else "Concluída"
    aviso = "warn" if pendente or parcial else ""
    if pendente:
        nota = "O provedor atingiu a cota. Sem alternativa autorizada, a missão aguarda o supervisor."
    elif parcial:
        nota = "A fonte recusou três consultas de i05. O relatório foi aprovado com uma falha explícita."
    elif projeto == "beta":
        nota = "Com a mesma tarefa e o mesmo ID, i01 vale 81 neste projeto e 4 em alpha."
    else:
        nota = "A consulta de i05 foi retomada em t=3. Os quatro itens já confirmados foram preservados."
    stats = "".join(f'<div><small>{k}</small><div class="num">{_e(v)}</div></div>' for k, v in (
        ("Itens confirmados", len(s["resultados"])), ("Consultas à fonte", s["leituras"]),
        ("Eventos repetidos filtrados", s["repetidos"]), ("Chamadas simuladas", s["chamadas"])))
    passos = []
    for p in s["passos"]:
        info = f'{p["confirmados"]} itens · {p["leituras"]} consultas'
        if p["proximo"] is not None:
            info = f'HTTP 429 · tentar em t={p["proximo"]} · {p["leituras"]} consultas'
        if p["dono"]:
            info += " · " + p["dono"]
        marca = "wait" if p["estado"] in ("espera", "revisao") else ""
        passos.append(f'<li><time>t={p["agora"]}</time><i class="{marca}"></i><div>'
                      f'<strong>{_ESTADOS[p["estado"]]}</strong><small>{_e(info)}</small></div></li>')
    qualidade = {"known": "", "failed": "bad", "missing": "warn"}
    registros = _tabela(("Item", "Qualidade", "Valor"), (
        (f'<code>{_e(r["item"])}</code>',
         f'<span class="badge {qualidade[r["quality"]]}">{_QUALIDADES[r["quality"]]}</span>',
         "—" if r["value"] is None else _e(r["value"])) for r in s["resultados"]))
    propostas = _tabela(("Ordem", "Proposta", "Item"), (
        (f'P{r["prioridade"]}', _MOTIVOS[r["motivo"]], f'<code>{_e(r["item"])}</code>')
        for r in s["propostas"])) if s["propostas"] else (
            "<p>Aguardando revisão. Nenhuma proposta liberada.</p>" if pendente
            else "<p>Nenhuma revisão sugerida para esta coleta.</p>")
    leituras = _tabela(("Item", "Tentativa", "Instante", "Resposta"), (
        (_e(r["item"]), r["attempt"], f't={r["time"]}', "429" if r["outcome"] == "rate_limited"
         else _QUALIDADES[r["outcome"]]) for r in s["trilha"] if "tool" in r))
    tentativas = "".join(f'<p>{t["numero"]} · {_e(t["provedor"])} · {_TENTATIVAS[t["desfecho"]]}</p>'
                         for t in s["tentativas"])
    cobertura = ("Sem consolidação." if pendente else
                 "Omissão no rascunho corrigida pelos recibos de " + ", ".join(map(_e, s["omitidos"])) + "."
                 if s["omitidos"] else "Todos os itens foram incluídos.")
    return f"""
    <article id="c{i}">
     <div class="hero">
      <div class="row"><div><div class="meta">{org} / {tarefa} / {versao}</div>
       <h2>Projeto {projeto} <b>·</b> {_MODOS[s["modo"]]}</h2></div><span class="badge {aviso}">{estado}</span></div>
      <p>{nota}</p><div class="stats">{stats}</div>
     </div>
     <div class="columns">
      <div><section class="card"><div class="row"><h2>Histórico da missão</h2><span class="meta">Tempo lógico</span></div>
       <ol>{''.join(passos)}</ol></section>
       <section class="card"><h2>Conferência</h2>{tentativas}<p class="note">{cobertura}</p>
       <p>{s["mensagens"]} mensagens entre agentes · {s["consolidacoes"]} consolidações</p></section></div>
      <div><section class="card"><div class="row"><h2>Fila de revisão</h2><span class="meta">{_e(s["perfil"])}</span></div>
       {propostas}</section>
       <section class="card"><h2>Evidências da coleta</h2><p>Valores sintéticos sem unidade. O traço indica valor desconhecido.</p>
       {registros}<details><summary>Consultar tentativas por item</summary>{leituras}</details></section></div>
     </div>
    </article>"""


def painel(casos):
    controles, abas, paginas, estilos = [], [], [], []
    for i, (nome, s) in enumerate(casos, 1):
        marcado = "checked" if i == 1 else ""
        controles.append(f'<input id="t{i}" type="radio" name="caso" aria-label="{_e(nome)}" {marcado}>')
        abas.append(f'<label for="t{i}"><span>0{i}</span>{_e(nome)}</label>')
        paginas.append(_cenario(i, s))
        estilos.append(f'#t{i}:checked~#c{i}{{display:block}}'
                       f'#t{i}:checked~.tabs label[for=t{i}]{{color:#08614c;border-color:#087a60}}'
                       f'#t{i}:focus-visible~.tabs label[for=t{i}]{{outline:2px solid #08614c;outline-offset:-3px}}')
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>WOLF · Supervisão de missões</title><style>{_CSS}{''.join(estilos)}</style></head>
    <body><header><div class="bar"><div class="brand">
    <svg viewBox="0 0 36 32" width="33" height="30" aria-hidden="true">
    <path fill="#d2fc84" d="M1 2l12 9 5-4 5 4 12-9-4 17-13 12L5 19z"/>
    <path fill="#14383c" d="M6 9l11 8 1 9-5-7-5-2zm24 0-11 8-1 9 5-7 5-2z"/></svg>
    WOLF <span>AGENT ENGINE</span></div><div class="offline">Ensaio local</div></div></header>
    <main><h1>Supervisão de missões</h1><p>Explore quatro execuções sintéticas. As aprovações foram simuladas.</p>
    {''.join(controles)}<div class="tabs">{''.join(abas)}</div>{''.join(paginas)}
    <footer>WOLF · Estudo 001 / Contratos v1 · Relatório offline. Nenhuma ação comercial ou consulta externa.</footer>
    </main></body></html>"""
