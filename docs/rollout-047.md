# Etapas de liberação empresarial · entrega 22.4

Revisão de partida `0f8ee6a`, em 16/12/2026. A lacuna foi identificada na [avaliação crítica do Estúdio 18](avaliacao-critica-estudio-18.md). A regra se aplica à implantação empresarial protegida de um projeto. O modo de treinamento e as conversas individuais do Desktop não fornecem evidência para esse aceite.

## Antes de ampliar o público

1. O gestor registra a revisão e as metas. O controlador registra separadamente a impressão SHA-256 do PYZ. Em desenvolvimento calcula uma impressão das fontes Python do controlador. O número de revisão informado pelo gestor não substitui essa verificação.
2. Após o percurso, a conferência, a auditoria e o aceite, o supervisor seleciona operadores ativos do projeto. O limite continua arredondado para baixo. O diário guarda a seleção e o índice de auditoria guarda um resumo verificável da etapa, dos titulares e do instante.
3. Cada selecionado precisa concluir um despacho autorizado por assinatura no projeto, com titular verificado, confirmação e medição positiva de tokens. A validação final do cliente registra um vínculo entre a versão da etapa, a identidade do operador e o recibo. Reabrir uma resposta antiga, consultar o catálogo, apresentar uma reserva ou declarar que o teste foi feito não satisfaz a exigência. O controle não faz chamadas de teste por conta própria.
4. A janela mínima de observação usa os segundos de `medicao.janela_s` informados pelo auditor e aprovados pelo supervisor. O prazo começa na liberação efetiva. Consulte `observacao_ate` no estado da implantação. Antes de ampliar, confira se há recibos reservados, enviados ou incertos no projeto. A existência de qualquer um deles bloqueia a ampliação até a respectiva resolução. Um recibo apenas conciliado não prova que o cliente devolveu uma resposta válida. Não repita operações para fabricar evidência.
5. O gestor prepara a avaliação da etapa seguinte. O controle verifica a seleção, as identidades, a versão instalada, a janela e o livro de consumo sob a trava do projeto. O diário inclui em `observacao_anterior` as contagens, os horários e as impressões verificadas. O novo ciclo suspende os envios até concluir outra avaliação e selecionar o novo público.

## Incidente e reversão

Registre o incidente para interromper envios. O auditor documenta a recuperação e a perda medida. Após uma suspensão, correção ou interrupção, a nova avaliação recomeça no máximo no percentual anterior e abaixo de 100%. Uma troca de instalador, uma etapa legada sem identificação do aplicativo ou uma mudança no cadastro exige suspensão e novo ciclo de avaliação. Se a instalação for revertida, mantenha o projeto suspenso até a reavaliação.

Um projeto com apenas um operador continua com limite zero no piloto. Não crie contas fictícias para contornar o limite. Registre a suspensão e solicite uma política de implantação individual ao responsável. A liberação inicial direta de 100% permanece vedada.

## Verificação e limites

Execute `python -B -S -m unittest -v tests.test_implantacao tests.test_despacho tests.test_homologacao16 tests.test_diario_ui` na raiz do projeto. As regressões usam bancos temporários, assinaturas simuladas e relógio controlado. Incluem a tentativa de ir de 50% para 100% sem seleção, sem atividade, sem tempo suficiente, após incidente, com instalação alterada e com entrega incerta. O percurso positivo exige um recibo novo e nova liberação antes do segundo despacho.

O controle usa os registros locais do controlador e o relógio do projeto. Não atesta a identidade física de uma pessoa nem a autenticidade do distribuidor do programa. A janela auditada é uma declaração aprovada, sem medição contínua de disponibilidade. A validação operacional com pessoas, a assinatura de distribuição e o aceite de produção permanecem em aberto. Nenhum aceite empresarial foi gerado por essas regressões.
