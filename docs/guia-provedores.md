# WOLF · Piloto 03 de provedores e custos

## Abrir e conferir os limites

Use Windows com Python 3.12 e Tkinter. Na pasta do piloto, execute **Abrir provedores.cmd**. Se recebeu o ZIP, extraia tudo antes em uma pasta local privada, fora de pastas sincronizadas. Não misture os dados com os da central 0.22.0.

Na primeira abertura de uma cópia limpa, o WOLF cria o projeto de demonstração e a equipe piloto. Integridade começa com o perfil simulado de Claude Code e Variação com o de Antigravity. Cada especialista tem um turno simulado. A verba de APIs e os turnos reais começam em zero. O ZIP de distribuição não leva histórico, contas nem clientes instalados.

**Atualização.** Antes de gravar qualquer operação, feche o aplicativo e guarde uma cópia completa de dados. A leitura aceita os formatos 1 e 2. Uma escrita no formato 1 atualiza o livro para o formato 2. A primeira reserva de cooperação atualiza o livro para o formato 3. As versões antigas não abrem os formatos mais recentes. Os débitos e reservas são preservados. Não volte a operar em cópia antiga.

## Experimentar a cooperação

1. Antes de gastar os turnos em simulações avulsas, abra **Cooperação** em **Provedores e custos**.
2. Clique em **Executar Integridade**. O WOLF roda o executor mínimo em três cenários sintéticos, com a mesma lista de dez itens. O primeiro especialista recebe somente referências e informações de qualidade. Ele encaminha a referência r00005, que voltou a ter valor depois de uma falha.
3. Pode fechar e reabrir o programa. Volte a **Cooperação** e escolha **Executar Variação**. A última base conhecida e o resultado recuperado contêm o mesmo valor para r00005. A referência r00006 segue ausente.
4. Confira os dois pareceres em **Cooperação** e os dois débitos simulados em **Histórico de custos**. Reabrir uma etapa confirmada não gasta outro turno. Não há acesso a contas ou envio de dados.

Cada revisão da configuração comporta uma rodada por equipe. Os dois perfis devem ser de assinatura e ter saldo simulado. Salvar nova configuração arquiva uma rodada incompleta. Para outra rodada, ajuste os limites simulados acumulados e salve. A nova revisão não aproveita a resposta da anterior. Se houver reserva incerta, confira o histórico e faça a conciliação antes de editar.

Os perfis exercitam formatos de resposta simulados. Os pareceres vêm de regras locais. As três condições de falha são artificiais e não representam datas de venda ou alterações comerciais.

1. Em **Provedores e custos**, escolha a equipe. Confira o provedor e o limite de cada agente. A escolha de assinatura usa o modelo padrão do cliente. Não digite chaves, senhas de provedores nem códigos.
2. Escolha **Salvar configuração**. Ao trocar entre assinatura e API, confira a nova unidade e informe o limite desejado. Uma equipe republicada precisa de nova configuração. O consumo anterior continua contado.
3. Use **Simular Integridade** ou **Simular Variação**. Apenas o limite de simulação é consumido. Abrir o painel, salvar e simular não chamam provedores. Esses perfis ainda não executam revisões de missões.
4. Abra **Histórico de custos**. Confira a origem, o agente, a revisão, o estado e o consumo ou reserva. A consulta mostra até 100 pedidos da equipe, com as reservas incertas primeiro. Selecione uma linha para ver o identificador e a medição de tokens, quando disponível.
5. Em **Turnos reais**, confira o consolidado de todas as equipes e versões. A coluna de tokens soma apenas medições conhecidas. Uma tentativa sem medição continua contando no teto.

## Controlar os turnos reais

A simulação tem saldo próprio. Para permitir uma prova individual, o gestor define em **Turnos reais** o teto comum do projeto e os tetos dos agentes da equipe selecionada. Use **Aplicar limites reais** e confira os três valores. Somente Codex admite um teto positivo. O terminal ainda exige confirmação para cada novo pedido.

Os valores são acumulados de 0 a 1.000. Em um projeto com três débitos, um teto de três deixa o saldo em zero. Para haver disponibilidade, o projeto e o agente precisam ter saldo. Aumentar o teto comum pode liberar pedidos de outras equipes já autorizadas. Uma nova configuração da equipe invalida os limites reais dela. Os débitos anteriores continuam contados. Não há renovação automática. A franquia contratada pode acabar antes do limite local.

As três APIs funcionam só em simulação. O limite do projeto abrange todas as equipes. Os dois limites em USD, do projeto e do agente, precisam cobrir a reserva. Cada campo aceita de 0 a 100 USD com até seis casas decimais. No terminal, valores monetários inteiros estão em milionésimos de dólar. Um custo ausente aparece como null. Uma assinatura não tem preço calculado por token neste piloto.

## Consultar pelo terminal

Abra o PowerShell na pasta extraída. Para usar os fontes, substitua WOLF-Provedores.pyz por homologar.py. Use uma pasta exclusiva. O comando preparar só é necessário se ainda não criou a equipe pela primeira abertura.

```powershell
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados painel
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados historico
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados consumo
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados dialogo
```

Para operar a dupla pelo terminal, substitua os números do exemplo pelos valores de versao e revisao retornados por painel. O comando dialogo aceita também --revisao para consultar uma rodada anterior.

```powershell
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados cooperar integridade --versao 1 --revisao 1
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados cooperar variacao --versao 1 --revisao 1
```

Somente o titular, em uma estação autorizada, deve consultar os clientes oficiais já instalados. Os comandos abaixo podem consultar os serviços de conta sem iniciar um turno de IA. Não há login pelo WOLF.

```powershell
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados clientes
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados franquia
```

**Prova externa individual.** Somente Codex com ChatGPT tem uma prova de execução. O diagnóstico de Claude Code e Antigravity não habilita chamadas. Use a prova apenas em ambiente individual com uso autorizado, plano compatível, cobranças adicionais desativadas e franquia conferida. Não disponibilize como serviço para uma equipe. O cliente oficial precisa estar em uma pasta confiável no PATH. A consulta de disponibilidade é pontual e não garante ausência de cobrança. O piloto não compra créditos e não muda para uma chave de API.

O comando abaixo exige perfil Codex e consome franquia se autorizado e disponível. Substitua os números do exemplo por versao, revisao e externo.politica exibidos em painel. Gere um identificador uma única vez e preserve-o para consulta. A pergunta é fixa e usa apenas números fictícios.

```powershell
$pedido = [guid]::NewGuid().ToString("N")
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados provar-codex integridade $pedido --versao 1 --revisao 1 --politica 1 --confirmar-turno
```

## Interrupção e conciliação

Confira o histórico antes de agir. Uma prova **confirmada** teve a resposta esperada. **Inválida** indica que houve consumo medido e a resposta divergiu. Uma reserva **incerta** impede outro pedido do agente. Se for externa, também bloqueia as novas provas reais de todo o projeto. Repetir o mesmo identificador na mesma revisão e agente retorna o recibo já existente. Não gere outro identificador para contornar uma falha.

Se o cliente já encerrou e a conferência não permitir recuperar a medição, o comando `conciliar` encerra a incerteza debitando toda a reserva local. Não reenvia nem declara sucesso. Informe o identificador do histórico no lugar de PEDIDO.

```powershell
python -I -B -S .\WOLF-Provedores.pyz --pasta .\dados conciliar PEDIDO
```

A demonstração começa sem proteção de usuários. Em projeto protegido, inclua `--usuario NOME` antes da ação de terminal e use sua conta local do WOLF. O gestor configura, o operador executa, o supervisor concilia e o auditor pode consultar.

**Preservação do histórico.** Feche todos os processos antes de copiar ou restaurar integralmente a pasta dados. O banco de homologação e sua marca de controle ficam ao lado da pasta interna do projeto. A cópia normal de missão não os inclui. Não use pastas diferentes nem restaure cópias antigas para operar sobre a mesma franquia. O piloto não coordena estações, cópias ou serviços externos.
