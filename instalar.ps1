# Instala el launcher de fangames en Windows 10/11, para tu usuario (sin permisos de administrador):
#   irm https://raw.githubusercontent.com/Gabriel-Vallejo/fangames-launcher/main/instalar.ps1 | iex
# Vuelve a ejecutarlo para actualizar.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # la barra de progreso de PowerShell 5 hace las descargas lentísimas

$Repo = "Gabriel-Vallejo/fangames-launcher"
$Base = Join-Path $env:LOCALAPPDATA "FangamesLauncher"
$App = Join-Path $Base "app"

function Say($texto) { Write-Host "» $texto" -ForegroundColor Red }

# 1. el .exe de la última versión (lo compila GitHub Actions a partir de este repo)
Say "Busco la última versión"
$release = Invoke-RestMethod "https://api.github.com/repos/$Repo/releases/latest" -Headers @{ "User-Agent" = "fangames-launcher" }
$asset = $release.assets | Where-Object { $_.name -like "Fangames-windows-*.zip" } | Select-Object -First 1
if (-not $asset) { throw "La versión $($release.tag_name) no trae el .zip de Windows" }

$tmp = Join-Path $env:TEMP "fangames-$([guid]::NewGuid()).zip"
Say "Descargo $($asset.name)"
Invoke-WebRequest $asset.browser_download_url -OutFile $tmp -UseBasicParsing
if ($asset.digest -and $asset.digest.StartsWith("sha256:")) {
    $hash = (Get-FileHash $tmp -Algorithm SHA256).Hash.ToLower()
    if ($hash -ne $asset.digest.Substring(7)) { Remove-Item $tmp; throw "La descarga no coincide con su SHA-256" }
}
Get-Process Fangames -ErrorAction SilentlyContinue | Stop-Process -Force
if (Test-Path $App) { Remove-Item $App -Recurse -Force }
New-Item -ItemType Directory -Force $App | Out-Null
Expand-Archive $tmp -DestinationPath $App -Force
Remove-Item $tmp
$exe = Get-ChildItem $App -Recurse -Filter Fangames.exe | Select-Object -First 1
if (-not $exe) { throw "No encuentro Fangames.exe dentro del .zip" }

# 2. accesos en el menú Inicio y en el escritorio
$shell = New-Object -ComObject WScript.Shell
foreach ($carpeta in @([Environment]::GetFolderPath("Programs"), [Environment]::GetFolderPath("Desktop"))) {
    $acceso = $shell.CreateShortcut((Join-Path $carpeta "Fangames.lnk"))
    $acceso.TargetPath = $exe.FullName
    $acceso.WorkingDirectory = $exe.DirectoryName
    $acceso.Save()
}

# 3. Java, solo para el randomizer (opcional)
if (-not (Get-Command java -ErrorAction SilentlyContinue) -and (Get-Command winget -ErrorAction SilentlyContinue)) {
    $si = Read-Host "¿Instalo Java para el randomizer de Pokémon? (s/N)"
    if ($si -match "^[sS]") { winget install --id EclipseAdoptium.Temurin.21.JRE -e --accept-package-agreements --accept-source-agreements }
}

Say "Listo ($($release.tag_name)). Abre Fangames desde el menú Inicio y baja los motores en Ajustes › Motores."
