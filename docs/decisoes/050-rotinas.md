# 050 · Rotinas com agentes, grupos e navegação assistida

16/12/2026 · Base `07f0d31` · Windows x64 · [Roadmap](../roadmap.md) · [Guia de uso](../instalacao-desktop.md) · [Decisão anterior](049-rotinas.md)

## Decisão e limites da autorização

Uma pessoa pode acompanhar uma inscrição, um prazo ou uma revisão do seu projeto sem cadastrar uma empresa. A [rotina](../../packages/orchestration/rotinas.py) conserva o próprio consentimento. Quem quer análise autoriza também o destino e o objetivo. A entrega usa uma referência ao recibo da ocorrência, gravada na mesma transação SQLite. Essa escolha evita criar um turno de chat que poderia chamar um provedor ou incluir o aviso em uma conversa futura. O painel exibe até 50 avisos e a conversa até 20. A operação é restrita à edição Desktop e ao perfil Windows atual.

- O [vínculo](../../packages/browser/vinculos050.py) identifica o agente ou o grupo, a ordem e os perfis. Alterações de identidade, instruções, modelo ou permissões invalidam a referência. O contador de uso do chat fica fora dela. A projeção para a conversa verifica a referência e a permissão de recebimento. Mudar o cadastro pode ocultar avisos anteriores. O painel continua sendo o registro para conferência.
- Só avisos aceita qualquer provedor. A análise automática exige todos os modelos locais, perfis com Receber e Enviar em quem repassa um parecer. O cadastro da conexão é revalidado. Cada participante usa as próprias instruções. Recebe o objetivo, o tipo e o resumo da ocorrência e os pareceres já confirmados. Não encaminhamos o texto da página, URL, termo de busca, referência Git, caminho ou histórico do chat. O objetivo e as instruções são informados pelo usuário e também precisam ser apropriados para o servidor escolhido.
- O último agente consolida. Não há ferramentas, assinaturas, APIs pagas ou delegação adicional neste fluxo. O limite é de 20 chamadas por rotina e até 384 tokens de saída por geração, respeitando o menor limite configurado. Uma falha de leitura pode emitir aviso, sem inferência. A medição é separada do chat. A confiança no operador do servidor local ainda é necessária.
- Um programa do mesmo usuário pode disparar uma rotina explicitamente configurada para **Evento local**. A CLI aceita apenas dois UUIDs v4, sem conteúdo ou comando arbitrário. Um único evento por rotina, com prazo de 24 horas da criação. A transação grava a impressão digital do evento sob a proteção local antes de despertar o executor. Repetir a mesma chave confirma o aceite anterior e outra chave é recusada. Um disparo novo é recusado em pausa, revogação ou expiração. Não existe porta de webhook, autenticação de emissor entre processos dessa mesma conta ou garantia de disponibilidade externa.
- Os campos protegidos continuam no banco de rotinas anterior. A marca de fila 2 separa os contratos novos dos trabalhos pendentes da 049, que seleciona apenas a marca 1. Antes de reverter, encerre os contratos novos para evitar sua retomada em futura atualização.

## Continuidade e interrupção

O [supervisor](../../packages/browser/supervisao050.py) usa trava própria e acompanha um único processo filho. O executor sinaliza progresso pelo canal privado do processo ao percorrer a fila e ao avançar entre participantes. O supervisor encerra o próprio filho se passar 240 s sem sinal. Se ainda houver trabalho elegível, tenta reiniciar com intervalos de 1, 2 e 4 segundos. O instalador verifica as travas da sessão, do supervisor e do executor. A configuração de início no login continua optativa.

| Momento da interrupção | Comportamento |
| --- | --- |
| Sinal persistido, sem início da leitura | O sinal repetido pode acordar o executor. A reserva segue serializada. |
| Leitura ou inferência reservada, sem confirmação | A ocorrência fica incerta. Conferir consome essa ocorrência sem reenviar. O custo de chamada interrompida pode ser desconhecido. |
| Leitura ou parecer confirmado, antes da próxima reserva do grupo | Revalida o cadastro e continua da etapa seguinte. Mudança de permissão bloqueia o avanço. |
| Recibo e destino confirmados | Reabrir consulta o mesmo recibo. Não há novo envio para o modelo. |

A [navegação](../../packages/browser/navegacao050.py) usa uma sessão em memória por janela, de dez minutos, com até 12 consultas e 32 links por documento. Cada aprovação de URL vale por 60 segundos e está ligada à versão da sessão. Só são elegíveis páginas públicas HTTPS e links da mesma origem. O [leitor](../../packages/browser/navegador049.py) filtra o documento e renderiza uma cópia em perfil temporário. Buscar, voltar e revisitar usam a memória da sessão. Assumir controle bloqueia novas consultas e invalida autorizações pendentes. O rascunho de rotina reaproveita endereço e termo, sem reutilizar a autorização. A primeira leitura da rotina é independente.

## Evidências e reprodução

- Python 3.12.10. A regressão inicial passou em 104 testes em 237,737 s, incluindo a Issue #1 e os cortes da 048. Depois acrescentamos o ensaio de omissões e a detecção de travamento. A nova execução de `test_supervisao050 test_vinculos050 test_rotinas049 test_navegacao050` passou em 41 testes em 25,324 s. Essas contagens têm testes em comum.
- [Supervisão](../../tests/test_supervisao050.py) com processos reais e perfil temporário. Uma queda após a reserva deixou a ocorrência incerta. Após o commit, o recibo original permaneceu intacto e outro lembrete foi atendido. O teste de travamento usa prazo reduzido de 350 ms após a reserva, sem esperar quatro minutos.
- [Vínculos](../../tests/test_vinculos050.py) com modelos simulados. Duas emissões simultâneas e uma repetição após reabrir o banco preservaram um único aviso e dois pareceres. Em dez leituras programadas com referência, mudança, falha e recuperação, o grupo recebeu exatamente os avisos 1, 3, 5, 7, 8 e 10. Zero omissões, duplicações ou entregas individuais nessa série. A retirada de permissão impediu o segundo parecer. Uma segunda chamada incerta não foi repetida.
- [Modelo real](../../ensaios/desktop/provar_rotina.py) em servidor temporário Ollama 0.40.22 restrito ao loopback, nuvem desativada e dois perfis distintos com o mesmo Qwen3 4B Instruct. Em três provas, o processo terminou com código 77 imediatamente após confirmar o primeiro parecer. A retomada completou o segundo e a reabertura preservou o recibo. Um aviso no grupo e zero nos canais individuais em cada prova. Na última, com monitor de progresso ativo na retomada, os pares de tokens de entrada e saída foram 163/81 e 240/70. Duração registrada de 59,546 s, excluindo o intervalo de retomada. A evidência mede o fluxo local, sem extrato independente do provedor.
- Edge em perfil descartável. 25 verificações das rotinas e cinco de limites. O [ensaio de navegação](../../ensaios/desktop/verificar_navegacao.py) com HTML controlado mostrou duas consultas, sem repetição na volta. Uma falha ao abrir uma sessão logo após fechar o rascunho foi corrigida e o fluxo passou. O [teste de interrupção](../../tests/test_navegacao050.py) mediu 62 ms e depois 16 ms até o retorno do leitor com Edge real e resposta HTTP simulada, duas observações sem garantia de latência. Em prova independente, abrimos [Sobre o Python](https://www.python.org/about/), seguimos o link de [documentação](https://www.python.org/doc/), voltamos e reabrimos a cópia. Restaram 10 de 12 consultas.
- Pacote local `WOLF-Desktop-050.1.zip`, SHA-256 `6c98e5922b08828a6933a4c96973b4fe62de1c16cd9cb55e189cc031daeff343`. A [verificação do pacote](../../ensaios/desktop/verificar.py) em perfil descartável passou por instalação, atualização da 049, exclusão mútua, ativação e desativação da entrada de login, evento repetido pela CLI, reversão e remoção. Sem assinatura de distribuição ou publicação.

Use um perfil de teste Windows com Edge e Node nos testes da interface. A prova real requer a [instalação verificada do modelo](../pesquisa/contas15.md#modelo-local). Monte o ZIP em um destino novo e use a versão 049 para a prova de atualização.

```powershell
python -B -S -m unittest tests.test_vinculos050 tests.test_supervisao050 tests.test_navegacao050 tests.test_rotinas049 tests.test_desktop tests.test_estudio tests.test_servico tests.test_continuidade048 tests.test_wolf_engine tests.test_navegador049 tests.test_revisao049
python -I -B -S ensaios/desktop/verificar_limites.py --rotinas
python -I -B -S ensaios/desktop/verificar_limites.py
python -I -B -S ensaios/desktop/verificar_navegacao.py
python -I -B -S ensaios/desktop/provar_rotina.py --grupo
python -I -B -S scripts/desktop/empacotar.py WOLF-Desktop-050.1.zip
python -I -B -S ensaios/desktop/verificar.py WOLF-Desktop-049.zip WOLF-Desktop-050.1.zip
```

## Próximos aceites

Faltam a prova contínua de 24 h, reinício real do Windows, recuperação após queda do supervisor e segunda estação autorizada. O navegador não executa formulários, autenticação, scripts, controle de uma aba viva ou comandos do sistema. Ainda precisamos validar duas identidades autenticadas, interrupção de comandos em aplicações, fontes recorrentes autenticadas, notificações fora da janela e utilidade dos avisos com operadores. Não houve mudança do aceite empresarial nem da decisão 001.
