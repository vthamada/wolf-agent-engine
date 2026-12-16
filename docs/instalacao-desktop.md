# WOLF Desktop para Windows x64

Na revisão 048, vincule cada assinatura ou conexão de API em **Agentes → Ver modelos → Salvar agente** antes de enviar. Confira o perfil conectado no cliente oficial. Em um grupo misto, o parecer local pode seguir para a nuvem na revisão. Para manter toda a conversa no computador, use apenas servidores locais de confiança sem saída externa.

## Primeira instalação

1. Use uma conta individual em uma estação Windows x64 com Microsoft Edge ou Google Chrome em Arquivos de Programas. Não precisa de Python, terminal de desenvolvimento, Docker nem administrador.
2. Receba o ZIP e o SHA-256 esperado por um canal confiável. Compare com a saída de `Get-FileHash .\WOLF-Desktop-048.zip -Algorithm SHA256` antes de abrir. Pare se faltar o valor de referência, se ele divergir ou se o sistema bloquear a execução. O pacote do WOLF ainda não tem assinatura de distribuição.
3. Extraia todo o conteúdo em uma pasta local nova e curta, fora de sincronização. Abra **Instalar ou atualizar.cmd** e aguarde a confirmação. Guarde o ZIP para manutenção.
4. Abra **WOLF Desktop** pelo menu Iniciar. Se o atalho estiver indisponível, abra **%LOCALAPPDATA%\Programs\WOLF-Desktop\WOLF Desktop.cmd**. Mantenha a janela do terminal aberta enquanto usa o programa.
5. Abra **Provedores** e configure seu próprio provedor antes de conversar. Para modelos locais, execute seu servidor no mesmo computador e carregue um modelo. Para assinatura, instale o cliente oficial e entre na sua conta. APIs exigem chave pessoal e podem cobrar por uso. Verifique o modelo e o destino antes de enviar conteúdo.

6. Em **Agentes**, defina o nome, as instruções e o modelo preferido. Nas conversas, selecione o agente, confira o destino e autorize os limites antes de enviar. Para coordenação paralela, crie um grupo com pelo menos três agentes com as permissões de enviar e receber.
7. Se uma chamada ficar incerta, confira o histórico e o consumo no provedor antes de decidir se envia um novo pedido. Nunca mande chaves, arquivos de histórico ou conversas para suporte. Informe a versão, o provedor, a etapa e a mensagem de erro sem conteúdo privado.

Consulte o arquivo **PROVEDORES.txt** na raiz do pacote. O catálogo tem teto de 1.000 tentativas acumuladas. A estimativa de saída e o limite de chamadas de API não garantem um teto monetário. Use o controle de gastos da conta do provedor.

Nenhum modelo, cliente de assinatura, conta ou histórico acompanha a instalação. O aplicativo usa o navegador em janela própria e um servidor local temporário. Não exponha sua porta na rede. Use somente provedores e dados autorizados.

Na atualização de agentes anteriores com API, use **Ver modelos** e salve o vínculo. Uma mudança da conexão exige nova confirmação. Antes de atualizar, termine as rodadas pagas em andamento. As versões anteriores não aplicam os limites por período. Suspenda envios pagos se precisar voltar de versão.

## Atualização e remoção

Feche o aplicativo e aguarde o fim das chamadas. Antes de atualizar, preserve uma cópia offline dos dados com acesso restrito. Dados individuais ficam em **%LOCALAPPDATA%\WOLF\Desktop** e as conexões em **%LOCALAPPDATA%\WOLF\Conexoes**. A proteção depende do usuário Windows. Copiar essas pastas para outra estação não garante recuperação.

- **Verificar instalacao.cmd** confere os arquivos da versão ativa e carrega o programa sem iniciar uma conversa.
- **Instalar ou atualizar.cmd** de um novo ZIP validado prepara a versão ao lado da anterior e troca o lançador depois da verificação. O programa continua na pasta Programs e conserva o perfil.
- **Restaurar anterior.cmd** exige uma atualização já concluída. Volta ao programa anterior, sem reverter bancos ou conexões. Use apenas entre versões compatíveis com os mesmos dados.
- **Remover WOLF.cmd** na pasta extraída remove as versões gerenciadas e o atalho. Preserva conversas, conexões e credenciais locais. Desconecte as contas e revogue as chaves no provedor antes de repassar uma máquina.

A conferência por SHA-256 detecta mudanças em relação ao manifesto. A confiança inicial depende da origem do ZIP e da verificação independente do seu hash.

## Montagem

Na raiz do projeto, execute `python -I -B -S ensaios/desktop/empacotar.py WOLF-Desktop.zip`. O destino precisa ser novo. O gerador usa o [Python 3.14.11 incorporável x64](https://www.python.org/downloads/release/python-31411/) da Python Software Foundation, confere o SHA-256 fixado e inclui os arquivos originais com a licença em **programa\LICENSE.txt**. Para montar offline, coloque o arquivo oficial **python-3.14.11-embed-amd64.zip** em **.private** na raiz. O WOLF usa a lista explícita de módulos e recursos do Estúdio. O modo Desktop não inicializa o piloto de demonstração.

Para testar duas revisões confiáveis em perfil temporário, rode `python -I -B -S ensaios/desktop/verificar.py WOLF-Desktop-anterior.zip WOLF-Desktop.zip`.
