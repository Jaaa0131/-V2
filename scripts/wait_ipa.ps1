# Wait for the ipa branch commit-meta of a given sha; pull the ipa when it lands.
# ASCII only on purpose: Windows PowerShell 5.1 reads .ps1 as ANSI.
param([Parameter(Mandatory=$true)][string]$Sha, [int]$MaxMinutes = 45, [string]$Name = 'QGChatCoach-unsigned.ipa')

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$git = Join-Path $root 'local\git\cmd\git.exe'
$env:GIT_SSH_COMMAND = 'ssh -i "' + (Join-Path $root 'local\ssh\id_ed25519') + '" -o UserKnownHostsFile="' + (Join-Path $root 'local\ssh\known_hosts') + '" -o BatchMode=yes'

$deadline = (Get-Date).AddMinutes($MaxMinutes)
$hit = $false
while ((Get-Date) -lt $deadline) {
    & $git fetch -q origin 'ipa:refs/remotes/tmp-ipa' --force 2>$null | Out-Null
    $meta = & $git show 'refs/remotes/tmp-ipa:commit-meta.txt' 2>$null
    if ($meta -and ($meta -match "sha=$Sha")) { $hit = $true; break }
    Start-Sleep -Seconds 30
}

if (-not $hit) { Write-Output "TIMEOUT sha=$Sha ipa not built yet"; exit 1 }

$out = Join-Path $root ('local\build\' + $Name)
New-Item -ItemType Directory -Force (Split-Path $out) | Out-Null
cmd /c "`"$git`" show refs/remotes/tmp-ipa:QGChatCoach-unsigned.ipa > `"$out`""
$len = (Get-Item $out).Length
$hash = (Get-FileHash $out -Algorithm SHA256).Hash.ToLower()
Write-Output "IPA_FILE=$out"
Write-Output ("IPA_BYTES=" + $len)
Write-Output ("IPA_SHA256=" + $hash)
Write-Output ('IPA_META=' + (($meta -join ' ') -replace '\s+', ' '))
