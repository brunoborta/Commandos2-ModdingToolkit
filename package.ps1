# Builds the toolkit and assembles a zip that runs in any folder, without Python, Rust or Node:
#   target\package\Commandos2-ModdingToolkit.zip
#     Commandos2-ModdingToolkit.exe   the viewer
#     commandos.exe                   the CLI, used by the scripts
#     uv.exe                          downloads Python the first time (MIT / Apache-2.0)
#     tools\                          the scripts
#     builds\                         ModernPatch for each pull request, from test-builds.ps1
#
# Usage:  powershell -ExecutionPolicy Bypass -File package.ps1
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
[Environment]::CurrentDirectory = $PSScriptRoot

$name      = 'Commandos2-ModdingToolkit'
$uvUrl     = 'https://github.com/astral-sh/uv/releases/download/0.10.0/uv-x86_64-pc-windows-msvc.zip'
$uvSha256  = '4037B444541F695CD2EB93188A9346DE3E334AF562381411DEADE0A31C7BF898'
$out       = 'target\package'
$stage     = "$out\$name"

function Invoke-Checked([scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "Failed: $command" }
}

# 1. Build. The Visual C++ runtime goes inside the executables.
Invoke-Checked { npm.cmd --prefix apps/asset-viewer run build }
$env:RUSTFLAGS = '-C target-feature=+crt-static'
Invoke-Checked { cargo build --locked --release -p asset-viewer }
Invoke-Checked { cargo build --locked --release --bin commandos }

# 2. uv (kept in target)
New-Item -ItemType Directory -Force $out | Out-Null
$uvZip = "$out\uv-0.10.0.zip"
if (-not (Test-Path $uvZip)) { Invoke-WebRequest -Uri $uvUrl -OutFile $uvZip -UseBasicParsing }
if ((Get-FileHash $uvZip -Algorithm SHA256).Hash -ne $uvSha256) { Remove-Item $uvZip; throw 'uv checksum mismatch' }

# 3. Assemble. Only the scripts that are in git.
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory $stage | Out-Null
Copy-Item target\release\asset-viewer.exe "$stage\$name.exe"
Copy-Item target\release\commandos.exe, README.md, LICENSE, CMDT-LICENSE.txt $stage
foreach ($file in (git ls-files tools)) {
    New-Item -ItemType Directory -Force (Split-Path "$stage\$file") | Out-Null
    Copy-Item $file "$stage\$file"
}
Expand-Archive $uvZip "$out\uv" -Force
Copy-Item "$out\uv\uv.exe" $stage

if (-not (Test-Path target\test-builds\builds.json)) { throw 'Run test-builds.ps1 first' }
Copy-Item -Recurse target\test-builds "$stage\builds"

$zip = "$out\$name.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive $stage $zip
Write-Host ("Created {0} ({1:n1} MB)" -f $zip, ((Get-Item $zip).Length / 1MB))
