# Makes the Xbox, PlayStation, Nintendo and keyboard button pictures.
# usage: buttons.py <game folder> <play folder> <work folder>   (run hd.py first)
import glob, os, shutil, subprocess, sys
import numpy as np
from PIL import Image

game, play, work = (os.path.abspath(p) for p in sys.argv[1:4])
tools = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'buttons')
hd = os.path.join(play, 'textures', 'hd')
run, out = os.path.join(work, 'run'), os.path.join(play, 'pad')
labels, sheets = os.path.join(run, 'labels'), os.path.join(run, 'guide', 'sheets')
for d in (labels, sheets, out):
    os.makedirs(d, exist_ok=True)

sys.path.insert(0, tools)
words = open(os.path.join(tools, 'labels.py'), encoding='utf-8').read()
for h in set(__import__('re').findall(r"'([0-9a-f]{16})'", words)):
    found = glob.glob(os.path.join(hd, f'*_{h}_14.png'))
    if not found:
        sys.exit(f'button word {h} was not found among the HD textures')
    shutil.copy(found[0], labels)

# The icon sheet, and the washed-toward-white copies the game shows while it flashes.
washes = [line.split() for line in open(os.path.join(tools, 'sheets.txt'))]
key = '_'.join(washes[0][0].split('_')[:3])
base = glob.glob(os.path.join(hd, key + '_*.png'))
if not base:
    sys.exit('the icon sheet was not found among the HD textures')
art = np.array(Image.open(base[0]).convert('RGBA'), np.float32)
for name, wash in washes:
    a = art.copy()
    a[..., :3] += (255 - a[..., :3]) * float(wash)
    Image.fromarray(a.astype(np.uint8), 'RGBA').save(os.path.join(sheets, name + '.png'), compress_level=1)

env = dict(os.environ, POR_GAME=game, POR_OUT=out, POR_RUN=run, PYTHONUTF8='1')
def step(*args):
    subprocess.run([sys.executable, os.path.join(tools, args[0]), *args[1:]], env=env, check=True)
for style in ('xbox', 'ps', 'nintendo', 'keyboard'):
    step('make.py', style)
    step('sheet.py', sheets, os.path.join(out, style), style)
step('labels.py')
step('binds.py')
shutil.rmtree(run)
print('button pictures done')
