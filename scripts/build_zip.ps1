# Genera dist/PROYECTO_FINAL_GRUPO_04.zip desde los archivos VERSIONADOS en Git (sin .env, tfstate ni caches).
# Uso (desde la raíz del repo, con los cambios ya confirmados en un commit):  .\scripts\build_zip.ps1
$ErrorActionPreference = "Stop"
$raiz = (git rev-parse --show-toplevel).Trim()
Set-Location $raiz

if (git status --porcelain) {
    Write-Warning "Hay cambios sin confirmar: el ZIP solo incluye lo que está en HEAD."
}

$nombre = "PROYECTO_FINAL_GRUPO_04"
$salida = Join-Path $raiz "dist"
$stage = Join-Path $salida $nombre
$zip = Join-Path $salida "$nombre.zip"

if (Test-Path $salida) { Remove-Item $salida -Recurse -Force }
New-Item -ItemType Directory -Path $stage | Out-Null

# 1) Esqueleto reglamentario (01, 02, 03, 05 + LEEME de 04)
Copy-Item -Path (Join-Path $raiz "entregables/$nombre/*") -Destination $stage -Recurse

# 2) Código y configuración: git archive excluye todo lo no versionado
$tmpZip = Join-Path $salida "codigo.zip"
git archive --format=zip -o $tmpZip HEAD -- . ":(exclude)entregables"
Expand-Archive -Path $tmpZip -DestinationPath (Join-Path $stage "04_CODIGO_Y_CONFIGURACION") -Force
Remove-Item $tmpZip

# 3) Verificación anti-secretos antes de comprimir
$patron = 'sk-[A-Za-z0-9]{20,}|gsk_[A-Za-z0-9]{20,}|\d{8,10}:[A-Za-z0-9_-]{30,}|BEGIN (RSA|OPENSSH|PRIVATE)|ghp_[A-Za-z0-9]{20,}'
$hallazgos = Get-ChildItem $stage -Recurse -File |
    Where-Object { $_.Extension -notin ".png", ".jpg", ".mp4", ".pdf", ".pptx" } |
    Select-String -Pattern $patron
$prohibidos = Get-ChildItem $stage -Recurse -Force -File |
    Where-Object { $_.Name -match '^\.env$|\.tfstate|\.tfvars$' }
if ($hallazgos -or $prohibidos) {
    $hallazgos | ForEach-Object { Write-Error "Posible secreto: $($_.Path):$($_.LineNumber)" -ErrorAction Continue }
    $prohibidos | ForEach-Object { Write-Error "Archivo prohibido: $($_.FullName)" -ErrorAction Continue }
    throw "Se detectaron secretos o archivos prohibidos. ZIP no generado."
}

# 4) Comprimir
Compress-Archive -Path $stage -DestinationPath $zip -CompressionLevel Optimal
Write-Host "ZIP generado: $zip"
