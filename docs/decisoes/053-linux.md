# 053 · Uma estação Linux gráfica por agente

16/12/2026 · Homologação local sobre 8ae8398. Complementa a [decisão 052](052-computador.md) e mantém a [decisão 001](001-executor.md) como proposta. O [roadmap](../roadmap.md) separa pesquisa autônoma e supervisão P0 da infraestrutura P1. A prova usa duas identidades sintéticas, sem contas, credenciais, provedores ou serviços de negócio.

## O que o operador pode fazer

Em **Computador**, escolha o agente e inicie a máquina. A tela mostra o último quadro recebido do Linux. A ação ocorre pelos controles do painel. É possível trocar de agente sem encerrar a outra sessão. As notas, o cálculo decimal, o trecho da última pesquisa e o aplicativo selecionado reaparecem ao abrir a máquina depois de reiniciar. A autorização da pesquisa abrange somente uma página inicial e até dois links públicos do mesmo domínio. O WOLF seleciona os próximos links em largura e para ao encontrar o termo. O termo fica local.

O [guia Windows](../instalacao-desktop.md) explica como preparar a opção. A [prévia Linux](../linux.md) ainda aguarda prova gráfica num host Linux nativo. Para a imagem local, veja [versões, somas e dependências](../pesquisa/linux053.md).

## Escolhas e limites

- A estação 052 tinha uma nota em contêiner. Para obter kernel, tela e disco independentes, o [controlador de VM](../../packages/computer/maquina053.py) inicia QEMU 10.0.13 em TCG dentro do Docker. O convidado Linux 6.12.117 tem 640 MiB e roda Xvfb com Tk como usuário 1000. O contêiner sem privilégios, portas, rede ou bind mounts recebe os arquivos verificados por entrada padrão. Teto de 1,5 GiB, 1,5 CPU e 64 processos. O kernel e a raiz do convidado são reconstruídos a cada partida.
- O [aplicativo gráfico](../../packages/computer/convidado053.py) recebe dados validados por uma porta serial, calcula expressões restritas e retorna o quadro de 800 × 480 em PNG. O WOLF repete o cálculo localmente para conferir o resultado antes de persistir. A interface não abre um terminal nem aceita comandos arbitrários. Não há clique livre por coordenada, terceiros instaláveis, áudio ou transmissão contínua. Notas, calculadora e leitor são telas do aplicativo WOLF.
- O [leitor](../../packages/evolution/pesquisa053.py) usa o [filtro](../../packages/browser/navegador049.py) e a [seleção de links](../../packages/browser/navegacao050.py) do host. Sem rede na VM, formulários, JavaScript do site, cookies, parâmetros de busca, download ou login. Só autorize endereços confiáveis. Um servidor pode dar efeito de escrita até a GET. O roteiro Playwright com login manual continua separado no Windows. A filtragem por caminho não certifica a semântica de uma URL.
- O [painel](../../apps/studio/web/computador051.js) apresenta o estado de uma identidade por vez, com até duas sessões simultâneas por processo e 20 minutos após a primeira tela. Pausa geral ou desligamento pede parada. O Docker tem um prazo de segurança de 25 minutos após iniciar o emulador. O [catálogo](../../packages/computer/computador051.py) valida a existência do agente. A seleção pertence ao operador local, sem concessão de ferramenta ao modelo. Isolar aplicativos por agente não impede o dono do mesmo perfil local de alternar entre eles.
- O [diário](../../packages/computer/desktop053.py) usa SQLite com sincronização FULL, transação, chave do pedido, revisão e exclusão por agente. A proteção do corpo depende do perfil DPAPI ou da chave AES-GCM no Linux. O volume de cada agente guarda um disco virtio de 8 MiB com duas posições de recibos contendo versão e resumos, sem texto de usuário. O diário no host contém o estado recuperável. A perda do perfil, da identidade ou do disco exige verificação. As somas dos recibos detectam divergência, mas não protegem contra o administrador do host.
- O commit do diário precede a atualização da tela. A reabertura reconstitui a tela com o diário confirmado. O disco recusa versão anterior ou conteúdo divergente na mesma versão. O plano de leitura é reservado antes da primeira consulta. Se houver interrupção antes do resultado, a reserva bloqueia novas ações até o reconhecimento. Essa operação mantém o último estado confirmado e não emite GET. O WOLF não conhece o resultado do pedido remoto interrompido. Não há retomada no meio de uma página nem garantia de efeito externo único. Uma nova autorização com outro identificador pode consultar o mesmo endereço.
- Reiniciar o WOLF não liga as VMs sem intervenção. Programas em execução, rascunhos não enviados e memória do sistema operacional expiram. Não há migração para outra estação, política de descarte de volumes, persistência de conta externa ou homologação de 24 h. Não usar como ambiente de execução de material hostil.

## Evidência

Windows 11 Home x64, Python 3.12.10, Docker Desktop com cliente 29.8.1, Edge, Debian trixie. A [prova de retomada](../../ensaios/desktop/provar_retomada053.py) inicia o controlador do PYZ em processo filho, com imagem instalada duas vezes em perfil temporário para conferir idempotência. A injeção substitui o transporte HTTP por páginas de teste. O leitor, renderização, diário, Docker, QEMU, Linux e disco são reais. A queda encerra o processo controlador com código 37 dentro da chamada de leitura. O ensaio não desliga a máquina física nem o daemon.

| Etapa | Observado no ensaio do PYZ |
| --- | --- |
| Duas partidas em paralelo | 82,08 s até as duas telas disponíveis. Discos sem recibo anterior. |
| Agente A | Nota A e pesquisa em duas páginas, termo encontrado. Versão 2. |
| Agente B | Nota B, cálculo 41 + 1 = 42, reserva e interrupção no terceiro acesso total. |
| Novo processo e mesmos volumes | 106,14 s até as duas telas. Cada disco informou a versão 2. A voltou à pesquisa e B à calculadora, sem troca das notas. |
| Reconhecimento | A pesquisa concluída continuou disponível. B saiu da pendência. Três acessos antes e três depois. Nenhuma consulta adicional durante a retomada. |

A primeira prova em fontes, antes de transferir o cálculo para a VM, levou 106,19 s e 85,56 s. São observações sob cargas diferentes. Não indicam uma meta de desempenho.

- 117 testes no Windows, incluindo os seis cenários da Issue #1, Docker e Tk. O simulado de limite de sessões precisou retornar um booleano real. A suíte final passou sem omissões.
- Seis verificações no Edge, repetidas com o Python 3.14.11 incorporado e o PYZ extraído do ZIP. Incluem tela gráfica, nota literal em 360 pixels, troca de perfil, retorno e desligamento. Os testes anteriores do painel também passaram. Pausa do leitor em 411, 504, 585, 465 e 417 ms. Mediana de 465 ms, sem inferir latência da VM.
- Debian sem rede ou socket Docker montado, quatro verificações do pacote e 25 das 26 verificações adicionais. O Tk opcional foi omitido nesse ambiente sem tela. O renderizador gráfico foi exercitado no convidado Linux real.
- Instalação temporária, atualização desde 052.1, reinstalação, exclusão mútua, integridade, reversão e remoção no Windows. Os fontes extraídos reproduziram os três ZIPs byte a byte com as dependências de empacotamento conferidas. Nessa cópia, 60 testes passaram e o ensaio opcional da estação Docker 052 foi omitido. Nenhuma atualização no perfil em uso ou publicação externa.

## Reprodução

Depois de [preparar a imagem](../pesquisa/linux053.md), use o checkout e diretórios temporários descartáveis. A prova da interface requer Node e Edge. Para a verificação Linux, mantenha os wheels conferidos em `.private/wheels051` e a imagem do ensaio disponível. Os geradores exigem destino novo.

```powershell
$env:WOLF_TESTAR_TK="1"
$env:WOLF_TESTE_DOCKER_LOCAL="1"
python -BS -m unittest tests.test_desktop053 tests.test_convidado053 tests.test_pesquisa053 tests.test_computador051 tests.test_roteiro052 tests.test_controle052 tests.test_estacao052 tests.test_navegacao050 tests.test_ambientes051 tests.test_aplicativo051 tests.test_sessao051 tests.test_wolf_engine tests.test_desktop tests.test_estudio
python -IBS ensaios/desktop/provar_retomada053.py
python -IBS ensaios/desktop/verificar_limites.py --vm
python -IBS ensaios/desktop/verificar_limites.py --computador
python -IBS scripts/desktop/empacotar.py WOLF-Desktop-053.zip
python -IBS scripts/desktop/empacotar_linux.py WOLF-Linux-053.zip
python -IBS scripts/desktop/empacotar_fontes.py WOLF-Fontes-053.zip
python -IBS ensaios/desktop/verificar.py WOLF-Desktop-052.1.zip WOLF-Desktop-053.zip
python -IBS ensaios/desktop/verificar_linux.py WOLF-Linux-053.zip --vm
```

| Arquivo privado de homologação | SHA-256 |
| --- | --- |
| WOLF-Desktop-053.zip | `3d54279d44d68cb4d3df177f6ef9eb2f555187fcb430aaa0b5abf9cacf2d9435` |
| WOLF-Linux-053.zip | `fa62b33c4150dbf3abd804c0604a8b093101b578cd3c80c3ce1b8f4f9724cf2a` |
| WOLF-Fontes-053.zip | `ca3a421b64b051bb37a8b32e31be6b7741e24d94a4147fee50413cbaf0a084aa` |

Os pacotes preservam os logotipos e excluem os binários da VM. A [política de terceiros](../../TERCEIROS.md) permanece aplicável. O laboratório não constitui aceite de produção.
