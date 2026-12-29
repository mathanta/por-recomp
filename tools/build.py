#!/usr/bin/env python3
"""Builds the PC port on Linux from your own copy of the game. setup.sh runs this for you.
usage: build.py <disc file>   (the Linux version of build.ps1; keep the two in step)"""
import hashlib, os, pathlib, re, shutil, subprocess, sys, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'out'
STEPS = 13
step_number = 0


def step(name):
    global step_number
    step_number += 1
    print(f'STEP {step_number}/{STEPS}: {name}', flush=True)


def run(*command, cwd=ROOT, env=None):
    print('+', ' '.join(map(str, command)), flush=True)
    subprocess.run([str(c) for c in command], cwd=cwd, env=env, check=True)


def get_source(folder, url, commit, patch):
    done = folder / '.por-patched'
    want = hashlib.sha256(patch.read_bytes()).hexdigest()
    if done.exists() and done.read_text() == want:
        return
    if not (folder / '.git').exists():
        run('git', 'clone', url, folder)
    run('git', '-C', folder, 'reset', '--hard', commit)
    run('git', '-C', folder, 'clean', '-fdq', '-e', 'build', '-e', 'third_party')
    run('git', '-C', folder, 'apply', '--whitespace=nowarn', patch)
    done.write_text(want)


def get_checked(url, path, sha256):
    """Download a file once, and refuse it unless it is exactly the expected one."""
    if path.exists():
        return
    temp = path.with_name(path.name + '.tmp')
    urllib.request.urlretrieve(url, temp)
    if hashlib.sha256(temp.read_bytes()).hexdigest() != sha256:
        sys.exit(f'ERROR: The download from {url} does not match the expected file.')
    temp.rename(path)


def unzip(archive, folder):
    if not folder.exists():
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder)


def art_tools():
    """The upscaler, the button lettering font and a private Python with the libraries the art steps use."""
    get_checked('https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip',
                OUT / 'upscaler.zip', 'e5aa6eb131234b87c0c51f82b89390f5e3e642b7b70f2b9bbe95b6a285a40c96')
    unzip(OUT / 'upscaler.zip', OUT / 'upscaler')
    upscaler = OUT / 'upscaler' / 'realesrgan-ncnn-vulkan'
    upscaler.chmod(0o755)
    get_checked('https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.zip',
                OUT / 'fonts.zip', '7576310b219e04159d35ff61dd4a4ec4cdba4f35c00e002a136f00e96a908b0a')
    unzip(OUT / 'fonts.zip', OUT / 'fonts')
    python = OUT / 'venv' / 'bin' / 'python'
    if not python.exists():
        run(sys.executable, '-m', 'venv', OUT / 'venv')
    run(python, '-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', 'numpy', 'pillow', 'scipy')
    env = dict(os.environ, POR_UPSCALER=str(upscaler), PYTHONDONTWRITEBYTECODE='1',
               POR_FONT=str(OUT / 'fonts' / 'dejavu-fonts-ttf-2.37' / 'ttf' / 'DejaVuSans-Bold.ttf'))
    return python, env


def find_compiler():
    """(gcc, g++) of version 14 or newer. GCC 13 crashes on the largest translated files."""
    for suffix in ('-16', '-15', '-14', ''):
        gcc, gpp = shutil.which('gcc' + suffix), shutil.which('g++' + suffix)
        if gcc and gpp and int(subprocess.run([gpp, '-dumpversion'], capture_output=True, text=True).stdout.split('.')[0]) >= 14:
            return gcc, gpp


def function_list(dtk):
    (OUT / 'config.yml').write_text('object: ../game/sys/main.dol\nsymbols: symbols.txt\nsplits: splits.txt\n')
    (OUT / 'symbols.txt').write_text('')
    (OUT / 'splits.txt').write_text('')
    run(dtk, 'dol', 'split', 'config.yml', 'split', cwd=OUT)
    names = {}
    for line in (ROOT / 'aurora_port' / 'names.txt').read_text().splitlines():
        m = re.match(r'([0-9A-Fa-f]{8})\s+(\S+)', line)
        if m:
            names[m[1].upper()] = m[2]
    rows = ['Name,Location,Size']
    for line in (OUT / 'symbols.txt').read_text().splitlines():
        m = re.match(r'(\S+) = \.\w+:0x([0-9A-Fa-f]+); // type:function size:0x([0-9A-Fa-f]+)', line)
        if m:
            address = m[2].upper()
            rows.append(f'"{names.get(address, m[1])}",{address},{int(m[3], 16)}')
    (ROOT / 'symbols.csv').write_text('\n'.join(rows) + '\n')


def translate():
    shutil.rmtree(ROOT / 'export-aurora', ignore_errors=True)
    run(ROOT / 'NWiiRecomp' / 'build' / 'nWiiRecomp' / 'nwiirecomp', 'config/recomp.toml',
        env=dict(os.environ, POR_AURORA='1'))  # keep the game's own graphics code
    # Drop two debugging lines the translator writes, and hook in the port menu's sounds.
    hook = (ROOT / 'tools' / 'menu_sound_hook.cpp').read_text().replace('\r\n', '\n')
    marker = '    // 0x80014DD8: 48089945'
    hooked = False
    for path in (ROOT / 'export-aurora').glob('output_*.cpp'):
        text = path.read_text()
        text = re.sub(r'(?m)^[ \t]*(\+\+ctx\.inst_count;|if \(\(ctx\.inst_count % 10000000\) == 0\).*)\n', '', text)
        if marker in text:
            text = text.replace(marker, hook + marker)
            include = '#include "runtime/config.h"'
            text = text.replace(include, include + '\nextern "C" int por_sound_next(int* volume);\n'
                                'extern "C" void por_sound_done(int id, int handle);', 1)
            hooked = True
        path.write_text(text)
    if not hooked:
        sys.exit('ERROR: Could not add the menu sounds to the translated game.')


def cmake_build(source, build, *targets):
    run('cmake', '-S', source, '-B', build, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_POLICY_VERSION_MINIMUM=3.5')
    run('ninja', '-C', build, *targets)


def compile_game(jobs):
    """GCC sometimes crashes on the large translated files when several compile at once. Trying
    again keeps everything already compiled, so retry with fewer jobs, ending with one."""
    attempts = [jobs, max(1, jobs // 2), 1, 1]
    for number, count in enumerate(attempts, 1):
        try:
            return cmake_build('aurora_port', 'build', f'-j{count}')
        except subprocess.CalledProcessError:
            if number == len(attempts):
                raise
            print('The compiler stopped. Trying again where it left off.', flush=True)


def main():
    disc = pathlib.Path(sys.argv[1]).resolve()
    OUT.mkdir(exist_ok=True)

    step('Checking tools')
    compiler = find_compiler()
    if not compiler:
        sys.exit('ERROR: GCC 14 or newer was not found.')
    os.environ.update(CC=compiler[0], CXX=compiler[1])
    for tool in ('git', 'cmake', 'ninja'):
        if not shutil.which(tool):
            sys.exit(f'ERROR: {tool} was not found.')
    dtk = OUT / 'dtk'
    get_checked('https://github.com/encounter/decomp-toolkit/releases/download/v1.9.1/dtk-linux-x86_64', dtk,
                'a8e4114589f206f5aec3ef4ae312ced3577357f8d7fb76b9eb0678694fd87d38')
    dtk.chmod(0o755)
    python, env = art_tools()

    step('Reading your disc')
    dol = ROOT / 'game' / 'sys' / 'main.dol'
    if not dol.exists():
        run(dtk, 'disc', 'extract', disc, 'game')
    if hashlib.sha1(dol.read_bytes()).hexdigest() != '9d00d7d407750b82cb1cfccc56f8aa8a89cc8851':
        shutil.rmtree(ROOT / 'game')
        sys.exit('ERROR: This is not the supported disc: Fire Emblem: Path of Radiance, USA (GFEE01).')

    # A finished game is not compiled again unless the port's own files change.
    sources = sorted(p for d in ('aurora_port', 'patches', 'config') for p in (ROOT / d).rglob('*') if p.is_file())
    stamp = ''.join(hashlib.sha256(p.read_bytes()).hexdigest() for p in sources)
    built, game = OUT / 'built.txt', ROOT / 'play' / 'PathOfRadiance'
    global step_number
    if game.exists() and built.exists() and built.read_text() == stamp:
        print('The game is already compiled.')
        step_number = 8
    else:
        step('Downloading the open source parts')
        get_source(ROOT / 'NWiiRecomp', 'https://github.com/BlackLineInteractive/NWiiRecomp', '595f176', ROOT / 'patches' / 'nwiirecomp.patch')
        get_source(ROOT / 'aurora.A1tW', 'https://github.com/encounter/aurora', 'f77492f', ROOT / 'patches' / 'aurora.patch')
        step('Building the translator')
        cmake_build('NWiiRecomp', 'NWiiRecomp/build', 'nwiirecomp')
        step('Finding the game functions')
        function_list(dtk)
        step('Translating the game')
        translate()
        step('Compiling the PC version (this is the long one)')
        # The translated files need a lot of memory: one compile job for every 2 GB.
        memory = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
        compile_game(max(1, min(os.cpu_count(), memory // (3 << 30))))
        step('Putting the game together')
        (ROOT / 'play').mkdir(exist_ok=True)
        shutil.copy2(ROOT / 'build' / 'PathOfRadiance', game)
        shutil.copy2(ROOT / 'config' / 'config.toml', ROOT / 'play')
        built.write_text(stamp)

    for script, title in (('hd.py', 'Making HD textures from your disc (long)'), ('faces.py', 'Making HD portraits'),
                          ('buttons.py', 'Drawing the controller buttons'), ('menu_art.py', 'Making the port menu')):
        step(title)
        work = [] if script == 'menu_art.py' else ['out/work']
        run(python, f'tools/assets/{script}', 'game', 'play', *work, env=env)
    print('DONE', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (subprocess.CalledProcessError, OSError) as e:
        sys.exit(f'ERROR: {e}')
