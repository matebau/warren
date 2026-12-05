$ErrorActionPreference = 'Stop'
$buildEnvironment = @{}
foreach ($name in @('Path', 'PYTHONUTF8', 'PYTHONIOENCODING', 'FLUTTER_WINDOWS')) {
    $buildEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
Push-Location -LiteralPath $PSScriptRoot
try {
    $scripts = (Resolve-Path -LiteralPath '.venv/Scripts').Path
    $env:PYTHONUTF8 = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    $env:FLUTTER_WINDOWS = 'false'
    $env:Path = "$scripts;$env:Path"

    $version = & (Join-Path $scripts 'python.exe') -B -c 'from pathlib import Path; import tomllib; print(tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]["version"])'
    if ($LASTEXITCODE -ne 0) { throw 'Could not read the app version.' }

    & (Join-Path $scripts 'flet.exe') build apk --arch arm64-v8a --python-version 3.13 --yes --no-rich-output --skip-flutter-doctor
    if ($LASTEXITCODE -ne 0) { throw 'The Android build failed.' }

    $archive = New-Item -ItemType Directory -Path 'apk-releases' -Force
    $timestamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
    $destination = Join-Path $archive.FullName "warren-receipts-$version-$timestamp.apk"
    $source = (Resolve-Path -LiteralPath 'build/apk/warren-receipts.apk').Path
    [IO.File]::Copy($source, "$destination.tmp")
    [IO.File]::Move("$destination.tmp", $destination)
    Write-Output $destination
} finally {
    Pop-Location
    foreach ($name in $buildEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $buildEnvironment[$name], 'Process')
    }
}
