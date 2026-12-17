# 053 · Inicialização de Linux gráfico em QEMU

A [prova 052](vm052.md) demonstrou que duas identidades podem retomar discos distintos com um programa de inicialização próprio. O [preparador 053](../../ensaios/desktop/preparar_linux053.py) testa outra condição. Uma máquina virtual emulada sem rede deve executar um aplicativo gráfico comum com usuário sem privilégios, entregar sua tela e acessar um disco virtual de dados. O ensaio utiliza apenas dados sintéticos.

## Reprodução no Windows

Use Docker Desktop 29.8.1 com a imagem local indicada na [instalação](../instalacao-desktop.md), CPython 3.12.10 x64 e zlib 1.3.1. Execute na raiz do repositório, em diretório privado. As preparações exigem acesso ao Debian trixie. Pule uma preparação se já houver um tar correspondente. A montagem produz o kernel e o initramfs na pasta privada do ensaio. A prova inicia a VM e a encerra, sem conservar o disco sintético.

```powershell
python -I -B -S ensaios/desktop/provar_vm052.py --preparar
python -I -B -S ensaios/desktop/preparar_linux053.py --preparar
python -I -B -S ensaios/desktop/preparar_linux053.py --manifesto
python -I -B -S ensaios/desktop/preparar_linux053.py --montar
python -I -B -S ensaios/desktop/preparar_linux053.py --provar
```

O APT obtém o índice e os pacotes verificados pelo chaveiro da imagem. Usa uma lista privada e o modo de download, sem instalação ou scripts de manutenção no sistema. O instalador de laboratório exige a soma canônica do conjunto verificado. Não substitua o valor automaticamente quando o repositório mudar. Confira novas versões, correções, dependências e licenças, depois repita as provas em pasta separada.

| Artefato local | SHA-256 |
| --- | --- |
| Manifesto de 159 arquivos Debian do convidado | `58cceba6aa65bebfbccad4a5063238a00382496f56d98b7b860c87f67c806cdb` |
| Manifesto de 46 arquivos Debian do emulador | `e8b19c1e11f418dde2bb943173db3c324c75a51ca80a70edc53cd7099240d477` |
| Cópia inicial de `.private/linux053/debian.tar` | `b2aaff6d9e5caae88ec3ecf38b15e98647de60bbf5b4b33c0d2a2d492715165d` |
| Cópia inicial de `.private/qemu052.tar` | `1ac9f379527d955fc49dbf500326eac3360e6a6ce14e7b87c031054ce9d1eb49` |
| `.private/linux053/vmlinuz` | `ed8f0dbdbefe3994093937f5ee934818ae902b88cb0b6bc423811c10d55b87b0` |
| `.private/linux053/initramfs.cpio.gz` | `4d36e596faed8269e6cb5f506319bde00f0fce022b79f8e60ec764dc02fdc71f` |

A função `manifestar(caminho)` lê nomes ASCII únicos sem diretórios. Ordena pelo nome original de cada .deb e gera para cada item uma linha com SHA-256 hexadecimal minúsculo dos bytes, dois espaços, nome exato e LF. O SHA-256 dessas linhas ignora as datas, a ordem e o proprietário do tar. O initramfs usa CPIO newc e gzip sem data. Mudanças de Python ou zlib podem alterar a soma do gzip. Os valores identificam a revisão aprovada no laboratório.

## Funcionamento e evidências

- O Docker executa QEMU em TCG, sem KVM, montagens do host ou rede. O contêiner usa UID/GID 65534, raiz de leitura, capacidades removidas, 2 GiB, duas CPUs, limite de 64 processos e diretório temporário de 1.600 MiB. O convidado x86_64 recebe 640 MiB.
- O kernel 6.12.117+deb13-cloud-amd64 carrega o initramfs. O processo de inicialização configura dispositivos, monta diretórios virtuais e carrega virtio_blk. Caso o primeiro disco virtio exista, seu modo passa a 0600 para o UID 1000, com `WOLF_DISCO_053=1`. Nenhum sistema de arquivos desse disco é montado. Só conecte o disco de trabalho virtual exclusivo da identidade.
- A sessão abandona grupos adicionais e passa a UID/GID 1000 antes do Xvfb e do Python. O Xvfb escuta localmente sem TCP e disponibiliza `/tmp/Xvfb_screen0`. A porta ttyS0 opera em modo bruto sem eco a 115200 para entrada e saída do aplicativo. Diagnósticos seguem por ttyS1. O programa `/guest.py` entra por um segundo arquivo CPIO comprimido com gzip, lido somente na VM. A sessão encerra o servidor gráfico ao sair e o init desliga a máquina.
- O ensaio gráfico validou uma janela Tk com DejaVu Sans, UID/GID 1000, XWD de 800 × 480 com profundidade 24, escrita e releitura em disco virtual de 8 MiB e desligamento. A leitura de diagnóstico da primeira prova bem-sucedida indicou 1.539.232 bytes no XWD e tempo do kernel de 47,61 s até o desligamento. Esse número exclui a preparação do contêiner e depende da carga. O ensaio isolado não mede interação contínua, persistência após falha ou latência do Desktop.
- Duas falhas ficaram visíveis no desenvolvimento. A biblioteca libz faltava na seleção do initramfs e o CPIO complementar sem alinhamento não era reconhecido. A montagem passou a incluir zlib1g e a entregar o arquivo complementar comprimido.

## Dependências e distribuição

Foram consultados os avisos dos pacotes baixados, disponíveis dentro dos .deb em `usr/share/doc/<pacote>/copyright` conforme a [política Debian](https://www.debian.org/doc/debian-policy/ch-docs.html#copyright-information). A triagem abaixo orienta o laboratório. Uma distribuição dos binários precisa de revisão individual de todas as dependências.

| Grupo conferido | Referência a preservar |
| --- | --- |
| [Linux](https://www.kernel.org/doc/html/latest/process/license-rules.html) 6.12.117-1, [QEMU](https://www.qemu.org/docs/master/about/license.html) 10.0.13, BusyBox estático 1.37.0 | GPL versão 2 e condições específicas de componentes. Confira as obrigações de disponibilização do código-fonte correspondente antes de redistribuir. |
| SeaBIOS 1.16.3, glibc 2.41 | Avisos LGPL e outras licenças por componente. Verifique as condições de modificação e substituição das bibliotecas. |
| Python 3.13.5, Tcl/Tk 8.6.16, Xvfb 21.1.16, xdotool 3.20160805.1 | Preservar avisos PSF, Tcl/Tk, X.Org e BSD de três cláusulas, além das licenças individuais indicadas nos pacotes. |
| DejaVu 2.37 | Avisos de Bitstream Vera e DejaVu. Revisar também os termos das modificações e do empacotamento Debian. |

Os arquivos binários permanecem privados. A montagem mínima não transporta toda a documentação de copyright dos .deb. Mantenha os arquivos sob `.private` fora dos pacotes públicos e do Git. A licença Apache do código próprio não substitui as licenças desses componentes. O ambiente usa uma cópia fixa e exige manutenção para correções de segurança. Sem revisão adicional, não execute conteúdo hostil, contas ou dados reais nesta configuração.
