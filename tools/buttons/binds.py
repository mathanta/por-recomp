# Pieces for rebuilding button pictures when bindings change: every button as a glyph at each size
# the game uses, white word pictures to tint, and how washed out each icon sheet is. Read by por_bind.h.
import glob, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT + '/tools/buttons'); import padart
OTHER = {'xbox': {4: 'VIEW', 7: 'LS', 8: 'RS', 9: 'LB', 10: 'RB', 100: 'LT', 101: 'RT'},
         'ps': {4: 'CR', 7: 'L3', 8: 'R3', 9: 'L1', 10: 'R1', 100: 'L2', 101: 'R2'},
         'nintendo': {4: '\u2212', 7: 'LS', 8: 'RS', 9: 'L', 10: 'R', 100: 'ZL', 101: 'ZR'}}
def disc(style, b, size):
    if b < 4: return padart.face(style, 'ABXY'[b], size, size)
    if b == 6: return padart.start(style, size, size)
    im, d = padart.disc(); t = OTHER[style][b]; N = padart.N
    d.text((N//2, N//2), t, font=ImageFont.truetype(padart.F, int(N*(0.5 if len(t) < 3 else 0.24))), fill='white', anchor='mm')
    return im.resize((size, size), Image.LANCZOS)
def centred(art, w, h):
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0)); out.alpha_composite(art, ((w-art.width)//2, (h-art.height)//2)); return out
def wide(style, b, w, h):
    if b < 4 or b == 6: return centred(disc(style, b, h*7//8), w, h)
    return padart.bumper(OTHER[style][b], w, h, (0.04, 0.16, 0.96, 0.84))
def save(im, path): open(path, 'wb').write(im.convert('RGBA').tobytes())
for style in ('xbox', 'ps', 'nintendo'):
    out = os.environ['POR_OUT'] + f'/{style}/bind'; os.makedirs(out, exist_ok=True)
    for b in (0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 100, 101):
        save(disc(style, b, 192), f'{out}/d192_{b}'); save(disc(style, b, 128), f'{out}/d128_{b}')
        save(centred(disc(style, b, 88), 96, 96), f'{out}/c96_{b}')
        save(wide(style, b, 192, 96), f'{out}/w192_{b}'); save(wide(style, b, 384, 192), f'{out}/w384_{b}')
    sheets = sorted(glob.glob(os.environ['POR_RUN'] + '/guide/sheets/*.png'))
    cell = lambda f: np.asarray(Image.open(f).convert('RGBA').crop((672, 96, 768, 192)), np.float32)
    cells = [cell(f) for f in sheets]
    base = min(cells, key=lambda c: c[..., :3][c[..., 3] > 128].mean())
    with open(f'{out}/wash.txt', 'w') as w:
        for f, c in zip(sheets, cells):
            m = (base[..., 3] > 128) & (c[..., 3] > 128); b0 = base[..., :3][m]; v = c[..., :3][m]
            wash = float(np.clip(((v-b0)*(255-b0)).sum() / ((255-b0)**2).sum(), 0, 1))
            w.write(f'{os.path.basename(f)[:-4]}.png {wash:.4f}\n')
    print(style, len(sheets), 'sheets')
# Words as white pictures, the long A ones also stacked: the Nintendo set already is exactly that.
words = os.environ['POR_OUT'] + '/bind_words'; os.makedirs(words, exist_ok=True)
stacked = ('08b0201fa5ca8474', '7e2e55e322fb8684', '4bb13436993d72d9')
for f in glob.glob(os.environ['POR_OUT'] + '/nintendo/*_14.png'):
    h = os.path.basename(f).split('_')[2]; im = Image.open(f).convert('RGBA')
    if h not in stacked:
        im.save(f'{words}/{os.path.basename(f)}'); continue
    im.save(f'{words}/stacked_{os.path.basename(f)}')
    src = glob.glob(os.environ['POR_RUN'] + f'/labels/*_{h}_14.*')[0]
    a = np.asarray(Image.open(src).convert('RGBA'), np.float32); v = a[..., :3].max(2)
    lo, hi = np.percentile(v[a[..., 3] > 128], (5, 95)); v = np.clip((v-lo)/(hi-lo), 0, 1)*245
    Image.fromarray(np.dstack([v, v, v, a[..., 3]]).astype(np.uint8), 'RGBA').save(f'{words}/{os.path.basename(f)}')
