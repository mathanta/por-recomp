# Upscales the game's THP movies 2x. One .pak per movie: a signature of each
# original brightness plane, used to recognise the frame in game, and its HD
# brightness as a gray JPEG.
# usage: movies.py <game folder> <play folder> <work folder>
import glob, io, os, shutil, struct, subprocess, sys
import numpy as np
from PIL import Image
import upscale

game, play, work = sys.argv[1:4]
out = os.path.join(play, 'movies')
low, big = os.path.join(work, 'movie-in'), os.path.join(work, 'movie-out')
os.makedirs(out, exist_ok=True)
CHUNK = 300  # frames on disk at once

def signature(y):
    h, w = y.shape
    return bytes(int(y[j*h//12:(j+1)*h//12, i*w//16:(i+1)*w//16].mean() + .5) for j in range(12) for i in range(16))

for path in sorted(glob.glob(os.path.join(game, 'files', 'Movie', '*.thp'))):
    name = os.path.splitext(os.path.basename(path))[0]
    dst = os.path.join(out, name + '.pak')
    if os.path.exists(dst):
        continue
    w, h = map(int, subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries',
               'stream=width,height', '-of', 'csv=p=0', path]).decode().strip().split(','))
    print('movie', name, flush=True)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-map', '0:v', '-f', 'rawvideo', '-pix_fmt', 'yuvj420p', '-'],
                         stdout=subprocess.PIPE)
    size = w * h * 3 // 2
    sigs, pictures, done = [], [], False
    while not done:
        for d in (low, big):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d)
        count = 0
        while count < CHUNK:
            raw = p.stdout.read(size)
            if len(raw) < size:
                done = True
                break
            a = np.frombuffer(raw, np.uint8)
            y = a[:w*h].reshape(h, w)
            sigs.append(signature(y))
            uv = a[w*h:].reshape(2, h//2, w//2)
            u, v = (np.asarray(Image.fromarray(c).resize((w, h), Image.BILINEAR), np.float32) - 128 for c in uv)
            yf = y.astype(np.float32)
            rgb = np.dstack((yf + 1.402*v, yf - .344136*u - .714136*v, yf + 1.772*u)).clip(0, 255).astype(np.uint8)
            Image.fromarray(rgb, 'RGB').save(os.path.join(low, f'{count:05d}.png'), compress_level=1)
            count += 1
        if count:
            upscale.folder(low, big, 'realesr-animevideov3')
            for i in range(count):
                im = Image.open(os.path.join(big, f'{i:05d}.png')).convert('L').resize((w*2, h*2), Image.BOX)
                b = io.BytesIO()
                im.save(b, 'JPEG', quality=92)
                pictures.append(b.getvalue())
            print(name, len(pictures), 'frames', flush=True)
    if p.wait():
        sys.exit('ffmpeg failed on ' + name)
    with open(dst + '.part', 'wb') as f:
        f.write(struct.pack('<4sIII', b'PORM', len(pictures), w*2, h*2))
        at = 16 + len(pictures) * (192 + 12)
        for s, d in zip(sigs, pictures):
            f.write(s + struct.pack('<QI', at, len(d)))
            at += len(d)
        for d in pictures:
            f.write(d)
    os.rename(dst + '.part', dst)
for d in (low, big):
    shutil.rmtree(d, ignore_errors=True)
print('HD movies done')
