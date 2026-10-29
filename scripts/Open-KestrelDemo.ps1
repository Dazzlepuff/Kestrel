param(
    [string]$ServerAddress = '10.10.10.2',
    [string]$Username = 'root',
    [string]$IdentityFile,
    [ValidateRange(1024,65535)][int]$LocalPort = 3000
)
$ErrorActionPreference = 'Stop'
# Public host key verified independently from the Proxmox console, not a secret.
$publicHostKey = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEpGbdWQ/8bY2pyeUPFyUcn2fFFRMC8rHbtswgscPNs9'
$knownHosts = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($knownHosts, "kestrel-portable-pve $publicHostKey`n", [System.Text.UTF8Encoding]::new($false))
    $sshArguments = @('-NT', '-o', 'HostKeyAlias=kestrel-portable-pve',
        '-o', "UserKnownHostsFile=$knownHosts", '-o', 'StrictHostKeyChecking=yes',
        '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=15',
        '-o', 'ServerAliveCountMax=3', '-L', "127.0.0.1:${LocalPort}:127.0.0.1:13000")
    if ($IdentityFile) {
        if (-not (Test-Path -LiteralPath $IdentityFile -PathType Leaf)) { throw 'SSH identity file not found.' }
        $sshArguments += @('-i', $IdentityFile)
    }
    $sshArguments += "$Username@$ServerAddress"
    Write-Output "Connect this laptop to the Omada Wi-Fi. Authenticate to Proxmox when prompted."
    Write-Output "Then open http://127.0.0.1:$LocalPort and use the separate Kestrel dashboard credentials."
    Write-Output 'Keep this terminal open; press Ctrl+C to close the tunnel.'
    & ssh.exe @sshArguments
    if ($LASTEXITCODE -ne 0) { throw "SSH exited with code $LASTEXITCODE" }
} finally {
    Remove-Item -LiteralPath $knownHosts -ErrorAction SilentlyContinue
}
