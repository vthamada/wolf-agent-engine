#requires -Version 7.2
# Assinatura destacada do inventário. O verificador recebe a chave pública por canal independente.
[CmdletBinding(DefaultParameterSetName='Conferir')]
param(
    [Parameter(Mandatory)][string]$Pasta,
    [Parameter(Mandatory)][int]$Versao,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{40}$')][string]$Revisao,
    [Parameter(Mandatory,ParameterSetName='Conferir')][string]$ChavePublica,
    [Parameter(Mandatory,ParameterSetName='Assinar')][System.Security.Cryptography.RSA]$ChaveDoDistribuidor
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$raiz = Get-Item -LiteralPath $Pasta -Force
if (!$raiz.PSIsContainer -or $raiz.LinkType) { throw 'Pasta inválida.' }
function Obter-ArquivoLocal([string]$nome) {
    $item = Get-Item -LiteralPath (Join-Path $raiz.FullName $nome) -Force
    if ($item.PSIsContainer -or $item.LinkType -or $item.Length -gt 128MB) { throw 'Arquivo inválido.' }
    return $item.FullName
}

$manifesto = [IO.File]::ReadAllBytes((Obter-ArquivoLocal 'inventario.json'))
$algoritmo = [Security.Cryptography.HashAlgorithmName]::SHA256
$padding = [Security.Cryptography.RSASignaturePadding]::Pss
$assinar = $PSCmdlet.ParameterSetName -eq 'Assinar'
if (!$assinar) {
    $rsa = [Security.Cryptography.RSA]::Create()
    try {
        $bytes = [Convert]::FromBase64String($ChavePublica)
        $lidos = 0
        $rsa.ImportSubjectPublicKeyInfo($bytes, [ref]$lidos)
        $prova = [IO.File]::ReadAllBytes((Obter-ArquivoLocal 'inventario.sig'))
        if ($lidos -ne $bytes.Length -or $rsa.KeySize -lt 3072 -or
            !$rsa.VerifyData($manifesto, $prova, $algoritmo, $padding)) { throw 'Assinatura inválida.' }
    } finally { $rsa.Dispose() }
}
$dados = [Text.Encoding]::UTF8.GetString($manifesto) | ConvertFrom-Json -AsHashtable
if ($dados.versao -ne $Versao -or $dados.revisao -cne $Revisao) { throw 'Revisão inesperada.' }
$nomes = @("WOLF-Estudio-$Versao.zip", 'WOLF-Estudio-fontes.zip', 'Abrir WOLF.cmd',
           'LEIA-ME.txt', 'SHA256SUMS.txt', 'WOLF-Estudio.pyz')
if ($dados.somas.Count -ne $nomes.Count) { throw 'Inventário incompleto.' }
foreach ($nome in $nomes) {
    $hash = (Get-FileHash -LiteralPath (Obter-ArquivoLocal $nome) -Algorithm SHA256).Hash
    if ($hash -ine $dados.somas[$nome]) { throw 'Arquivo divergente.' }
}
if ($assinar) {
    if ($ChaveDoDistribuidor.KeySize -lt 3072) { throw 'Chave insuficiente.' }
    $prova = $ChaveDoDistribuidor.SignData($manifesto, $algoritmo, $padding)
    $saida = [IO.File]::Open((Join-Path $raiz.FullName 'inventario.sig'), 'CreateNew', 'Write', 'None')
    try { $saida.Write($prova, 0, $prova.Length) } finally { $saida.Dispose() }
}
Write-Output 'OK inventário, versão, revisão, assinatura e seis arquivos.'
