# Proteção opcional da cópia local

**WOLF 0.4 · Formato v1 · 12/12/2026.** O [módulo de cifra](../../packages/security/cifra.py) recebe e devolve bytes. A proteção é aplicada à cópia escolhida. Ela não se estende ao projeto aberto, ao banco de trabalho, aos arquivos de origem, a exportações ou a outras cópias.

## Política e implementação

- A senha deve ter pelo menos 15 caracteres e caber em 256 bytes UTF-8. Espaços e a representação Unicode são preservados. A recuperação exige exatamente a mesma senha. Não há vínculo com a conta do Windows nem mecanismo de redefinição no arquivo.
- A implementação chama o Windows CNG em `bcrypt.dll` com a biblioteca padrão `ctypes`. Restringe a busca da DLL ao [diretório do sistema](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryexw). A função `disponivel()` verifica a abertura dos provedores, a fonte aleatória e uma operação curta de cifrar e decifrar. Em caso de falha, a operação protegida recusa a entrada ou informa indisponibilidade. Não troca automaticamente para uma cópia aberta.
- Cada cópia recebe dois sorteios independentes do [gerador do sistema operacional](https://docs.python.org/3.12/library/os.html#os.urandom). O sal tem 16 bytes e o nonce tem 12. A [derivação nativa](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptderivekeypbkdf2) usa PBKDF2-HMAC-SHA256 com 600.000 iterações e saída de 32 bytes. O número de iterações foi fixado no formato v1, considerando a [referência de custo da OWASP para PBKDF2](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#pbkdf2).
- A operação usa [AES em modo GCM](https://learn.microsoft.com/en-us/windows/win32/seccng/cng-property-identifiers) com chave de 256 bits. A [estrutura autenticada](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/ns-bcrypt-bcrypt_authenticated_cipher_mode_info) recebe o nonce, o cabeçalho completo como dados associados e uma etiqueta de 16 bytes. [BCryptEncrypt](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptencrypt) produz a etiqueta. [BCryptDecrypt](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptdecrypt) verifica a autenticidade antes da liberação do conteúdo.

## Estrutura do arquivo

Inteiros sem sinal em ordem de bytes de rede. O cabeçalho de 44 bytes fica visível e autenticado. O tamanho total revela o tamanho dos dados originais.

| Posição inicial | Bytes | Conteúdo |
| ---: | ---: | --- |
| 0 | 8 | ASCII `WOLFBKP` seguido do byte de versão 1 |
| 8 | 4 | Contagem fixa de iterações |
| 12 | 16 | Sal |
| 28 | 12 | Nonce |
| 40 | 4 | Tamanho N da entrada em claro |
| 44 | N | Conteúdo cifrado |
| 44 + N | 16 | Etiqueta de autenticação |

A entrada pode ter de zero a 64 MiB. O envelope acrescenta 60 bytes. Versão, custo de derivação, tamanho total e correspondência de N são verificados antes da derivação. A abertura recusa dados truncados ou adicionais. A mensagem de erro de autenticação não distingue senha incorreta de conteúdo alterado.

## Recuperação de projetos

O [cofre local](../../packages/security/cofre.py) reúne o manifesto e os bancos SQLite do projeto em um único arquivo `.wolf`. O limite de 64 MiB inclui o manifesto, os bancos, os nomes e os comprimentos de cada entrada. Após autenticar todo o conjunto, o leitor confere a estrutura interna. O [validador da cópia](../../packages/memory/copia.py) confere escopo, resumos e consistência dos bancos antes de publicar o projeto em uma raiz nova ou vazia.

Em um projeto protegido, somente um gestor com sessão ativa pode gerar essa cópia. A cópia comum fica bloqueada. A senha da cópia é escolhida em separado e deve ser diferente das senhas de acesso. A restauração recupera operadores e permissões da data da cópia, inclusive permissões que podem ter sido revogadas posteriormente. A aplicação reabre o projeto sem sessão. A posse do arquivo e da senha da cópia permite recuperar os bancos em claro, por isso ambos devem ser protegidos mesmo quando o projeto exige login.

**Arquivos temporários.** Durante a geração e a recuperação, o sistema usa pastas temporárias com dados em claro. A remoção dessas pastas no encerramento normal não garante apagamento seguro nem cobre uma interrupção abrupta. O destino da restauração também contém bancos em claro.

## Evidência

Em uma cópia descartável com ambiente reduzido, execute os [testes de cifra](../../tests/test_cifra.py) e os [testes de recuperação](../../tests/test_cofre.py) na raiz do projeto.

```powershell
python -E -s -S -B -m unittest -v tests.test_cifra tests.test_cofre
```

Em Windows x64 com Python 3.12.10, os nove testes de cifra e os seis de recuperação passaram em 27,962 s. Em outras plataformas, sete testes nativos de cifra e três de integração ficam explicitamente pendentes. Os cinco testes portáveis cobrem formato, indisponibilidade da plataforma, permissões e estrutura interna.

- Os [exemplos públicos GCM-AES256 do NIST](https://csrc.nist.gov/CSRC/media/Projects/Cryptographic-Standards-and-Guidelines/documents/examples/AES_GCM.pdf#page=21), números 1 e 5, reproduziram os criptogramas e as etiquetas esperadas. O primeiro tem conteúdo vazio. O quinto inclui dados associados e um último bloco parcial. Essas constantes públicas existem somente no teste da primitiva.
- Uma senha sintética aleatória com Unicode e caractere nulo produziu a mesma derivação que [hashlib.pbkdf2_hmac](https://docs.python.org/3.12/library/hashlib.html#hashlib.pbkdf2_hmac). Verificamos os extremos permitidos da senha, o retorno exato de uma cópia de 64 MiB e a rejeição de um byte excedente.
- A troca de senha, a alteração de cada campo do cabeçalho, do corpo, da etiqueta ou dos dados associados e as falhas simuladas de biblioteca e de sorteio não liberaram conteúdo. Nenhuma credencial pessoal foi usada.
- No teste de recuperação de um projeto protegido, a cópia preservou a espera por HTTP 429, a cota e quatro resultados após cinco leituras. O operador retomou a tarefa após três segundos no relógio simulado. A missão alcançou dez resultados após onze leituras e o supervisor aprovou a entrega. A origem permaneceu com cinco leituras.
- Os testes recusaram senha, organização e projeto incorretos, alterações do arquivo, sobrescrita, papéis sem permissão e sessão expirada. Um teste separado simulou a saída da cifra para verificar a rejeição de entradas internas inesperadas, duplicadas ou incompletas antes da publicação.

Três rodadas com novas entradas aleatórias de 1 MiB e senhas aleatórias por rodada usaram `perf_counter` em torno de cada operação. O tempo inclui derivação e conversões em memória. A conferência de igualdade ocorreu depois da medição. Cada envelope tinha 1.048.636 bytes.

| Medição em ms | Rodada 1 | Rodada 2 | Rodada 3 | Mediana |
| --- | ---: | ---: | ---: | ---: |
| Cifrar | 244,43 | 213,99 | 278,42 | 244,43 |
| Decifrar | 250,32 | 220,25 | 218,56 | 220,25 |

**Limites.** O ensaio não constitui auditoria, certificação ou demonstração de conformidade. O arquivo permite tentativas de senha fora do aplicativo. A autenticação não distingue pessoas que conhecem a mesma senha nem detecta a substituição por uma cópia anterior válida. A implementação zera os buffers mutáveis de senha, chave e saída nativa ao concluir. O Python pode manter outras cópias dos dados em memória. A operação exige memória para a entrada, a saída e buffers temporários. O uso seguro ainda depende da integridade da máquina, da proteção da senha e da validação do conteúdo restaurado.
