# Builds ModernPatch for every pull request of test-builds.json, for the Test PRs tab:
#   target\test-builds\<number>\   what goes in the game folder
#
# Usage:  powershell -ExecutionPolicy Bypass -File test-builds.ps1 -Patch <checkout of ModernPatch>
param([Parameter(Mandatory)][string]$Patch)
$ErrorActionPreference = 'Stop'
$Patch = (Resolve-Path $Patch).Path
$out   = "$PSScriptRoot\target\test-builds"
$work  = "$PSScriptRoot\target\test-builds-src"
$list  = Get-Content "$PSScriptRoot\test-builds.json" -Raw | ConvertFrom-Json

foreach ($dir in $out, $work) {
    if (Test-Path $dir) { Remove-Item -Recurse -Force $dir }
    New-Item -ItemType Directory $dir | Out-Null
}
$refs = $list | ForEach-Object { "+refs/pull/$($_.id)/head:refs/test-builds/$($_.id)" }
git -C $Patch fetch -q https://github.com/TweenzY-Y/Commandos2-ModernPatch.git $refs
if ($LASTEXITCODE -ne 0) { throw 'Cannot fetch the pull requests' }

$build = {
    param($Patch, $id, $src, $to)
    $ErrorActionPreference = 'Stop'
    git -C $Patch archive --format=zip -o "$src.zip" "refs/test-builds/$id"
    if ($LASTEXITCODE -ne 0) { throw "git archive of #$id failed" }
    Expand-Archive "$src.zip" $src
    if (Test-Path "$Patch\.cache") { Copy-Item -Recurse "$Patch\.cache" "$src\.cache" }
    # Its own package.ps1, as for a release; the messages of the compiler are kept in a file
    cmd /c "powershell -NoProfile -ExecutionPolicy Bypass -File `"$src\package.ps1`" > `"$src.log`" 2>&1"
    if ($LASTEXITCODE -ne 0) { throw "#$id does not build, see $src.log" }
    Expand-Archive (Get-Item "$src\out\*.zip").FullName $to
    $commit = git -C $Patch rev-parse --short "refs/test-builds/$id"
    "#$id $commit"
}
# Three at a time
$jobs = @()
foreach ($trial in $list) {
    while (@($jobs | Where-Object State -eq Running).Count -ge 3) { Start-Sleep -Milliseconds 200 }
    $jobs += Start-Job $build -ArgumentList $Patch, $trial.id, "$work\$($trial.id)", "$out\$($trial.id)"
}
$jobs | Receive-Job -Wait -AutoRemoveJob
foreach ($trial in $list) { git -C $Patch update-ref -d "refs/test-builds/$($trial.id)" }
Remove-Item -Recurse -Force $work
Copy-Item "$PSScriptRoot\test-builds.json" "$out\builds.json"
