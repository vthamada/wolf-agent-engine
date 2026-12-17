# Decisão 041 · WOLF Estúdio 16

**Candidata à homologação** · 14/12/2026 · base local `4e09d36` · [Roadmap](../roadmap.md) · [Guia](../guia-estudio.md#novidades-da-versão-16) · [Edição anterior](040-estudio-15.md)

## Decisão

Manter o [executor mínimo](001-executor.md) para leituras retomáveis e operações determinísticas. O Hermes voltou a funcionar como alternativa de pesquisa. Usar a interface individual para treinamento e os comandos do projeto protegido para avaliar a operação empresarial. A instalação, os exercícios e a aprovação registrada não ativam serviços permanentes, alteram canais ou concedem licença para compartilhar assinaturas.

## Evidências e condições de conclusão

| Item | Disponível na candidata | Evidência ainda necessária |
| --- | --- | --- |
| 17.3 | [Recuperação](../pesquisa/recuperacao16.md) com corte de processo após resposta na fonte e antes da confirmação na fila. O comando rejeita retomada sem mudança de boot. | Reinício autorizado e observado do Windows com os recibos da mesma estação. |
| 18.1 | [Despacho](../pesquisa/despacho16.md) de turnos públicos via Codex e Claude Code. Ativação revisada por agente e validação final do titular no cliente. | Prova da rota empresarial real. Antigravity permanece fora da rota protegida por ausência de prova suficiente de titular e plano. |
| 18.2 | Reserva antes do envio. Disputa pelo último turno, consulta offline e conciliação por auditor. | Livro único entre estações autorizadas e confronto com franquias e extratos reais. Respostas de custo desconhecido continuam sem valor. |
| 18.4 | [Hermes e Docker](../pesquisa/hermes16.md) com seis cenários, cortes no 429 e soma, além do [Ollama local](../pesquisa/executor15.md). | Homologação separada de API comercial se autorizada, com orçamento e condições próprios. O provedor simulado não avalia raciocínio nem faturamento real. |
| 19.3 | [Diário](../pesquisa/homologacao16.md) de percurso com duração, erros e dificuldades. | Acompanhar operadores, incluindo a decisão do responsável do piloto. |
| 20.3 | Papéis distintos nos [controles do piloto](../../packages/security/governanca.py), no despacho e na conciliação. Bloqueio de intervenções diretas sobre recibos de contas vinculadas. | Ampliar a validação a todos os pontos de entrada. A interface individual e os clientes independentes não são uma fronteira de segurança empresarial. |
| 20.4 | [Transferência protegida de exercício](../pesquisa/recuperacao16.md) exige outra instalação e outro contexto de proteção. | Executar a restauração em segunda estação, conferir acesso, perdas e tempos. O diário de homologação permanece separado da cópia do projeto. |
| 21.4 | Importação da avaliação vinculada ao relatório. O saldo digital disponível da Olist continua como referência. | Validação manual, tempo, custo e decisão do responsável. A amostra anterior não tem cem pares conclusivos. |
| 22.3 | Metas explícitas de disponibilidade, prazo de recuperação e perda. Registro de evidências, incidente e resolução. | Medir operação, disponibilidade e recuperação com plantão e responsáveis reais. |
| 22.4 | Etapas percentuais com controle de versão, suspensão e nova avaliação por ampliação. | Treinamento, suporte, aceite do responsável e implantação gradual autorizada. O diário não altera o tráfego. |
| E21 | [Ensaio de triagem](../../integrations/olist/triagem_olist.py) opcional após conferência. Só recebe pares de classes. | Amostra humana autorizada com classes suficientes e ganho sem novas omissões. Nenhuma promoção. |

O fluxo de homologação usa os formatos privados de relatório e avaliação da primeira aplicação. A fila, o livro e o executor não dependem da Olist ou do Mercado Livre. Os roteiros em [recuperação](../pesquisa/recuperacao16.md), [despacho](../pesquisa/despacho16.md) e [homologação](../pesquisa/homologacao16.md) explicam como coletar as evidências que faltam. Nenhum arquivo privado entra no kit.

## Validação e entrega

O [empacotador](../../scripts/empacotar_estudio.py) inclui os três comandos novos e seus módulos. Use uma pasta nova. Para voltar à edição anterior use a cópia íntegra da origem. O teste de migração cria uma conversa, uma nota, uma tentativa e uma fila sintéticas e verifica a restauração de cada origem. Projetos empresariais ficam em raiz separada.

```powershell
python -E -s -B -S -m unittest tests.test_despacho tests.test_homologacao16 tests.test_recuperacao16 tests.test_atualizacao
python -I -B -S ensaios/validar_candidato.py $zipOriginal
python -I -B -S ensaios/validar_estudio.py
./ensaios/distribuir_homologacao.ps1 -Destino $pastaNova
./ensaios/validar_assinatura.ps1 -Pasta $pastaNova
```

Para a migração repita com os ZIPs originais 13, 14 e 15. Para o Edge repita com `--conversas`, `--livre`, `--misto` e `--evolution` separadamente. A distribuição exige Git limpo, executa os módulos listados no [liberador](../../ensaios/liberar_estudio.py) em cópia do commit e compara os bytes da candidata. O inventário associa a revisão aos arquivos e à assinatura temporária de homologação. A chave incluída precisa de conferência externa e não comprova a identidade institucional. O comprovante da compilação acompanha a candidata fora dos fontes.
