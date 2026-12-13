# CI watcher: wait for the swift-tests log of a given sha, report pass/fail, pull the ipa when it lands.
# ASCII only on purpose: Windows PowerShell 5.1 reads .ps1 as ANSI.
param([Parameter(Mandatory=$true)][string]$Sha, [int]$MaxMinutes = 30)

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$git = Join-Path $root 'local\git\cmd\git.exe'
$env:GIT_SSH_COMMAND = 'ssh -i "' + (Join-Path $root 'local\ssh\id_ed25519') + '" -o UserKnownHostsFile="' + (Join-Path $root 'local\ssh\known_hosts') + '" -o BatchMode=yes'

$deadline = (Get-Date).AddMinutes($MaxMinutes)
$found = $null
while ((Get-Date) -lt $deadline) {
    & $git fetch -q origin 'ci-logs:refs/remotes/tmp-ci' --force 2>$null | Out-Null
    $metas = & $git ls-tree -r --name-only refs/remotes/tmp-ci 2>$null | Where-Object { $_ -like 'logs/swift-tests/*/meta.txt' }
    foreach ($m in $metas) {
        $body = & $git show "refs/remotes/tmp-ci:$m" 2>$null
        if ($body -match "sha=$Sha") { $found = $m; break }
    }
    if ($found) { break }
    Start-Sleep -Seconds 30
}

if (-not $found) { Write-Output "TIMEOUT sha=$Sha no log yet"; exit 1 }

$dir = ($found -replace '/meta.txt$', '')
$err = & $git show "refs/remotes/tmp-ci:$dir/errors.txt" 2>$null
$build = & $git show "refs/remotes/tmp-ci:$dir/build.log" 2>$null
$errLines = @($err | Where-Object { $_ -match 'error:' -and $_ -notmatch 'xcodebuild rc=' })

Write-Output "LOG_DIR=$dir"
if (($build -match 'TEST SUCCEEDED') -and ($errLines.Count -eq 0)) { Write-Output 'SWIFT_TESTS=PASS' } else { Write-Output 'SWIFT_TESTS=FAIL' }
if ($errLines.Count -gt 0) {
    Write-Output 'ERRORS:'
    $errLines | Select-Object -Unique | Select-Object -First 20 | ForEach-Object { Write-Output ('  ' + ($_ -replace '^.*?/Sources/', 'Sources/')) }
}
$tail = ($build | Select-Object -Last 4) -join ' | '
Write-Output ('BUILD_TAIL: ' + $tail)

& $git fetch -q origin 'ipa:refs/remotes/tmp-ipa' --force 2>$null | Out-Null
$ipaMsg = & $git log -1 --pretty=%s refs/remotes/tmp-ipa 2>$null
Write-Output "IPA_BRANCH_HEAD=$ipaMsg"
if ($ipaMsg -match $Sha) {
    $out = Join-Path $root 'local\build\QGChatCoach-unsigned.ipa.new'
    New-Item -ItemType Directory -Force (Split-Path $out) | Out-Null
    cmd /c "`"$git`" show refs/remotes/tmp-ipa:QGChatCoach-unsigned.ipa > `"$out`""
    $len = (Get-Item $out).Length
    $hash = (Get-FileHash $out -Algorithm SHA256).Hash.ToLower()
    Write-Output "IPA_NEW=$out"
    Write-Output ("IPA_SIZE_MB=" + [math]::Round($len/1MB,2))
    Write-Output "IPA_SHA256=$hash"
}
