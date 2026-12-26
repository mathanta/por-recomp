# Builds the PC port from your own copy of the game. setup.cmd runs this for you.
param([Parameter(Mandatory = $true)][string]$Disc)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Steps = 9
$script:Step = 0

function Step($name) { $script:Step++; Write-Output "STEP $($script:Step)/${Steps}: $name" }

# Run a program and stop if it fails. Its messages on stderr are not failures by themselves.
function Run([string]$exe, [string[]]$arguments) {
    $ErrorActionPreference = 'Continue'
    & $exe @arguments 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { throw "$exe failed (exit code $LASTEXITCODE)" }
}

function Get-Source($dir, $url, $commit, $patch) {
    $done = Join-Path $dir '.por-patched'
    $want = (Get-FileHash $patch).Hash
    if ((Test-Path $done) -and ((Get-Content $done) -eq $want)) { return }
    if (-not (Test-Path (Join-Path $dir '.git'))) { Run git @('clone', '-c', 'core.autocrlf=false', $url, $dir) }
    Run git @('-C', $dir, 'reset', '--hard', $commit)
    Run git @('-C', $dir, 'clean', '-fdq', '-e', 'build', '-e', 'third_party')
    Run git @('-C', $dir, 'apply', '--whitespace=nowarn', $patch)
    Set-Content $done $want
}

# Put the Visual Studio compiler, CMake and Ninja on the path.
function Enter-Compiler {
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (-not (Test-Path $vswhere)) { throw 'Visual Studio Build Tools are not installed.' }
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $vs) { throw 'The C++ part of Visual Studio Build Tools is not installed.' }
    cmd /c "`"$vs\VC\Auxiliary\Build\vcvars64.bat`" >nul && set" | ForEach-Object {
        $name, $value = $_ -split '=', 2
        if ($value) { Set-Item -Path "env:$name" -Value $value }
    }
    foreach ($tool in 'git', 'cmake', 'ninja') {
        if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool was not found." }
    }
}

try {
    $Disc = (Resolve-Path -LiteralPath $Disc).Path
    Set-Location -LiteralPath $Root

    Step 'Checking tools'
    Enter-Compiler
    $dtk = Join-Path $Root 'out\dtk.exe'
    if (-not (Test-Path $dtk)) {
        New-Item -ItemType Directory -Force (Join-Path $Root 'out') | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -UseBasicParsing -OutFile "$dtk.tmp" 'https://github.com/encounter/decomp-toolkit/releases/download/v1.9.1/dtk-windows-x86_64.exe'
        if ((Get-FileHash "$dtk.tmp").Hash -ne '1782C628BBD13DC4ECD831AB33D96D5C818E7331942A89A7D344BFD148C78F6A') { throw 'The downloaded disc tool does not match the expected file.' }
        Move-Item "$dtk.tmp" $dtk
    }

    Step 'Reading your disc'
    $dol = Join-Path $Root 'game\sys\main.dol'
    if (-not (Test-Path $dol)) { Run $dtk @('disc', 'extract', $Disc, 'game') }
    if ((Get-FileHash $dol -Algorithm SHA1).Hash -ne '9D00D7D407750B82CB1CFCCC56F8AA8A89CC8851') {
        Remove-Item -Recurse -Force (Join-Path $Root 'game')
        throw 'This is not the supported disc: Fire Emblem: Path of Radiance, USA (GFEE01).'
    }

    Step 'Downloading the open source parts'
    Get-Source (Join-Path $Root 'NWiiRecomp') 'https://github.com/BlackLineInteractive/NWiiRecomp' '595f176' (Join-Path $Root 'patches\nwiirecomp.patch')
    Get-Source (Join-Path $Root 'aurora.A1tW') 'https://github.com/encounter/aurora' 'f77492f' (Join-Path $Root 'patches\aurora.patch')

    Step 'Building the translator'
    Run cmake @('-S', 'NWiiRecomp', '-B', 'NWiiRecomp/build', '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_POLICY_VERSION_MINIMUM=3.5')
    Run ninja @('-C', 'NWiiRecomp/build', 'nwiirecomp')

    Step 'Finding the game functions'
    Set-Content out\config.yml "object: ../game/sys/main.dol`nsymbols: symbols.txt`nsplits: splits.txt"
    Set-Content out\symbols.txt $null
    Set-Content out\splits.txt $null
    Push-Location out
    Run $dtk @('dol', 'split', 'config.yml', 'split')
    Pop-Location
    $names = @{}
    foreach ($line in Get-Content aurora_port\names.txt) {
        if ($line -match '^([0-9A-Fa-f]{8})\s+(\S+)') { $names[$Matches[1].ToUpper()] = $Matches[2] }
    }
    $rows = New-Object Collections.Generic.List[string]
    $rows.Add('Name,Location,Size')
    foreach ($line in Get-Content out\symbols.txt) {
        if ($line -match '^(\S+) = \.\w+:0x([0-9A-Fa-f]+); // type:function size:0x([0-9A-Fa-f]+)') {
            $address = $Matches[2].ToUpper()
            $name = if ($names[$address]) { $names[$address] } else { $Matches[1] }
            $rows.Add(('"{0}",{1},{2}' -f $name, $address, [Convert]::ToInt32($Matches[3], 16)))
        }
    }
    [IO.File]::WriteAllLines((Join-Path $Root 'symbols.csv'), $rows)

    Step 'Translating the game'
    if (Test-Path export-aurora) { Remove-Item -Recurse -Force export-aurora }
    $env:POR_AURORA = '1'   # keep the game's own graphics code
    Run '.\NWiiRecomp\build\nWiiRecomp\nwiirecomp.exe' @('config/recomp.toml')
    # Drop two debugging lines the translator writes, and hook in the port menu's sounds.
    $hook = [IO.File]::ReadAllText((Join-Path $Root 'tools\menu_sound_hook.cpp'))
    $marker = '    // 0x80014DD8: 48089945'
    $hooked = $false
    foreach ($file in Get-ChildItem export-aurora\output_*.cpp) {
        $text = [IO.File]::ReadAllText($file.FullName)
        $text = [regex]::Replace($text, '(?m)^[ \t]*(\+\+ctx\.inst_count;|if \(\(ctx\.inst_count % 10000000\) == 0\).*)\r?\n', '')
        if ($text.Contains($marker)) {
            $text = $text.Replace($marker, $hook + $marker)
            $text = ([regex]'#include "runtime/config.h"').Replace($text, "`$0`nextern `"C`" int por_sound_next(int* volume);`nextern `"C`" void por_sound_done(int id, int handle);", 1)
            $hooked = $true
        }
        [IO.File]::WriteAllText($file.FullName, $text)
    }
    if (-not $hooked) { throw 'Could not add the menu sounds to the translated game.' }

    Step 'Compiling the PC version (this is the long one)'
    Run cmake @('-S', 'aurora_port', '-B', 'build', '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_POLICY_VERSION_MINIMUM=3.5')
    Run ninja @('-C', 'build')

    Step 'Putting the game together'
    New-Item -ItemType Directory -Force play | Out-Null
    Copy-Item build\PathOfRadiance.exe play -Force
    Get-ChildItem build -Recurse -Filter *.dll | Copy-Item -Destination play -Force
    Copy-Item config\config.toml play -Force

    Step 'Making the port menu from your disc'
    $python = Join-Path $Root 'out\venv\Scripts\python.exe'
    if (-not (Test-Path $python)) {
        Run py @('-3', '-m', 'venv', 'out\venv')
        Run $python @('-m', 'pip', 'install', '--disable-pip-version-check', 'numpy', 'pillow')
    }
    $env:PYTHONDONTWRITEBYTECODE = '1'
    Run $python @('tools\assets\menu_art.py', 'game', 'play')

    Write-Output 'DONE'
}
catch {
    Write-Output "ERROR: $($_.Exception.Message)"
    exit 1
}
