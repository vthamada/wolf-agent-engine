"""Coordenação local de pareceres sobre duas missões aprovadas."""

from contextlib import nullcontext
import json
from threading import get_ident
from time import monotonic_ns

from extensions.local.analistas import MODELOS, MOTIVOS
from packages.orchestration import conferencia, prioridades, treinos
from packages.core import execucao
from packages.orchestration.comparacao import indices, _tipo
from packages.orchestration.consultas import Consultas, referencia
from packages.core.identidade import chave_registro
from packages.providers.processo import _Omissao, _conferir, _conferir_remoto, despachar
from packages.agents.roteamento import Rota, selecionar
from packages.agents.times import obter, usa_hermes


PADRAO = {
    "integridade": {"provedor": "local", "modelo": "cobertura"},
    "variacao": {"provedor": "processo", "modelo": "robusto"},
}
ORDEM = ("integridade", "variacao", "consolidacao")
FIM = ("concluida", "cancelada")


def _perfis(perfis):
    if perfis is None:
        return {k: dict(p) for k, p in PADRAO.items()}
    if type(perfis) is not dict or perfis.keys() != MODELOS.keys():
        raise ValueError("Configure os dois especialistas.")
    for etapa, p in perfis.items():
        if (type(p) is not dict or p.keys() != {"provedor", "modelo"}
                or p["provedor"] not in ("local", "processo") or p["modelo"] not in MODELOS[etapa]):
            raise ValueError("Configuração de especialista inválida.")
    return perfis


def _exigir(condicao):
    if not condicao:
        raise ValueError("Parecer ou histórico incompatível com a revisão.")


class _AntesDoEnvio:
    """Uma permissão síncrona. A tentativa só existe depois do commit da reserva."""

    def __init__(self, reservar):
        self.reservar = reservar
        self.dono = get_ident()
        self.fase = "ambiente"
        self.erro = None
        self.pendente = None
        self.repetido = False

    def __call__(self):
        if self.dono != get_ident() or self.reservar is None:
            self.repetido = True
            raise PermissionError("Não há autorização para outro envio.")
        reservar, self.reservar = self.reservar, None
        self.fase = "reserva"
        try:
            self.pendente = reservar()
        except Exception as erro:
            # O transporte pode converter erros em falhas de protocolo.
            # A fila precisa reconhecer a própria falha de acesso, trava ou commit.
            self.erro = erro
            raise


def revisoes(db, ler, agora):
    """Abre cada par uma vez e valida sua sequência, inclusive ao restaurar cópias."""
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='analises'").fetchone():
        return []
    linhas = []
    for a, b in db.execute("SELECT DISTINCT anterior, atual FROM analises"):
        revisao = Revisao(db, ler(a), ler(b), ler=ler)
        for _, s in revisao.sequencia(agora):
            ultimo = s["historico"][-1]["instante"]
            linhas.append(dict(anterior=a, atual=b, rodada=s["rodada"], vigente=False,
                               estado=s["estado"], atualizado=ultimo, expirou=s["expirou"],
                               pedido=s["pedido"], achados=len(s["achados"]), pareceres=s["pareceres"]))
            if "equipe" in s:
                linhas[-1].update({k: s[k] for k in ("equipe", "versao", "saldo", "teto", "tentativas")})
            if "base" in s:
                linhas[-1].update(base=s["base"], consultas=len(s["consultas"]),
                                  respondidas=sum(c["estado"] == "respondida" for c in s["consultas"]))
            if "conferencia" in s:
                linhas[-1]["conferencia"] = s["conferencia"]
        linhas[-1]["vigente"] = True
    return sorted(linhas, key=lambda s: (s["estado"] in FIM, -s["atualizado"], -s["rodada"],
                                        s["anterior"], s["atual"]))


class Revisao:
    """O índice do projeto guarda os recibos. Só o controlador conhece os IDs externos."""

    def __init__(self, db, anterior, atual, *, usuario=None, revalidar=None, ler=None, hermes=None,
                 turno=nullcontext, auditar_revisao=None):
        self.turno = turno
        self.auditar_revisao = auditar_revisao
        self.hermes = hermes
        self.usuario = usuario
        self.revalidar = revalidar
        self.ler = ler
        self.atual = atual
        self.base = None
        self.consultas = None
        self.db = db
        self.escopo = db.execute("SELECT org, nome FROM projeto").fetchone()
        origem, destino = indices(anterior, atual)
        self.indices = (origem, destino)
        self.par = (anterior["codigo"], atual["codigo"])
        self.contexto = chave_registro(["analise-v1", anterior["pedido"], atual["pedido"]])
        self.itens = {}
        self.mudancas = {}
        self.linhas = {"integridade": [], "variacao": []}
        for i, item in enumerate(sorted(origem.keys() | destino.keys()), 1):
            ref = f"r{i:05}"
            qa, a = origem.get(item, ("fora", None))
            qb, b = destino.get(item, ("fora", None))
            self.itens[ref] = dict(item=item, antes=a, depois=b, qualidade_antes=qa, qualidade_depois=qb)
            if (qa, a) != (qb, b):
                self.mudancas[ref] = _tipo(origem.get(item), destino.get(item))
            self.linhas["integridade"].append([ref, qa, None, qb, None])
            if qa == qb == "known":
                self.linhas["variacao"].append([ref, qa, a, qb, b])

    def fontes(self, base):
        indices_usados = (*self.indices, self._base(base)[1]) if base is not None else self.indices
        return [treinos.assinatura(indice) for indice in indices_usados]

    def _base(self, codigo):
        if self.base is None or self.base[0]["codigo"] != codigo:
            self.base = referencia(codigo, self.ler, self.atual, self.par)
        return self.base

    def _recibo(self, etapa, retorno):
        refs = {r[0] for r in self.linhas[etapa]}
        _exigir(type(retorno) is list and len(retorno) <= len(refs))
        ultimo = ""
        for r in retorno:
            _exigir(type(r) is dict and r.keys() == {"ref", "motivo"} and type(r["ref"]) is str
                     and r["ref"] in refs and r["ref"] > ultimo and r["motivo"] in MOTIVOS[etapa])
            ultimo = r["ref"]

    def _projetar(self, registro, rodada, agora):
        """Reconstitui decisões e achados sem repetir nenhum cálculo de especialista."""
        _exigir(registro["contexto"] == self.contexto and type(registro["rodada"]) is int
                and registro["rodada"] == rodada)
        versao = self.db.execute("SELECT versao FROM projeto").fetchone()[0]
        execucao.conferir(self.escopo, registro, versao)
        rota = Rota(self.db, registro["equipe"]) if "equipe" in registro else None
        if rota:
            _exigir("perfis" not in registro)
        self.consultas = None
        if "base" in registro:
            _exigir(rota and type(registro["base"]) is dict and 5 <= versao <= 32
                    and versao not in (13, 14, 23, 24))
            base, indice = self._base(registro["base"].get("codigo"))
            _exigir(registro["base"] == base)
            self.consultas = Consultas(registro, self.itens, indice)
        perfis = rota.perfis if rota else _perfis(registro["perfis"])
        if usa_hermes(perfis):
            _exigir(15 <= versao <= 32 and self.consultas is not None)
        if rota and rota.treinos:
            base = registro["base"]["codigo"] if self.consultas else None
            fontes = set(self.fontes(base))
            codigos = set(self.par) | ({base} if base is not None else set())
            usados, assinaturas = rota.origens
            if codigos.intersection(usados) or fontes.intersection(assinaturas):
                raise PermissionError("Use relatórios diferentes dos usados no treino e em seus antecessores, "
                                      "inclusive a base.")
        estado, validade, recibos, historico = "pronta", None, {}, []
        etapas = {"integridade": "pronta", "variacao": "pronta", "consolidacao": "bloqueada"}
        achados = []
        automaticos, inclusoes = set(), set()
        supervisao = conferencia.Conferencia()
        for e in registro["eventos"]:
            acao, etapa, t = e["acao"], e["etapa"], e["instante"]
            _exigir(type(t) is int and t >= (historico[-1]["instante"] if historico else 0))
            _exigir(estado not in FIM)
            if not self.consultas or acao != "confirmar" or etapa not in MODELOS:
                _exigir(not {"pedidos", "respostas", "vinculo"}.intersection(e))
            sugestoes = rota.aplicar(e, self.linhas) if rota else None
            if not historico:
                _exigir(acao == "criar" and etapa == "supervisor")
            elif rota and acao in ("reservar", "falhar", "resolver", "redirecionar"):
                _exigir(estado == "pronta" and etapas.get(etapa) == "pronta")
            elif acao == "confirmar":
                _exigir(estado == "pronta" and etapas.get(etapa) == "pronta")
                if etapa == "consolidacao":
                    _exigir(recibos.keys() == MODELOS.keys())
                    estado, validade = "revisao", t + 300
                else:
                    self._recibo(etapa, e["achados"])
                    recibos[etapa] = e["achados"]
                    lote = {}
                    for r in e["achados"]:
                        lote[r["ref"]] = dict(**self.itens[r["ref"]], motivo=r["motivo"], etapa=etapa)
                    if self.consultas:
                        adicionais = self.consultas.confirmar(e)
                        _exigir(lote.keys().isdisjoint(adicionais))
                        lote.update(adicionais)
                    if sugestoes is not None:
                        _exigir(lote.keys() == sugestoes.keys())
                        for ref, prioridade in sugestoes.items():
                            lote[ref]["prioridade"] = prioridade
                    automaticos.update(lote)
                    achados.extend(lote.values())
                    if len(recibos) == 2:
                        etapas["consolidacao"] = "pronta"
                etapas[etapa] = "concluida"
            elif acao == "cancelar" and etapa == "supervisor":
                estado = "cancelada"
            elif acao in ("incluir", "retirar") and etapa == "supervisor":
                ref = e["ref"]
                _exigir(estado == "revisao" and t < validade and ref in self.mudancas
                         and ref not in automaticos and (ref in inclusoes) == (acao == "retirar"))
                if acao == "incluir":
                    inclusoes.add(ref)
                else:
                    if ref in supervisao.marcas:
                        raise PermissionError("Desmarque o achado antes de retirar a inclusão manual.")
                    inclusoes.remove(ref)
            elif acao in conferencia.ACOES and etapa == "supervisor":
                _exigir(estado == "revisao" and t < validade)
                supervisao.aplicar(e, automaticos, inclusoes)
            elif acao == "aprovar" and etapa == "supervisor":
                _exigir(estado == "revisao" and t < validade)
                supervisao.verificar(automaticos, inclusoes)
                estado = "concluida"
            elif acao == "renovar" and etapa == "supervisor":
                _exigir(estado == "revisao")
                validade = t + 300
            else:
                raise ValueError("Ação inválida no histórico.")
            historico.append(dict(acao=acao, etapa=etapa, instante=t))
            if "usuario" in e:
                historico[-1]["usuario"] = e["usuario"]
            if acao == "redirecionar":
                historico[-1].update(de=e["de"], para=e["para"])
            if acao in ("incluir", "retirar"):
                historico[-1]["referencia"] = e["ref"]
            if acao in conferencia.ACOES:
                historico[-1].update(quantidade=len(e["refs"]), referencias=e["refs"])
        outros = []
        if etapas["consolidacao"] == "concluida":
            for ref, motivo in self.mudancas.items():
                if ref in inclusoes:
                    achados.append(dict(**self.itens[ref], etapa="supervisor", motivo=motivo))
                elif ref not in automaticos:
                    outros.append(dict(**self.itens[ref], motivo=motivo))
        _exigir(historico and len({r["item"] for r in achados}) == len(achados))
        resumo = rota.resumo(estado) if rota else {"estado": estado}
        resumo.update(supervisao.projetar(self.itens, achados))
        if self.consultas:
            resumo.update(self.consultas.resumo(estado))
        if resumo["estado"] in ("bloqueada", "incerta"):
            etapas[resumo["tentativas"][-1]["etapa"]] = resumo["estado"]
        return dict(anterior=self.par[0], atual=self.par[1], rodada=rodada, **resumo, etapas=etapas,
                    pedido=chave_registro(registro), perfis=perfis, historico=historico, achados=achados,
                    outras_mudancas=outros, inclusoes=len(inclusoes),
                    validade=validade, expirou=estado == "revisao" and agora >= validade,
                    leituras=0, chamadas_externas=0, pareceres=len(recibos), itens=len(self.itens))

    def sequencia(self, agora):
        """A mesma linha do tempo rege listagem, conferência, exportação e despacho."""
        linhas = self.db.execute("""SELECT rodada, dados, resumo FROM analises
                                 WHERE anterior=? AND atual=? ORDER BY rodada""", self.par)
        encerrada = True
        ultimo = 0
        for esperado, (rodada, dados, resumo) in enumerate(linhas, 1):
            _exigir(encerrada and rodada == esperado)
            registro = json.loads(dados)
            _exigir(chave_registro(registro) == resumo)
            s = self._projetar(registro, rodada, agora)
            _exigir(ultimo <= s["historico"][0]["instante"])
            ultimo = s["historico"][-1]["instante"]
            _exigir(ultimo <= agora)
            encerrada = s["estado"] in FIM
            yield registro, s

    def _salvar(self, registro, evento, corte, *, inclusoes=()):
        anterior = chave_registro(registro)
        # Uma seleção de inclusões produz eventos individuais compatíveis com a
        # versão anterior e um único UPDATE condicionado ao pedido original.
        for novo in (evento, *inclusoes):
            if self.usuario:
                novo["usuario"] = self.usuario
            execucao.vincular(self.escopo, registro, novo)
            registro["eventos"].append(novo)
        rodada = registro["rodada"]
        with self.db:
            if evento["acao"] == "criar" and "base" in registro:
                # A primeira rodada com consultas e o novo formato são indivisíveis.
                self.db.execute("UPDATE projeto SET versao=versao+2 WHERE versao IN (3,4)")
            if evento["acao"] == "reservar":
                # Clientes antigos não podem resolver um turno ainda ativo em outro processo.
                self.db.execute("""UPDATE projeto SET versao=(CASE WHEN versao IN (21,22) THEN 28 ELSE 26 END)
                                  -(versao%2) WHERE versao BETWEEN 3 AND 22""")
            if evento["acao"] == "redirecionar":
                # A decisão e a exigência de um leitor que a compreenda são indivisíveis.
                self.db.execute("""UPDATE projeto SET versao=(CASE WHEN versao IN (21,22,27,28)
                                  THEN 32 ELSE 30 END)-(versao%2) WHERE versao < 29""")
            if evento["acao"] in conferencia.ACOES:
                # A instalação anterior precisa recusar o projeto inteiro antes de tentar aprová-lo.
                self.db.execute("""UPDATE projeto SET versao=(CASE WHEN versao < 3 THEN 14 ELSE 12 END)-(versao%2)
                                 WHERE versao < 11""")
            estado = self._projetar(registro, rodada, evento["instante"])
            valores = (json.dumps(registro), estado["pedido"], *self.par, rodada)
            if evento["acao"] == "criar":
                self.db.execute("""INSERT INTO analises (dados,resumo,anterior,atual,rodada)
                                VALUES (?,?,?,?,?)""", valores)
            else:
                cursor = self.db.execute("""UPDATE analises SET dados=?,resumo=?
                                WHERE anterior=? AND atual=? AND rodada=? AND resumo=?""", (*valores, anterior))
                if cursor.rowcount != 1:
                    raise PermissionError("Revisão desatualizada.")
            if self.auditar_revisao is not None:
                self.auditar_revisao(self.db, evento["instante"], rodada, evento["acao"],
                                     evento["etapa"], estado["estado"])
            if corte:
                corte("antes_commit", evento["etapa"])
        if corte:
            corte("apos_commit", evento["etapa"])
        return estado

    def _executar_agente(self, registro, s, nome, agora, corte):
        perfil = s["perfis"][nome]
        provedor = s["proximo_provedor"]
        if provedor == "hermes" and not callable(self.hermes):
            raise PermissionError("Reabra a rodada no laboratório com o canal Hermes disponível.")
        reserva = dict(acao="reservar", etapa=nome, instante=agora, provedor=provedor,
                       **execucao.identidade(provedor))
        if provedor != "hermes" and "triagem" in perfil and perfil["triagem"] != "regra:impacto":
            _exigir(reserva["modelo_ia"] is None)
            reserva["modelo_ia"] = perfil["triagem"]
        treino = None
        if "treino" in perfil:
            info, dados = treinos.obter(self.db, perfil["treino"])
            treino = dados["exemplos"][nome]
            reserva.update(treino=info["treino"], resumo_treino=info["resumo"])
        consulta = self.consultas.preparar(nome) if self.consultas else None
        if provedor == "hermes" and isinstance(self.hermes, execucao.CanalPreparavel):
            pendente, evento = self._preparar_envio(registro, s, reserva, perfil, consulta, treino, corte)
        else:
            pendente = self._salvar(registro, reserva, corte)
            with self.turno():
                if corte:
                    corte("apos_reserva", nome)
                evento = self._parecer(perfil, nome, provedor, consulta, treino)

        # O turno pode ter durado mais que a sessão ou ter havido revogação.
        # O recibo só é aceito na reserva original e sob a mesma autorização.
        if self.revalidar:
            agora = self.revalidar()
        self._conferir_rodada(registro, pendente)
        evento.update(etapa=nome, instante=agora)
        if corte:
            corte("apos_retorno", nome)
        return self._salvar(registro, evento, corte)

    def _conferir_rodada(self, registro, esperado):
        atual = self.db.execute("""SELECT rodada, resumo, dados FROM analises
            WHERE anterior=? AND atual=? ORDER BY rodada DESC LIMIT 1""", self.par).fetchone()
        if atual != (registro["rodada"], esperado["pedido"], json.dumps(registro)):
            raise PermissionError("A reserva foi alterada durante o parecer.")

    def _preparar_envio(self, registro, s, reserva, perfil, consulta, treino, corte):
        """Negocia sem expor o pedido ao servidor. Conserva a trava do par até o retorno."""
        nome = reserva["etapa"]
        with self.turno() as intervir:
            fim = monotonic_ns() + perfil["timeout"] * 1_000_000_000

            def reservar():
                with intervir():
                    reserva["instante"] = self.revalidar()
                    self._conferir_rodada(registro, s)
                    if monotonic_ns() >= fim:
                        raise execucao.PreparoIndisponivel("reserva")
                    pendente = self._salvar(registro, reserva, corte)
                if corte:
                    corte("apos_reserva", nome)
                return pendente

            autorizacao = _AntesDoEnvio(reservar)

            def transporte(*args, **opcoes):
                resultado = self.hermes(*args, **opcoes, antes_de_enviar=autorizacao)
                if autorizacao.pendente is None or autorizacao.repetido:
                    raise execucao.TurnoInterrompido()
                return resultado

            try:
                evento = self._parecer(perfil, nome, "hermes", consulta, treino, transporte=transporte)
            finally:
                autorizacao.reservar = None
            if autorizacao.erro is not None:
                raise autorizacao.erro from None
            if autorizacao.pendente is None:
                raise execucao.PreparoIndisponivel(autorizacao.fase)
            if autorizacao.repetido or evento.get("motivo") == "tempo":
                # A partir da reserva não há autorização automática para repetir o turno.
                evento = dict(acao="falhar", motivo="interrompida", duracao_ms=evento["duracao_ms"])
            return autorizacao.pendente, evento

    def _parecer(self, perfil, nome, provedor, consulta, treino=None, *, transporte=None):
        """Usa somente as projeções já preparadas, fora da trava geral do projeto."""
        opcoes = {"consulta": [r.copy() for r in consulta]} if consulta is not None else {}
        lote = [r.copy() for r in self.linhas[nome]]
        inicio = monotonic_ns()
        try:
            if provedor in ("acp", "hermes"):
                from packages.providers.acp import despachar as executar_acp
                if provedor == "hermes":
                    opcoes["transporte"] = transporte if transporte is not None else self.hermes
                resultado = executar_acp(nome, perfil["modelo"], lote,
                                         timeout=perfil["timeout"], **opcoes)
            else:
                resultado = despachar(provedor, nome, perfil["modelo"], lote,
                                      timeout=perfil["timeout"], **opcoes)
            # Conferir a entrega antes da triagem. A releitura de um recibo continua sem inferência.
            if consulta is None:
                _conferir_remoto(nome, perfil["modelo"], self.linhas[nome], resultado)
            else:
                _conferir(nome, perfil["modelo"], self.linhas[nome], resultado, consulta=consulta)
        except TimeoutError:
            evento = dict(acao="falhar", motivo="tempo")
        except execucao.TurnoCancelado:
            evento = dict(acao="falhar", motivo="turno_cancelado")
        except execucao.TurnoInterrompido:
            evento = dict(acao="falhar", motivo="interrompida")
        except (execucao.RespostaOmitida, _Omissao):
            evento = dict(acao="falhar", motivo="omitida")
        except (OSError, ValueError, RuntimeError):
            # Uma resposta inválida não autoriza outro despacho.
            evento = dict(acao="falhar", motivo="rejeitada")
        else:
            entrega = self.consultas.recibo(nome, resultado) if self.consultas else dict(achados=resultado)
            if "triagem" in perfil:
                entrega["triagem"] = prioridades.executar(perfil["triagem"], nome, self.linhas[nome],
                                                          consulta, entrega,
                                                          inicio + perfil["timeout"] * 1_000_000_000,
                                                          treino=treino)
            evento = dict(acao="confirmar", **entrega)
        evento["duracao_ms"] = (monotonic_ns() - inicio) // 1_000_000
        return evento

    def operar(self, agora, acao, pedido, perfis, rodada, corte, item=None, *, equipe=None, versao=None,
               base=None, itens=None):
        if base is not None and (equipe is None or acao not in ("criar", "reiniciar")):
            raise ValueError("Escolha a base na criação de uma rodada com equipe publicada.")
        if equipe is not None or versao is not None:
            if (acao not in ("criar", "reiniciar") or perfis is not None
                    or type(equipe) is not str or type(versao) is not int or versao < 1):
                raise ValueError("Use uma equipe e versão na criação de uma rodada.")
        if acao == "redirecionar":
            if rodada is None or type(item) is not str or item not in MODELOS or itens is not None:
                raise ValueError("Selecione a rodada e um especialista.")
        elif acao == "incluir-lote":
            if item is not None or type(itens) is not list or not 1 <= len(itens) <= 100:
                raise ValueError("Selecione de uma a cem mudanças distintas para incluir.")
        elif acao not in conferencia.ACOES and (itens is not None or
                                               (acao in ("incluir", "retirar")) != (item is not None)):
            raise ValueError("Confira os itens permitidos para a ação.")
        if rodada is not None and (acao not in (None, "redirecionar")
                                   or type(rodada) is not int or not 1 <= rodada < 2**63):
            raise ValueError("Selecione uma rodada existente apenas para leitura.")
        if perfis is not None and acao not in ("criar", "reiniciar"):
            raise ValueError("Os perfis ficam fixos durante a rodada.")
        if acao in (None, "criar") and pedido is not None:
            raise ValueError("Pedido desnecessário.")
        if acao == "criar":
            self.db.execute("""CREATE TABLE IF NOT EXISTS analises (
                anterior TEXT NOT NULL REFERENCES fila(codigo), atual TEXT NOT NULL REFERENCES fila(codigo),
                rodada INTEGER NOT NULL, dados TEXT NOT NULL, resumo TEXT NOT NULL,
                PRIMARY KEY(anterior, atual, rodada))""")
        existe = self.db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='analises'").fetchone()
        ultima = selecionada = None
        if existe:
            for registro, s in self.sequencia(agora):
                ultima = s["rodada"]
                if rodada == ultima:
                    selecionada = s
        if rodada is not None and acao is None:
            _exigir(selecionada is not None)
            return selecionada
        if ultima is None and acao is None:
            return None
        if ultima is not None:
            if acao is None:
                return s
            if acao == "criar":
                if (equipe != s.get("equipe") or versao != s.get("versao") or base != s.get("base")
                        or (equipe is None and _perfis(perfis) != s["perfis"])):
                    raise PermissionError("A rodada já tem outros perfis.")
                return s
            if pedido != s["pedido"]:
                raise PermissionError("Atualize a revisão antes de agir.")
        elif acao != "criar":
            raise ValueError("Inicie a revisão antes de agir.")

        if acao in ("criar", "reiniciar"):
            if ultima and s["estado"] not in FIM:
                raise PermissionError("Encerre a rodada antes de iniciar outra.")
            registro = dict(contexto=self.contexto, rodada=(ultima or 0) + 1, eventos=[])
            ref = selecionar(self.db, equipe, versao)
            if ref is not None:
                registro["equipe"] = ref
                if usa_hermes(obter(self.db, equipe, versao)["perfis"]):
                    if not callable(self.hermes):
                        raise PermissionError("Ative o laboratório isolado para criar uma rodada Hermes.")
                    if base is None:
                        raise ValueError("O perfil Hermes exige uma base histórica aprovada.")
                if base is not None:
                    registro["base"] = self._base(base)[0]
            else:
                registro["perfis"] = _perfis(perfis)
            return self._salvar(registro, dict(acao="criar", etapa="supervisor", instante=agora), corte)
        if s["estado"] in FIM:
            raise PermissionError("Rodada encerrada.")
        if acao == "redirecionar":
            opcao = s.get("alternativa_disponivel")
            if not opcao or rodada != ultima or item != opcao["etapa"]:
                raise PermissionError("A etapa não admite troca antes da reserva.")
            if opcao["para"] == "hermes" and not callable(self.hermes):
                raise PermissionError("A alternativa exige o canal Hermes.")
            if self.revalidar:
                agora = self.revalidar()
            evento = dict(acao=acao, etapa=item, instante=agora, de=opcao["de"], para=opcao["para"])
            return self._salvar(registro, evento, corte)
        if acao in conferencia.ACOES:
            if s["estado"] != "revisao" or s["expirou"]:
                raise PermissionError("Confira a etapa e a validade antes de marcar prioridades.")
            refs = conferencia.referencias(item, itens, self.itens)
            evento = dict(acao=acao, etapa="supervisor", instante=agora, refs=refs)
            return self._salvar(registro, evento, corte)
        if acao == "resolver":
            if s["estado"] != "incerta":
                raise PermissionError("Não há reserva pendente nesta rodada.")
            return self._salvar(registro, dict(acao="resolver", etapa=s["tentativas"][-1]["etapa"],
                                               instante=agora), corte)
        if acao == "incluir-lote":
            refs = conferencia.referencias(None, itens, self.itens)
            livres = {r["item"] for r in s["outras_mudancas"]}
            if s["estado"] != "revisao" or not all(self.itens[k]["item"] in livres for k in refs):
                raise PermissionError("A seleção precisa conter apenas mudanças disponíveis para inclusão.")
            if self.revalidar:
                agora = self.revalidar()
            if agora >= s["validade"]:
                raise PermissionError("Renove a revisão antes de incluir a seleção.")
            eventos = [dict(acao="incluir", etapa="supervisor", instante=agora, ref=k) for k in refs]
            return self._salvar(registro, eventos[0], corte, inclusoes=eventos[1:])
        if acao in ("incluir", "retirar"):
            if s["estado"] != "revisao" or s["expirou"]:
                raise PermissionError("Confira a etapa e a validade antes de alterar a seleção.")
            ref = next((k for k, valor in self.itens.items() if valor["item"] == item), None)
            if ref is None:
                raise ValueError("Item ausente da comparação.")
            evento = dict(acao=acao, etapa="supervisor", instante=agora, ref=ref)
            return self._salvar(registro, evento, corte)
        if acao == "cancelar" or (acao in ("aprovar", "renovar") and s["estado"] == "revisao"):
            if acao == "aprovar" and s["expirou"]:
                raise PermissionError("Renove a revisão e confira novamente os achados.")
            return self._salvar(registro, dict(acao=acao, etapa="supervisor", instante=agora), corte)
        if acao not in ("processar", "passo") or s["estado"] != "pronta":
            raise PermissionError("Etapa indisponível.")
        if acao == "processar" and not callable(self.hermes):
            # Não efetuar meia operação por falta conhecida do canal em etapa subsequente.
            restantes = [s["perfis"][etapa] for etapa in ORDEM[:-1] if s["etapas"][etapa] == "pronta"]
            if (s.get("proximo_provedor") == "hermes" or
                    any(p.get("provedor") == "hermes" for p in restantes[1:])):
                raise PermissionError("O processamento exige o canal Hermes. Confira a equipe antes de prosseguir.")
        while s["estado"] == "pronta":
            nome = next(k for k in ORDEM if s["etapas"][k] == "pronta")
            if self.revalidar:
                agora = self.revalidar()
            if nome != "consolidacao" and "equipe" in s:
                s = self._executar_agente(registro, s, nome, agora, corte)
            else:
                evento = dict(acao="confirmar", etapa=nome, instante=agora)
                if nome != "consolidacao":
                    perfil = s["perfis"][nome]
                    lote = [r.copy() for r in self.linhas[nome]]
                    evento["achados"] = despachar(perfil["provedor"], nome, perfil["modelo"], lote)
                    _conferir_remoto(nome, perfil["modelo"], self.linhas[nome], evento["achados"])
                s = self._salvar(registro, evento, corte)
            if acao == "passo":
                break
        return s
