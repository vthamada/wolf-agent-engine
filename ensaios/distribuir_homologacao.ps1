#requires -Version 7.2
# Gera uma nova candidata local. Esta chave não representa a identidade do distribuidor.
param([Parameter(Mandatory)][string]$Destino)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$dest = [IO.Path]::GetFullPath($Destino, (Get-Location).Path)
if (Test-Path -LiteralPath $dest) { throw 'A pasta de saída precisa ser nova.' }
$raiz = Split-Path -Parent $PSScriptRoot
$rev = git -C $raiz rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $rev -notmatch '^[a-f0-9]{40}$') { throw 'Revisão ausente.' }
python -I -B -S (Join-Path $PSScriptRoot 'liberar_estudio.py') $dest
if ($LASTEXITCODE -ne 0) { throw 'A distribuição não passou pelos testes.' }
$verificador = Join-Path $PSScriptRoot 'assinatura.ps1'
$alvo = @{Pasta=$dest; Versao=15; Revisao=$rev}
$rsa = [Security.Cryptography.RSA]::Create(3072)
try {
    $pub = $rsa.ExportSubjectPublicKeyInfo()
    $texto = [Convert]::ToBase64String($pub)
    & $verificador @alvo -ChaveDoDistribuidor $rsa
    & $verificador @alvo -ChavePublica $texto
    $caminho = Join-Path $dest 'homologacao-publica.spki'
    $saida = [IO.File]::Open($caminho, 'CreateNew', 'Write', 'None')
    try { $saida.Write($pub, 0, $pub.Length) } finally { $saida.Dispose() }
    Write-Output ('SHA-256 da chave de homologação ' + (Get-FileHash -LiteralPath $caminho).Hash)
} finally { $rsa.Dispose() }
