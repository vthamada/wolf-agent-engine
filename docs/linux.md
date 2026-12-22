# WOLF Desktop para Linux x86_64 · prévia 056.1

Primeiro alvo de teste com CPython 3.12, módulo venv, glibc 2.28 ou posterior e Chromium ou Google Chrome instalado pelo sistema. A sessão gráfica deve pertencer a uma conta comum. Não use sudo, contêiner privilegiado ou opções que desabilitem o sandbox do navegador. O WOLF busca o navegador em /usr/bin. Distribuições com navegador disponível apenas via Snap ou Flatpak ainda precisam de validação.

## Instalação

Compare o SHA-256 do ZIP com o valor fornecido pelo mantenedor. Extraia o arquivo em uma pasta privada, abra um terminal nessa pasta e execute os comandos abaixo. A primeira instalação baixa três dependências do PyPI. O ambiente virtual pertence à pasta atual.

```sh
sha256sum -c SHA256SUMS.txt
python3.12 -m venv .venv
.venv/bin/python -I -m pip install --only-binary=:all: --require-hashes -r requirements-linux.txt
sh abrir-wolf.sh
```

Se estiver usando o repositório, crie o ambiente virtual e instale as dependências da mesma forma. Na raiz, execute `.venv/bin/python -I -B estudio.py --desktop` no lugar do lançador. Execute `.venv/bin/python -B -m unittest tests.test_linux051` para validar uma conversa com servidor de teste local e uma rotina em perfil temporário. Não acrescente a opção -S no Linux.

## Começar a usar

1. Em **Provedores**, confira o endereço do seu servidor. As bases padrão são `http://127.0.0.1:11434` para Ollama, `http://127.0.0.1:1234/v1` para LM Studio e `http://127.0.0.1:8080/v1` para llama.cpp. Instale e inicie apenas o servidor desejado. O modelo precisa estar disponível localmente.
2. Em **Agentes**, crie um perfil, escolha o provedor, consulte os modelos, defina instruções e limites. Em **Conversas**, confirme o perfil antes de enviar. O aplicativo também oferece lembretes sem IA.
3. Para inspecionar as rotinas com a janela fechada, use `.venv/bin/python -I -B WOLF-Estudio.pyz rotinas estado`. Para pausar todas, troque `estado` por `parar`. Use **Pausar tudo** antes de atualizar ou remover a pasta. Sem serviço de inicialização automática no Linux.

## Dados e limites

O diretório de dados fica em `$XDG_DATA_HOME/WOLF` ou `~/.local/share/WOLF`. O histórico protegido usa AES-256-GCM. A chave local fica separada em `~/.config/wolf-agent-engine/historico-v1.key` com acesso 0600. Preserve chave e dados em backup seguro. Quem controla essa conta pode acessar ambos. Metadados e configurações de perfil não têm criptografia integral de disco. Não existe migração automática do histórico Windows. Nunca compartilhe essas pastas com outra pessoa.

Prova executada em Linux amd64 sem rede externa, com processo auxiliar de conversa, servidor compatível simulado em loopback, reabertura do histórico, integridade e retomada de rotina. Ainda faltam estação Linux gráfica, modelo real nesse sistema, login de assinaturas e Docker nativo. As janelas com login assistido e o rascunho nativo são exclusivos do Windows nesta revisão.

A estação experimental mantém uma nota cifrada de até 1.000 bytes em volume Docker por agente. Fechar mantém o volume. A reabertura exige o identificador de instalação e a chave originais. A estação ainda aguarda teste em Docker nativo Linux. O roteiro autenticado e o leitor são exclusivos do Windows.

A máquina virtual gráfica 053 é opcional. A prova com convidado Linux foi feita em host Windows. Docker nativo, renderização e recuperação em host Linux continuam pendentes. Para laboratório, use os fontes 056.1, o procedimento de `docs/pesquisa/linux053.md` e o Python do ambiente virtual com `-IB ensaios/desktop/instalar_vm053.py --instalar` na raiz dos fontes. A imagem local vai para `WOLF/Desktop/vm053` na pasta de dados XDG. O diário cifrado em `linux053`, a identidade em `estacoes052`, a chave do usuário e o volume Docker específico precisam ser preservados. O pacote não baixa a imagem.

O analisador opcional exige Docker instalado pelo sistema, daemon local acessível e a imagem Linux amd64 `python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. Não exponha o socket, não altere permissões do sistema e não conceda acesso ao Docker só para experimentar o WOLF. A análise é independente das conversas.
