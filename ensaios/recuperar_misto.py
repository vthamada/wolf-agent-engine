"""Conciliação explícita do único parecer local perdido na prova mista."""
import json
import os
from pathlib import Path
import sys
from hashlib import sha256

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ensaios.homologar_misto import ETAPAS, exigir, emitir
from estudio import preparar
from packages.orchestration import turno
from packages.agents import coordenacao, livre


def verificar(mesa):
    with mesa.livre.catalogo._abrir(False) as db:
        exigir(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
        exigir(not db.execute("PRAGMA foreign_key_check").fetchall())
        linhas = db.execute("""SELECT t.seq,p.provedor,t.estado,m.resultado,t.entrada,t.saida
                FROM turnos_livres t JOIN provedores_livres p USING(seq)
                LEFT JOIN passos_memoria m USING(seq) ORDER BY t.seq""").fetchall()
    registros = [[n,p,sha256(b).hexdigest(),i,o] for n,p,e,b,i,o in linhas if e=="confirmada" and b]
    exigir(linhas[1][1]=="ollama" and linhas[1][2] in ("pendente","conciliada") and not linhas[1][3])
    reserva = len(linhas) == 6 and linhas[5][:4] == (6, "ollama", "pendente", None)
    exigir(len(registros) == len(linhas)-1-int(reserva))
    return registros


def executar(pasta, fase):
    os.chdir(pasta)
    mesa = preparar("dados", desktop=True)
    c = mesa.executar(dict(acao="catalogo"))
    g, = c["grupos"]
    canal = dict(canal="grupo",id=g["id"])
    antes = verificar(mesa)
    if fase == "repor":
        exigir(not Path("originais").exists() and not Path("parecer-ollama.falhou").exists())
        exigir(c["uso"]["pendente"] == 2 and [r[0] for r in antes] == [1,3,4,5])
        Path("originais").write_text(json.dumps(antes),encoding="ascii")
        Path("parecer-ollama.tempo").rename("parecer-ollama.falhou")
        resultado = mesa.livre.executar(dict(acao="repor_local",pendente=2,versao=c["versao"],
                                             sem_resposta=True,autorizo=True))
        exigir(resultado["reserva"] == 6)
        emitir(**resultado)
        return
    originais = json.loads(Path("originais").read_text("ascii"))
    if fase == "conferir":
        def proibido(*a,**kw):
            raise ValueError
        livre._modelos = turno._enviar = proibido
    else:
        turno._INICIO = turno._INICIO.removesuffix("principal()") + (
            f"from ensaios.homologar_misto import observar; observar({('cortar' if fase=='local' else 'retomar')!r}); principal()")
    if fase == "local":
        original = coordenacao._Rodada._etapa

        def interromper(self, etapa, *args):
            if etapa == "revisao":
                registros = verificar(mesa)
                exigir(len(registros)==5 and registros[:4]==originais)
                Path("corte").write_text(json.dumps(registros),encoding="ascii")
                emitir(corte=True,confirmadas=5)
                os._exit(77)
            return original(self,etapa,*args)

        coordenacao._Rodada._etapa = interromper
    h = mesa.livre.executar(dict(acao="historico_livre",**canal))
    item, = h["trocas"]
    exigir(item["estado"] == ("concluida" if fase=="conferir" else "pausada"))
    r=mesa.livre.executar(dict(acao="retomar_livre",**canal,rodada=item["rodada"],versao=h["versao"],autorizo=True))
    emitir(aviso=r["aviso"])
    registros = verificar(mesa)
    exigir(registros[:5] == json.loads(Path("corte").read_text("ascii")) and registros[:4]==originais)
    fim, = mesa.livre.executar(dict(acao="historico_livre",**canal))["trocas"]
    exigir(fim["estado"]=="concluida" and fim["respostas"][:len(item["respostas"])]==item["respostas"])
    exigir(sorted((r["etapa"],r["provedor"]) for r in fim["respostas"]) == sorted(ETAPAS))
    texto = fim["respostas"][-1]["texto"].casefold()
    uso=mesa.executar(dict(acao="catalogo"))["uso"]
    exigir(len(registros)==8 and len(list(Path.cwd().glob("*.tempo")))==8 and uso["tentativas"]==9
           and not uso["pendente"])
    emitir(fase=fase,confirmadas=len(registros),novas=len(registros)-len(antes),uso=uso["provedores"],
           originais_preservados=True,termos_presentes=all(t in texto for t in ("ollama","api","histórico")))


if __name__=="__main__":
    from argparse import ArgumentParser
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("pasta",type=Path)
    cli.add_argument("fase",choices=("repor","local","retomar","conferir"))
    cli.add_argument("--confirmo-falha-local-e-assinaturas",action="store_true",required=True)
    args=cli.parse_args()
    executar(args.pasta,args.fase)
