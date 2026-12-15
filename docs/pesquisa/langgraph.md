# LangGraph · Onde colocar a fronteira de retomada?

**P1 · 003 e 007 · Adiar a dependência, adaptar a separação por etapas.** Uma pausa para revisão pode repetir uma leitura já feita? Revisão [`2014475dc14a857e4bad5128cd64fd79ced7a427`](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/libs/langgraph/langgraph/types.py), Python. Inspeção estática e [documentação de persistência](https://docs.langchain.com/oss/python/langgraph/persistence) consultada em 11/12/2026. Sem execução.

## O que o mecanismo conserva

O grafo avança em etapas. O checkpointer associa estado a uma thread. O [laço](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/libs/langgraph/langgraph/pregel/_loop.py#L492-L548) registra escritas das tarefas, e a [retomada](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/libs/langgraph/langgraph/pregel/_loop.py#L985-L1058) considera estado e escritas pendentes. Isso permite aproveitar resultados de tarefas irmãs já concluídas ao repetir uma etapa interrompida. Não permite inferir que uma operação remota com resposta perdida foi concluída.

A [política de durabilidade](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/libs/langgraph/langgraph/types.py#L100-L106) admite espera pela persistência antes de avançar, sobreposição com o próximo passo ou salvamento ao sair. A primeira modalidade acrescenta espera. As outras mudam o que pode ter sobrevivido à queda. [Pausar um nó](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/libs/langgraph/langgraph/types.py#L975-L1000) e devolver a decisão com `Command` reinicia a lógica desse nó. Várias interrupções dependem da ordem em que aparecem. Inserir uma pergunta durante uma atualização pode mudar o significado da resposta pendente.

## Aplicação ao WOLF

- Colocar a coleta confirmada em uma etapa e a revisão em outra. O nó de revisão carrega um identificador da evidência. Se a versão mudou, descartar a aprovação antiga. A thread deve ser derivada do escopo autorizado e a tarefa deve sobreviver à troca de thread.
- A [política de repetição](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/libs/langgraph/langgraph/pregel/_retry.py#L648-L688) seleciona condições e espera entre tentativas. Com três tentativas no nó e três no conector, o pior caso ingênuo chegaria a nove leituras. Centralizar as três permissões de chamada na fronteira de saída.
- Uma extensão com aprovações e bifurcações poderia justificar o custo de serializar estado, operar o armazenamento e migrar grafos. Para dez leituras seriais, manter só o registro por item evita uma segunda representação do progresso.

**Teste para reconsiderar.** Gerar dois ramos e uma revisão humana simulada. Derrubar um ramo após a confirmação do outro, repetir a decisão, trocar a versão do grafo e comparar modos de persistência com os mesmos cortes da [Issue #1](../estudo-001.md). Exigir zero releituras confirmadas e decisões de versão incorreta, comparar duração, tamanho do estado e código de recuperação. Ganho e custo seguem em aberto.

[Licença MIT na raiz](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/LICENSE). Preservar avisos em cópias. Verificar o pacote do checkpointer e os termos de qualquer hospedagem ou telemetria separadamente. A prova local dispensa esses serviços.
