param([string]$BackupArchive)

$ErrorActionPreference = 'Stop'
$state = Join-Path $PSScriptRoot '.state'
$compose = Join-Path $PSScriptRoot 'compose.yaml'
$config = Join-Path $PSScriptRoot '.env'

$docker = (Get-Command docker.exe -ErrorAction SilentlyContinue).Source
if (-not $docker) {
    $docker = Get-Process -Name docker -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -match '[\\/](?:DockerDesktop|Docker)[\\/]resources[\\/]bin[\\/]docker\.exe$' } |
        Select-Object -First 1 -ExpandProperty Path
}
if (-not $docker) {
    $localApps = [Environment]::GetFolderPath('LocalApplicationData')
    $programFiles = [Environment]::GetFolderPath('ProgramFiles')
    $docker = @(
        "$localApps\Programs\DockerDesktop\resources\bin\docker.exe",
        "$programFiles\Docker\Docker\resources\bin\docker.exe"
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (-not $docker) {
    throw 'Docker Desktop was not found. Start Docker Desktop or add docker.exe to PATH.'
}

$dockerBin = Split-Path -Parent $docker
$env:Path = "$dockerBin;$env:Path"
$check = New-Object System.Diagnostics.ProcessStartInfo
$check.FileName = $docker
$check.Arguments = 'version --format "{{.Server.Os}}"'
$check.UseShellExecute = $false
$check.RedirectStandardOutput = $true
$engine = [System.Diagnostics.Process]::Start($check)
$os = $engine.StandardOutput.ReadToEnd().Trim()
$engine.WaitForExit()
if ($engine.ExitCode -ne 0 -or $os -ne 'linux') {
    throw 'Start Docker Desktop in Linux containers mode.'
}

New-Item -ItemType Directory -Path $state -Force | Out-Null
if ($BackupArchive) {
    Copy-Item -LiteralPath $BackupArchive -Destination (Join-Path $state 'backup.tar.gz')
}

if (-not (Test-Path -LiteralPath $config)) {
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 32
    try {
        $generator.GetBytes($bytes)
    } finally {
        $generator.Dispose()
    }
    $secret = [System.BitConverter]::ToString($bytes).Replace('-', '')
    Set-Content -LiteralPath $config -Value "JWT_SECRET_KEY=$secret" -Encoding Ascii
}

$runner = New-Object System.Diagnostics.ProcessStartInfo
$runner.UseShellExecute = $false
$runner.Arguments = "--env-file `"$config`" -f `"$compose`" up -d --build"
$composeExe = Join-Path $dockerBin 'docker-compose.exe'
if (Test-Path -LiteralPath $composeExe -PathType Leaf) {
    $runner.FileName = $composeExe
} else {
    $runner.FileName = $docker
    $runner.Arguments = "compose $($runner.Arguments)"
}
$deployment = [System.Diagnostics.Process]::Start($runner)
$deployment.WaitForExit()
if ($deployment.ExitCode -ne 0) {
    throw 'Docker Compose failed. Check the rag-init service logs.'
}
Write-Output 'Open http://localhost:3000 (or your configured WEB_PORT).'
