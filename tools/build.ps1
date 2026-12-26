# Builds the PC port from your own copy of the game. setup.cmd runs this for you.
param([Parameter(Mandatory = $true)][string]$Disc)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Steps = 13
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

# Download a file once, and refuse it unless it is exactly the expected one.
function Get-Checked($url, $path, $hash) {
    if (Test-Path $path) { return }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest -UseBasicParsing -OutFile "$path.tmp" $url
    if ((Get-FileHash "$path.tmp").Hash -ne $hash) { throw "The download from $url does not match the expected file." }
    Move-Item "$path.tmp" $path
}

# The upscaler, the button lettering font and a private Python with the libraries the art steps use.
function Get-ArtTools {
    $upscaler = Join-Path $Root 'out\upscaler'
    Get-Checked 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip' "$upscaler.zip" 'ABC02804E17982A3BE33675E4D471E91EA374E65B70167ABC09E31ACB412802D'
    if (-not (Test-Path $upscaler)) { Expand-Archive "$upscaler.zip" $upscaler }
    $fonts = Join-Path $Root 'out\fonts'
    Get-Checked 'https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.zip' "$fonts.zip" '7576310B219E04159D35FF61DD4A4EC4CDBA4F35C00E002A136F00E96A908B0A'
    if (-not (Test-Path $fonts)) { Expand-Archive "$fonts.zip" $fonts }
    $python = Join-Path $Root 'out\venv\Scripts\python.exe'
    if (-not (Test-Path $python)) { Run py @('-3', '-m', 'venv', 'out\venv') }
    Run $python @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', 'numpy', 'pillow', 'scipy')
    foreach ($tool in 'ffmpeg', 'ffprobe') {
        if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool was not found." }
    }
    $env:POR_UPSCALER = Join-Path $upscaler 'realesrgan-ncnn-vulkan.exe'
    $env:POR_FONT = Join-Path $fonts 'dejavu-fonts-ttf-2.37\ttf\DejaVuSans-Bold.ttf'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    return $python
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
    New-Item -ItemType Directory -Force (Join-Path $Root 'out') | Out-Null
    $dtk = Join-Path $Root 'out\dtk.exe'
    Get-Checked 'https://github.com/encounter/decomp-toolkit/releases/download/v1.9.1/dtk-windows-x86_64.exe' $dtk '1782C628BBD13DC4ECD831AB33D96D5C818E7331942A89A7D344BFD148C78F6A'
    $output = @(Get-ArtTools)
    $python = $output[-1]

    Step 'Reading your disc'
    $dol = Join-Path $Root 'game\sys\main.dol'
    if (-not (Test-Path $dol)) { Run $dtk @('disc', 'extract', $Disc, 'game') }
    if ((Get-FileHash $dol -Algorithm SHA1).Hash -ne '9D00D7D407750B82CB1CFCCC56F8AA8A89CC8851') {
        Remove-Item -Recurse -Force (Join-Path $Root 'game')
        throw 'This is not the supported disc: Fire Emblem: Path of Radiance, USA (GFEE01).'
    }

    # A finished game is not compiled again unless the port's own files change (handy if a later step fails).
    $sources = Get-ChildItem aurora_port, patches, config -Recurse -File | Sort-Object FullName
    $stamp = ($sources | ForEach-Object { (Get-FileHash $_.FullName).Hash }) -join ''
    $built = Join-Path $Root 'out\built.txt'
    if ((Test-Path 'play\PathOfRadiance.exe') -and (Test-Path $built) -and ((Get-Content $built) -eq $stamp)) {
        Write-Output 'The game is already compiled.'
        $script:Step = 8
    }
    else {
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
        Set-Content $built $stamp
    }

    foreach ($art in @(
        @('hd.py', 'Making HD textures from your disc (long)'),
        @('faces.py', 'Making HD portraits'),
        @('buttons.py', 'Drawing the controller buttons'),
        @('menu_art.py', 'Making the port menu'),
        @('movies.py', 'Making HD movies (the longest step)'))) {
        Step $art[1]
        $arguments = @("tools\assets\$($art[0])", 'game', 'play')
        if ($art[0] -ne 'menu_art.py') { $arguments += 'out\work' }
        Run $python $arguments
    }

    Write-Output 'DONE'
}
catch {
    Write-Output "ERROR: $($_.Exception.Message)"
    exit 1
}
