param(
    [int]$Port = 8768,
    [string]$ModelEnv = '',
    [string]$Name = 'corsi-werewolf-arena',
    [string]$Image = 'corsi-werewolf-three-backends:local'
)
$ErrorActionPreference = 'Stop'
$platform = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$repo = $platform
$output = Join-Path $repo ('logs/werewolf-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $output -Force | Out-Null
$dockerArgs = @('run', '-d', '--init', '--name', $Name, '--cpus', '2', '--memory', '4g',
    '--publish', "127.0.0.1:${Port}:${Port}",
    '--mount', "type=bind,source=$platform,target=/platform,readonly",
    '--mount', "type=bind,source=$output,target=/out",
    '--env', 'PYTHONPATH=/platform/src:/platform', '--workdir', '/platform')
if ($ModelEnv) {
    if (-not (Test-Path -LiteralPath $ModelEnv -PathType Leaf)) {
        throw 'ModelEnv must point to an existing model configuration file, not a directory.'
    }
    $modelFile = (Resolve-Path -LiteralPath $ModelEnv).Path
    $dockerArgs += @('--mount', "type=bind,source=$modelFile,target=/model.env,readonly", '--env', 'CORSI_MODEL_ENV=/model.env')
}
$dockerArgs += @('--entrypoint', '/opt/corsi-env/bin/python', $Image, '-m', 'examples.werewolf_arena.cli',
    'serve', '--host', '0.0.0.0', '--port', "$Port", '--output', '/out')
& docker @dockerArgs
if ($LASTEXITCODE -ne 0) { throw 'Docker startup failed; inspect the error above.' }
Write-Host "Werewolf Arena: http://127.0.0.1:$Port"
Write-Host "Records: $output"

