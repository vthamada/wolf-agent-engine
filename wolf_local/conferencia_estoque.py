"""Comparação de saldos já projetados pelos conectores autorizados. Nenhuma escrita em canais."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html import escape
import json
from pathlib import Path

_CAMPOS = {"sku", "variante", "ml", "quando_ml", "olist", "quando_olist", "motivo"}
_MOTIVOS = {"sem_identificacao": "Sem variante identificável", "ambiguo": "Vínculo ambíguo",
            "nao_localizado": "Não localizado por SKU", "indisponivel": "Saldo indisponível",
            "falha": "Consulta falhou", "comparavel": "Comparável", "duplicado": "SKU repetido",
            "igual": "Igual", "divergente": "Divergente"}


def _data(x):
    dt = datetime.fromisoformat(x)
    if not dt.tzinfo:
        raise ValueError("Instante sem fuso.")
    return dt.astimezone(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M:%S")


def avaliar(amostra, *, teto=100):
    if type(teto) is not int or not 1 <= teto <= 100 or type(amostra) is not list or not 1 <= len(amostra) <= teto:
        raise ValueError("Volume fora do escopo.")
    linhas = []
    for x in amostra:
        if type(x) is not dict or x.keys() != _CAMPOS or x["motivo"] not in (
                "sem_identificacao", "ambiguo", "nao_localizado", "indisponivel", "falha", "comparavel"):
            raise ValueError("Projeção de estoque inválida.")
        if any(y is not None and (type(y) is not str or not y.strip() or len(y) > 160 or
                                  any(ord(c) < 32 for c in y)) for y in (x["sku"], x["variante"])):
            raise ValueError("Identificador inválido.")
        if any(y is not None and (type(y) is not int or abs(y) > 10**9) for y in (x["olist"], x["ml"])):
            raise ValueError("Saldo inválido.")
        if x["motivo"] == "comparavel" and any(v is None for v in x.values()):
            raise ValueError("Correspondência incompleta.")
        linhas.append(dict(x, quando_ml=_data(x["quando_ml"]),
                           quando_olist=_data(x["quando_olist"]) if x["quando_olist"] else None))
    contagem = Counter(r["sku"] for r in linhas if r["sku"])
    for r in linhas:
        if r["motivo"] == "comparavel":
            if contagem[r["sku"]] > 1:
                r["motivo"] = "duplicado"
            else:
                r["motivo"] = "igual" if r["ml"] == r["olist"] else "divergente"
    resumo = Counter(r["motivo"] for r in linhas)
    ref = sha256(json.dumps(amostra, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(linhas=linhas, contagens=dict(resumo), total=len(linhas),
                comparaveis=resumo["igual"] + resumo["divergente"], referencia=ref)


def relatorio(amostra, destino):
    """Arquivo local interativo. O operador pode salvar uma decisão vinculada ao resumo do lote."""
    r = avaliar(amostra)
    n = r["contagens"]
    cabecalho = ["SKU", "Variante", "Olist disponível", "Mercado Livre", "Diferença", "Situação",
                 "Leitura Olist", "Leitura ML", "Conferência manual"]
    corpo = []
    for i, v in enumerate(r["linhas"], 1):
        estado = v["motivo"]
        dif = v["ml"] - v["olist"] if estado in ("igual", "divergente") else None
        valores = [v["sku"], v["variante"], v["olist"], v["ml"], dif, _MOTIVOS[estado],
                   v["quando_olist"], v["quando_ml"]]
        linha = "".join("<td>" + (escape(str(x)) if x is not None else "—") + "</td>" for x in valores)
        corpo.append(f'<tr data-e="{estado}">{linha}<td><select aria-label="Revisar linha {i}">'
                     '<option value="">Pendente</option><option value="igual">Igual</option>'
                     '<option value="divergente">Divergente</option><option value="incerto">Inconclusiva</option>'
                     '</select></td></tr>')
    indicadores = [("Anúncios", r["total"]), ("Comparáveis", r["comparaveis"]),
                   ("Iguais", n.get("igual", 0)), ("Divergentes", n.get("divergente", 0)),
                   ("Inconclusivos", r["total"] - r["comparaveis"])]
    cards = "".join(f"<article>{k}<strong>{v}</strong></article>" for k, v in indicadores)
    colunas = "".join(f"<th>{t}</th>" for t in cabecalho)
    html = _MODELO.replace("@ref", r["referencia"]).replace("@cards", cards).replace(
        "@colunas", colunas).replace("@linhas", "".join(corpo))
    destino = Path(destino)
    if destino.suffix.lower() != ".html":
        raise ValueError("Destino deve ser um novo HTML.")
    with destino.open("x", encoding="utf-8") as f:
        f.write(html)
    return {k: v for k, v in r.items() if k != "linhas"}


_MODELO = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>WOLF · Conferência de estoque</title><style>
*{box-sizing:border-box}body{margin:3vw;background:#f7f6f2;color:#1b2225;font:15px/1.5 system-ui}
h1{font-size:clamp(24px,4vw,42px);margin:.3em 0}p{max-width:85ch}small{overflow-wrap:anywhere}
section{display:flex;flex-wrap:wrap;gap:12px;margin:22px 0}article{background:white;padding:16px;flex:1;border-radius:14px}
strong{display:block;font-size:26px}div{overflow:auto;max-height:65vh}table{width:100%;border-collapse:collapse;background:white}
th,td{padding:10px;text-align:left;border-bottom:1px solid #ddd}th{background:#243336;color:white;position:sticky;top:0}
tr[data-e=divergente]{background:#ffe4cf}tr[data-e=igual]{background:#edf8f2}
button,select,input{border:1px solid #a7b2ae;background:white;padding:9px;border-radius:8px;font:inherit}
button{background:#154f48;color:white;cursor:pointer}label{margin-right:12px}output{font-weight:600}
</style><body><b>WOLF / Nova Estrela · Homologação de leitura</b><h1>Conferência de estoque</h1>
<p>A Olist é a referência para o saldo disponível. A comparação exige SKU individual exato e variante identificada no Mercado Livre.
A diferença é o saldo do Mercado Livre menos o disponível na Olist. Horários de consulta em Brasília.
As fontes foram consultadas em momentos distintos. Um traço indica informação ausente.</p><section>@cards</section>
<p>Confira primeiro as divergências, reservas e horários. Quando faltar a variante, confira a grade no canal.
Se o SKU não for localizado, valide o vínculo com o cadastro da Olist. Não presuma saldo zero.
Nenhuma decisão nesta página altera os canais. A conferência é local. Salve a decisão antes de fechar.</p>
<section><button id="iniciar">Iniciar conferência</button><label>Mostrar
<select id="filtro"><option value="">Todos</option><option value="divergente">Divergentes</option>
<option value="igual">Iguais</option><option value="outros">Inconclusivos</option>
<option value="sem_identificacao">Sem variante</option><option value="nao_localizado">Não localizados</option>
<option value="pendente">Pendentes</option></select></label><output id="contagem"></output></section>
<div><table><thead><tr>@colunas</tr></thead><tbody>@linhas</tbody></table></div>
<section><label>Decisão <select id="decisao"><option value="pendente">Pendente</option>
<option value="corrigir">Corrigir</option><option value="interromper">Interromper</option>
<option value="aceitar">Aceitar esta amostra</option></select></label>
<label>Dificuldades ou erros <input maxlength="240" id="obs"></label><button id="salvar">Salvar avaliação</button></section>
<p id="aviso" role="status"></p><small>Referência SHA-256 · @ref</small>
<script>
const el=id=>document.getElementById(id), linhas=[...document.querySelectorAll('tbody tr')];
let inicio=null;
function semPrevisao(tr){
 return !['igual','divergente'].includes(tr.dataset.e)&&tr.querySelector('select').value==='divergente'
}
function calcular(){
 let m={acertos:0,omissoes:0,falsos_positivos:0,inconclusivos:0,pendentes:0};
 for(let tr of linhas){
  let real=tr.querySelector('select').value,prev=tr.dataset.e;
  if(!real)m.pendentes++;
  else if(real==='incerto'||!['igual','divergente'].includes(prev))m.inconclusivos++;
  else if(real===prev)m.acertos++;
  else if(real==='divergente')m.omissoes++;
  else m.falsos_positivos++;
 }
 el('contagem').textContent=(linhas.length-m.pendentes)+' de '+linhas.length+' revisados · '+m.omissoes+' omissões · '+m.falsos_positivos+' falsos positivos · '+linhas.filter(semPrevisao).length+' divergências sem previsão';
 return m
}
function iniciar(){if(inicio===null)inicio=performance.now();el('iniciar').textContent='Conferência iniciada'}
el('iniciar').onclick=iniciar;
for(let tr of linhas)tr.querySelector('select').onchange=()=>{iniciar();calcular()};
el('filtro').onchange=()=>{let f=el('filtro').value;for(let tr of linhas){
 tr.hidden=f==='pendente'?!!tr.querySelector('select').value:f==='outros'?['igual','divergente'].includes(tr.dataset.e):!!f&&tr.dataset.e!==f}};
el('salvar').onclick=()=>{
 const m=calcular(),d=el('decisao').value;
 const segundos=inicio===null?null:Math.floor((performance.now()-inicio)/1000);
 if(d==='aceitar'&&!segundos){el('aviso').textContent='Inicie a conferência para medir o tempo antes de aceitar.';return}
 if(d==='aceitar'&&linhas.some(semPrevisao)){el('aviso').textContent='Há divergências sem previsão. Registre correção ou interrupção.';return}
 if(d==='aceitar'&&(m.pendentes||m.omissoes||m.falsos_positivos||!m.acertos)){el('aviso').textContent='Revise todas as linhas e trate os erros antes do aceite.';return}
 const dados={referencia:'@ref',decisao:d,metricas:m,segundos,
 data:new Date().toISOString(),observacoes:el('obs').value,avaliacoes:linhas.map(tr=>tr.querySelector('select').value)};
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(dados)],{type:'application/json'}));
 a.download='avaliacao-wolf.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
};calcular()
</script></body></html>"""
