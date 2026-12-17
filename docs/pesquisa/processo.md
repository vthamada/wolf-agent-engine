# Analistas locais em processo separado

**WOLF 0.3 · 12/12/2026 · Ensaio sintético.** O [despachante](../../packages/providers/processo.py) executa uma etapa por vez com os [mesmos analistas](../../extensions/local/analistas.py). Os dois provedores usam regras locais e estatística descritiva. Nenhum acessa um serviço de IA.

| Provedor | Quando escolher | Comportamento na expiração |
| --- | --- | --- |
| `local` | Conferência direta com menor custo de inicialização | Verifica o tempo ao retornar. Não interrompe uma função ainda em execução. |
| `processo` | Separar memória e contexto da execução ou interromper um analista demorado | Inicia um interpretador por chamada. Ao esgotar o prazo, encerra o filho, descarta a resposta e informa o erro. |

## Fronteira e limites

A validação ocorre antes do despacho. O lote aceita até 10.000 referências sem repetição. A etapa de integridade recebe qualidades e valores ocultos. A de variação recebe somente pares conhecidos. A resposta contém no máximo um motivo por referência, em ordem crescente. O despachante verifica formato, referências, motivos e ordenação. A correção matemática depende dos testes de cada analista.

O filho usa o interpretador da aplicação com `-I -B -S`, sem shell, caminhos escolhidos pelo operador ou argumentos da missão na linha de comando. Recebe um diretório de trabalho e um perfil temporários. No Windows, conserva apenas `SystemRoot` do ambiente anterior e usa o `python.exe` da mesma instalação quando o aplicativo parte de `pythonw.exe`. O caminho de importação aponta para a raiz do código ou o próprio arquivo `WOLF.pyzw`.

As mensagens passam por entrada e saída padrão, com limite de 2 MiB por direção. O protocolo v1 vincula a resposta ao SHA-256 do pedido e exige JSON na forma definida pelo programa. O prazo padrão é 15 segundos após validar a entrada. Saída excessiva, resposta incorreta, falha do processo ou tempo excedido não liberam achados parciais, não repetem o despacho e não expõem a mensagem original.

**Este mecanismo pressupõe código confiável.** O processo tem memória separada, mas mantém as permissões do usuário no sistema operacional. Não há sandbox para código de terceiros, bloqueio da rede pelo sistema ou isolamento de arquivos por esse mecanismo. Os analistas fornecidos não fazem conexões. O resumo do pedido associa mensagens e não autentica seu emissor.

## Reprodução e medições

Em uma cópia descartável da raiz, com perfil temporário sem credenciais, execute os [oito testes](../../tests/test_processo.py).

```powershell
python -E -s -S -B -m unittest -v tests.test_processo
```

Windows, Python 3.12.10. Os oito testes passaram em 6,953 s. Incluíram os quatro modelos nos dois provedores, execução em zipapp mínimo com `python.exe` e `pythonw.exe`, 10.000 achados, rejeição da linha adicional, encerramento de um filho real com prazo de 150 ms, ambiente reduzido e descarte de respostas anômalas.

Medições com `perf_counter` em torno de cada chamada de `despachar`, incluindo validação e criação do filho. A entrada foi uma lista em ordem de `r00001` a `r10000`, cada linha no formato `[ref, "known", None, "missing", None]`, etapa `integridade` e modelo `cobertura`. A segunda rodada inverteu a ordem dos provedores. Os seis lotes retornaram exatamente 10.000 ocorrências de `ausente`.

| Provedor | Rodada 1, ms | Rodada 2, ms | Rodada 3, ms | Mediana, ms |
| --- | ---: | ---: | ---: | ---: |
| Local | 55,20 | 212,36 | 140,08 | 140,08 |
| Processo | 331,55 | 577,43 | 630,10 | 577,43 |

No cenário medido a cobertura foi a mesma. O processo adicional se justifica quando importa poder encerrar a execução. A variação entre rodadas impede extrapolar esses tempos para outras máquinas, dados ou modelos.
