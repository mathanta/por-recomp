# Makes HD versions of the disc's own textures (portraits are done by faces.py).
# usage: hd.py <game folder> <play folder> <work folder>
import os, shutil, sys
import numpy as np
from PIL import Image
from disc import textures, decode
import upscale

files, play, work = os.path.join(sys.argv[1], 'files'), sys.argv[2], sys.argv[3]
out, low, big = os.path.join(play, 'textures', 'hd'), os.path.join(work, 'hd-in'), os.path.join(work, 'hd-out')
for d in (out, low, big):
    os.makedirs(d, exist_ok=True)
PAD = 8

def spread(rgb, alpha):
    """See-through pixels take their neighbours' color, so none of it bleeds into the edges."""
    known, fill = alpha > 0, rgb.astype(np.float32) * (alpha > 0)[..., None]
    for _ in range(8):
        total, count = np.zeros_like(fill), np.zeros(known.shape, np.float32)
        pf, pk = np.pad(fill * known[..., None], ((1, 1), (1, 1), (0, 0))), np.pad(known, 1).astype(np.float32)
        for dy in range(3):
            for dx in range(3):
                total += pf[dy:dy + known.shape[0], dx:dx + known.shape[1]]
                count += pk[dy:dy + known.shape[0], dx:dx + known.shape[1]]
        new = ~known & (count > 0)
        fill[new] = total[new] / count[new][:, None]
        known = known | new
    return fill.astype(np.uint8)

todo, seen = [], set()
# The guide's button pictures. The disc holds copies of them in other files too, and an HD
# copy of any would be drawn instead of the controller's button.
buttons = {raw for rel, i, name, raw, *_ in textures(files) if rel == 'window/ctrlinfo.cms' and i in (4, 5, 6)}
for rel, i, name, raw, w, h, fmt, pal in textures(files):
    if name in seen or min(w, h) < 8 or raw in buttons:  # buttons.py draws these
        continue
    if rel.startswith('Face/') and (w, h) != (64, 64):  # faces.py does the big ones; the small ones are done here
        continue
    seen.add(name)
    if os.path.exists(os.path.join(out, name + '.png')):
        continue
    px = decode(raw, w, h, fmt, pal)
    if px[..., 3].max() == 0:
        continue
    finished = os.path.join(big, name + '.png')
    if os.path.exists(finished):  # upscaled by an earlier run that stopped part way
        try:
            Image.open(finished).load()
            todo.append((name, px))
            continue
        except OSError:
            os.remove(finished)
    color = spread(px[..., :3], px[..., 3])
    Image.fromarray(np.pad(color, ((PAD, PAD), (PAD, PAD), (0, 0)), 'edge'), 'RGB').save(os.path.join(low, name + '.png'))
    todo.append((name, px))

print(f'upscaling {len(todo)} textures', flush=True)
if todo:
    upscale.folder(low, big)
for name, px in todo:
    h, w = px.shape[:2]
    o = Image.open(os.path.join(big, name + '.png')).convert('RGB').crop((PAD * 4, PAD * 4, (PAD + w) * 4, (PAD + h) * 4))
    s = 2 if max(w, h) >= 512 else 4
    if s == 2:
        o = o.resize((w * 2, h * 2), Image.BOX)
    res = np.dstack([np.array(o), np.array(Image.fromarray(px[..., 3]).resize(o.size, Image.BILINEAR))])
    black = np.array(Image.fromarray((px[..., :3].max(2) == 0).astype(np.uint8) * 255).resize(o.size, Image.BILINEAR))
    res[..., :3][black > 252] = 0
    Image.fromarray(res.astype(np.uint8), 'RGBA').save(os.path.join(out, name + '.png'))
shutil.rmtree(low)
shutil.rmtree(big)
print('HD textures done')
