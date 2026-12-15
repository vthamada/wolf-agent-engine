# Executor local e formato da resposta

**14/12/2026** · Base WOLF `94a411d` e alterações do Estúdio 15 · [Roadmap 18.4](../roadmap.md#versão-18) · [Ensaio](../../ensaios/prova_executor15.py) · [Primeira prova, origem do modelo e licenças](contas15.md#modelo-local)

## Hermes Agent

O único lançador `hermes.exe` encontrado aponta para uma instalação Python editável. Os metadados `hermes_agent-0.7.0.dist-info` indicam versão 0.7.0 e licença MIT. O arquivo de mapeamento `__editable___hermes_agent_0_7_0_finder.py` teve SHA-256 `39e955c05bf00cffffa2ba6dfba57f27a4bb1b141cc3671cfb817009fcc3d07d`. A inspeção da árvore sintática sem importação confirmou que a pasta-fonte mapeada e `run_agent.py` estão ausentes. Não havia cópia alternativa de `run_agent.py` ou `hermes_cli` diretamente em site-packages. O daemon Docker estava indisponível.

O [trabalhador do estudo 001](../../ensaios/hermes_001/worker.py) depende de `run_agent.AIAgent`, do registro de ferramentas e de um provedor substituído. A [prova isolada anterior](hermes-001.md) usou outra revisão, v1.0.2. Não se executou o Hermes nesta rodada. Nenhum perfil pessoal foi aberto. Para retomar, disponibilizar em ambiente descartável a revisão verificada e suas dependências fixadas, repetir a conferência de origem e licenças e habilitar somente uma ferramenta de soma com provedor simulado. Conferir uma chamada à ferramenta por caso e medir separadamente custo de execução e desempenho do modelo.

## Comparação pareada

Cada caso usa a mesma solicitação de soma em português com a mesma sequência de inteiros, limite de 20 tokens gerados, temperatura zero e semente 42. Primeiro é feita a chamada livre. Em seguida aplica-se o [formato estruturado do Ollama](https://docs.ollama.com/capabilities/structured-outputs) com o esquema `{"type":"integer"}`, sem informar o gabarito. A resposta precisa coincidir com a representação decimal do inteiro esperado após remover espaços das bordas. Não se guardam as respostas. O servidor usa o mesmo perfil descartável isolado da [prova anterior](contas15.md), sem baixar modelos ou enviar dados à nuvem. As duas chamadas compartilham o carregamento do modelo. A ordem fixa favorece a segunda medição de tempo.

Windows, Python 3.12.10, Ollama 0.40.22, `qwen3:4b-instruct`, manifesto `0edcdef34593` verificado.

| Entradas e referência | Soma direta | Livre | Inteiro estruturado | Tokens por chamada, entrada e saída |
| --- | ---: | ---: | ---: | --- |
| 12 + 7 − 3 − 2 = 14 | 7.000 ns | 18.313,0 ms | 1.021,0 ms | 36 e 3 |
| 9 − 4 − 5 = 0 | 3.300 ns | 2.119,9 ms | 1.239,8 ms | 33 e 3 |
| 5 − 8 = −3 | 2.700 ns | 1.628,1 ms | 818,6 ms | 31 e 3 |

O cálculo direto acertou os três casos. Em todas as seis chamadas, o texto retornado pelo modelo já era um inteiro sintaticamente válido cujo valor divergia do gabarito. A estruturação não corrigiu o resultado. Esse diagnóstico vale para a repetição pareada. Não permite recuperar as respostas da primeira prova nem generalizar para outras tarefas. Os tempos medianos foram 3.300 ns para a soma, 2.119,9 ms para o formato livre e 1.021,0 ms para o estruturado. A primeira chamada inclui o carregamento do modelo. Somaram-se 200 tokens de entrada e 18 de saída, sem consumo de APIs externas. Infraestrutura e energia ficaram sem medição. Manter a soma determinística para este cálculo.

## Reprodução

Na raiz dos fontes, a primeira linha verifica o mapeamento da versão instalada. A segunda prova é opcional, exige aproximadamente 2,5 GB de espaço temporário, os arquivos locais já verificados e dois caminhos absolutos. O servidor de loopback é encerrado ao sair.

```powershell
python -I -B -S ensaios/prova_executor15.py
python -I -B -S ensaios/prova_executor15.py --modelos $diretorioDeModelos --executavel $executavel --sha256 617acbf666264a4cce56b068280261f3e21eda9cc8983dee124c3a2791c6d00f
```
