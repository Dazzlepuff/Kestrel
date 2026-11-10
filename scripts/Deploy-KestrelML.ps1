param(
    [string]$ServerAddress = '10.10.10.2',
    [string]$IdentityFile
)
$ErrorActionPreference = 'Stop'
$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'deployment.json') -Raw | ConvertFrom-Json
foreach ($leaf in @($config.payload, $config.controller)) {
    if ($leaf -notmatch '^kestrel-(ml|dashboard)-[A-Za-z0-9.-]+$') { throw 'Invalid deployment filename.' }
}
if ($config.sha256 -notmatch '^[0-9a-f]{64}$') { throw 'Invalid package checksum.' }
$payload = Join-Path $PSScriptRoot $config.payload
if ((Get-FileHash -LiteralPath $payload -Algorithm SHA256).Hash.ToLowerInvariant() -ne $config.sha256) {
    throw 'Package checksum failed; copy the complete package again.'
}
$knownHosts = [IO.Path]::GetTempFileName()
try {
    $hostKey = 'kestrel-portable-pve ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEpGbdWQ/8bY2pyeUPFyUcn2fFFRMC8rHbtswgscPNs9'
    [IO.File]::WriteAllText($knownHosts, $hostKey + "`n", [Text.Encoding]::ASCII)
    $knownHostsOption = 'UserKnownHostsFile="' + $knownHosts.Replace('\', '/') + '"'
    $sshOptions = @('-o', 'HostKeyAlias=kestrel-portable-pve', '-o', $knownHostsOption,
        '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=15',
        '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=3')
    if ($IdentityFile) { $sshOptions += @('-i', $IdentityFile, '-o', 'IdentitiesOnly=yes') }
    Write-Output 'Uploading to Proxmox. Enter your Proxmox root password locally when prompted.'
    & scp.exe @sshOptions $payload (Join-Path $PSScriptRoot $config.controller) "root@${ServerAddress}:/root/"
    if ($LASTEXITCODE -ne 0) { throw 'Upload failed.' }
    Write-Output 'Starting deployment. A second Proxmox password prompt may appear.'
    & ssh.exe @sshOptions "root@$ServerAddress" python3 "/root/$($config.controller)" `
        --archive "/root/$($config.payload)" --sha256 $config.sha256
    if ($LASTEXITCODE -ne 0) { throw 'Deployment did not pass. Keep the output for diagnosis.' }
    Write-Output 'Completed. Keep using your existing dashboard tunnel at http://127.0.0.1:3000.'
}
finally {
    Remove-Item -LiteralPath $knownHosts -Force -ErrorAction SilentlyContinue
}
