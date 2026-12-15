#requires -Version 7.2
param([Parameter(Mandatory)][string]$Pasta)
$ErrorActionPreference = 'Stop'
$scriptAssinatura = Join-Path $PSScriptRoot 'assinatura.ps1'
$destino = [IO.Directory]::CreateTempSubdirectory('wolf-assinatura-')
$chave = [Security.Cryptography.RSA]::Create(3072)
$outra = [Security.Cryptography.RSA]::Create(3072)
function Exigir-Recusa([scriptblock]$acao) {
    try { & $acao } catch { return }
    throw 'Validação aceitou alteração indevida.'
}
try {
    $json = Get-Content -LiteralPath (Join-Path $Pasta 'inventario.json') -Raw | ConvertFrom-Json
    $v = [int]$json.versao
    $d = $destino.FullName
    foreach ($nome in @("WOLF-Estudio-$v.zip",'WOLF-Estudio-fontes.zip','Abrir WOLF.cmd','LEIA-ME.txt',
                        'SHA256SUMS.txt','WOLF-Estudio.pyz','inventario.json')) {
        Copy-Item -LiteralPath (Join-Path $Pasta $nome) -Destination $d
    }
    $alvo = @{Pasta=$d; Versao=$v; Revisao=$json.revisao}
    $pub = [Convert]::ToBase64String($chave.ExportSubjectPublicKeyInfo())
    & $scriptAssinatura @alvo -ChaveDoDistribuidor $chave
    & $scriptAssinatura @alvo -ChavePublica $pub
    Exigir-Recusa { & $scriptAssinatura @alvo -ChavePublica ([Convert]::ToBase64String($outra.ExportSubjectPublicKeyInfo())) }
    Exigir-Recusa { & $scriptAssinatura @alvo -ChaveDoDistribuidor $chave }
    Exigir-Recusa { & $scriptAssinatura -Pasta $d -Versao ($v+1) -Revisao $json.revisao -ChavePublica $pub }
    $arquivo = Join-Path $d 'inventario.json'
    $bytes = [IO.File]::ReadAllBytes($arquivo)
    [IO.File]::AppendAllText($arquivo,' ')
    Exigir-Recusa { & $scriptAssinatura @alvo -ChavePublica $pub }
    [IO.File]::WriteAllBytes($arquivo,$bytes)
    [IO.File]::AppendAllText((Join-Path $d "WOLF-Estudio-$v.zip"),'x')
    Exigir-Recusa { & $scriptAssinatura @alvo -ChavePublica $pub }
    Write-Output 'OK cinco recusas, chaves efêmeras, cópia descartável.'
} finally {
    $chave.Dispose()
    $outra.Dispose()
    $temp = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath([IO.Path]::GetTempPath()))
    $destino.Refresh()
    if ($destino.Parent.FullName -eq $temp -and $destino.Name.StartsWith('wolf-assinatura-') -and
        !($destino.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        foreach ($item in $destino.GetFiles()) { $item.Delete() }
        $destino.Delete()
    }
}
