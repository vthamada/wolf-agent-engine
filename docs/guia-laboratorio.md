# Laboratório WOLF 0.22.0 com Hermes

Esta edição abre um projeto sintético temporário. O servidor ACP do Hermes v1.0.2 roda em um contêiner Linux por parecer. A resposta do modelo é simulada. O agente não tem ferramentas, credenciais, acesso à rede nem acesso ao banco do projeto. O kit local comum continua independente do Docker.

## Abrir no Windows

1. Use Python 3.12 com Tk e Docker Desktop com o mecanismo Linux em execução. Extraia o ZIP inteiro. Use uma pasta nova. Mantenha os arquivos juntos.
2. Abra **Abrir laboratorio.cmd**. Confirme com **S** para obter a distribuição pública, a imagem oficial Python por digest se ausente e os 77 pacotes Python da revisão estudada. **N** sai sem iniciar o ensaio. A preparação pode levar alguns minutos. Mantenha o terminal aberto.
3. Na janela, confira **Laboratório Hermes**, organização **sintetico** e projeto **alpha**. As três missões de exemplo já foram aprovadas pelo roteiro sintético. Em **Revisões**, selecione a comparação de **exemplo** com **revisao** e use **Abrir rodada**.
4. Avance uma etapa por vez ou use **Processar**. A equipe **dupla**, versão 1, começa com Integridade local e Variação no Hermes. Cada especialista dispõe de 60 segundos, incluindo a partida do contêiner. O orçamento é de três tentativas. Para os papéis configurados com Hermes, a equipe inicial oferece uma alternativa local. A escolha cabe à supervisão antes de reservar.
5. Confira **2/3 tentativas** no cabeçalho. Em **Tentativas**, selecione cada linha para ver o recibo de cada executor. A análise usa os relatórios já salvos e uma consulta à base histórica. Dos cinco achados, o SKU-006 reflete uma queda de 8 para 2 após um valor ausente. O modelo do Hermes aparece como `custom:synthetic`. A triagem de prioridade é calculada localmente, em separado.
6. Você tem cinco minutos após o processamento para conferir e aprovar. Se o prazo vencer, use **Atualizar → Renovar**. Para reproduzir a referência do exercício, abra **Conferência** e use Ctrl ou Shift para selecionar SKU-003, SKU-005 e SKU-009. Clique em **Alta**. Marque SKU-006 e SKU-007 como **Normal**. Confira os cinco e clique em **Aprovar revisão**. A sugestão do SKU-006 diverge da marca de referência. Aprovar sem marcar os achados impede a avaliação posterior.
7. Feche a mesa, volte a **Revisões**, selecione a rodada concluída e clique em **Avaliar métodos**. A janela começa com os dois primeiros achados. Para repetir o roteiro de terminal, ajuste **Tamanho do topo** para 3 e clique em **Recalcular**. A avaliação das 36 combinações usa somente os dados salvos.
8. Feche a janela e deixe o terminal concluir a limpeza. O projeto e o volume temporário são descartados. Cada abertura cria uma sessão nova. Uma cópia salva explicitamente fora da pasta temporária permanece sob seu controle. Restaurá-la não reativa o canal.

Use apenas os três catálogos sintéticos fornecidos. A ponte aceita somente as projeções desses catálogos. Uma publicação com Hermes exige o canal do laboratório e cada rodada requer a base histórica. A troca de projeto não concede acesso ao canal.

## Continuar uma rodada sem o canal do Hermes

Ao ver **Preparando**, aguarde a abertura da sessão. Outro operador pode consultar o progresso em **Atualizar**. Enquanto o servidor inicia, o WOLF não envia os itens da análise nem reserva a tentativa. O contêiner já consome recursos locais. **Em execução** indica que a tentativa foi reservada. Essa reserva pode sobreviver a uma interrupção antes mesmo de o pedido sair do aplicativo.

Se a sessão não abrir, confira o aviso e o saldo. Em uma rodada com Integridade já confirmada, permanece o primeiro parecer. Você pode tentar novamente após conferir o Docker ou escolher **Usar alternativa** e **Processar**. A alternativa usa o executor local e a regra da equipe. Confira em **Tentativas** quem emitiu cada parecer. Depois da reserva, não suponha que o provedor deixou de receber o pedido. Confira a tentativa antes de qualquer nova decisão.

Se precisar restaurar uma cópia local fora do laboratório, confira primeiro os recibos da rodada. Com a etapa ainda sem reserva, abra **Revisões → Abrir rodada** e procure **Usar alternativa**. Para continuar sem Hermes, a versão da equipe em uso precisa ter uma alternativa que funcione sem o canal. A troca depende de confirmação, é definitiva para a etapa e não gasta tentativa. Em projeto protegido, o supervisor escolhe o destino e o operador usa **Processar**. Uma reserva incerta exige a própria conferência.

Guarde a cópia original. Depois de confirmar a primeira troca, o projeto exige WOLF 0.18.0 ou posterior. Os formatos do índice são 29 e 30 sem treino e 31 e 32 com treino, na ordem aberto e protegido. Uma equipe que tem apenas Hermes naquela etapa continua exigindo o laboratório.

## Acompanhar um turno

**Em execução** indica que a equipe ainda ocupa o par de relatórios. Aguarde para avançar, cancelar ou resolver a reserva. O WOLF recusa a cópia do projeto enquanto houver um turno ativo. Abrir o laboratório de novo cria outro projeto temporário. Para experimentar duas janelas na mesma pasta local, use o kit comum com os executores internos e os exemplos sintéticos.

Se o turno for interrompido, use **Atualizar** e confira **Tentativas**. Uma reserva **Incerta** já consumiu uma tentativa. O supervisor pode usar **Resolver reserva** ou **Cancelar revisão**. Resolver mantém o gasto e permite conferir o saldo antes de processar novamente.

Se guardar uma cópia, anote a versão. Publicar uma equipe com Hermes exige ao menos o WOLF 0.10.0 (índice 15 em projeto aberto ou 16 em protegido). A primeira reserva de equipe na 0.13.0, inclusive a de Integridade local, eleva o índice para 25 ou 26 sem treino e 27 ou 28 com treino e exige essa versão ou posterior. Um treino local também exige a versão 0.12. A triagem com exemplos do projeto ocorre no WOLF. O canal Hermes recebe somente a consulta para o parecer.

Em **Revisões → Cobertura**, escolha uma rodada consolidada para conferir as mudanças sem achado e o histórico de cada item. A consulta reaproveita os relatórios e pareceres gravados, sem acionar o Hermes. Se o painel de revisão estiver aberto, feche-o antes de voltar à lista.

## Variar o ensaio

No diretório extraído, este comando troca a ordem dos executores e abre a janela.

```powershell
python -I -B -S ensaios/hermes_acp/central.py --obter --janela --integridade hermes --variacao local
```

Para verificar o cenário completo sem janela, retire `--janela`. O roteiro reabre o banco a cada etapa, aplica as marcas sintéticas, aprova e imprime só um resumo agregado. Aceita `local`, `processo`, `acp` e `hermes` por especialista. O laboratório prepara o Hermes mesmo se as duas escolhas forem internas, pois a janela permite editar equipes. Para trabalhar somente com executores internos, abra o kit comum.

## Preparação e falhas

A preparação usa o Docker Linux local e um perfil temporário. A imagem Python fixada é `python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. O arquivo de [Hermes v1.0.2](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.2) deve ter SHA-256 `59492b2b1db24563ed8597791d257ff09f4eb88da4789284d1061c919efed119`. Com a imagem já presente, use `--arquivo hermes-v1.0.2.tar.gz` em lugar de `--obter` para fornecer a cópia oficial. Essa opção ainda baixa as wheels de files.pythonhosted.org. A verificação e a instalação ocorrem sem rede. A instalação usa os hashes do arquivo de dependências da revisão.

Se a preparação falhar, confira o mecanismo Linux, a arquitetura da imagem, os downloads públicos e a integridade dos arquivos pelo SHA256SUMS.txt. Fechar o terminal à força ou desligar o Docker pode impedir a limpeza. Verifique no Docker Desktop os volumes do estudo com rótulo `wolf.study=001` e o horário de criação. Evite remover volumes compartilhados ou de outros ensaios. O ZIP não distribui o Hermes nem suas dependências. Este exercício mede integração e recuperação. A qualidade de um modelo generativo, a cobrança e o acesso a provedores comerciais continuam sem validação.
