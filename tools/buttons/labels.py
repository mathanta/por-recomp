# The guide's words take the color of their button, as on the GameCube. Source: the HD pack's copies (run/labels).
import glob, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import padart
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# which button each word belongs to (Help is not known yet, so it keeps the game's cream)
WORDS = {'A': ['4bb13436993d72d9', 'daf856f822b735cf', '08b0201fa5ca8474', '7e2e55e322fb8684', '1ccda3c159fa5f4d', '97c572aa96ee4de8'],
         'B': ['005fb30e298422ec', '553a73971a3fa5e8', '93ed8339cbce434f'],
         'X': ['9ed29ab780265b2c', '23a8f13003ed1982'], 'Y': ['d6efa675a6834e36']}
PS = {'A': (130, 170, 255), 'B': (255, 110, 110), 'X': (240, 150, 210), 'Y': (80, 220, 180)}
COLORS = {'xbox': {k: padart.XBOX[k] for k in 'XY'}, 'ps': PS,   # Xbox A and B are already green and red
          'nintendo': {k: (245, 245, 245) for k in 'ABXY'},
          'keyboard': {k: (245, 245, 245) for k in 'ABXY'}}
for style, colors in COLORS.items():
    n = 0
    for letter, color in colors.items():
        for h in WORDS[letter]:
            f, = glob.glob(f"{os.environ['POR_RUN']}/labels/*_{h}_14.*")
            a = np.asarray(Image.open(f).convert('RGBA'), np.float32)
            v = a[..., :3].max(2)
            lo, hi = np.percentile(v[a[..., 3] > 128], (5, 95))  # outline to near black, as on the grey words
            v = np.clip((v - lo) / (hi - lo), 0, 1)
            out = np.dstack([v[..., None] * np.array(color, np.float32), a[..., 3]])
            Image.fromarray(out.astype(np.uint8), 'RGBA').save(f"{os.environ['POR_OUT']}/{style}/{os.path.basename(f)[:-4]}.png"); n += 1
    print(style, n, 'words')

# Nintendo's long A words go on two lines beside the button: the words cut apart and stacked, never resized.
for h, wide in (('08b0201fa5ca8474', 72), ('7e2e55e322fb8684', 88), ('4bb13436993d72d9', 72)):
    f, = glob.glob(f"{os.environ['POR_OUT']}/nintendo/*_{h}_14.png")
    im = Image.open(f).convert('RGBA'); k = im.width // wide
    ink = np.asarray(im)[..., 3] > 60
    cols = np.flatnonzero(ink.any(0)); gaps = np.flatnonzero(np.diff(cols) > 1)
    assert len(gaps), h
    middle = max(gaps, key=lambda g: cols[g + 1] - cols[g] - abs((cols[g] + cols[g + 1]) / 2 - (cols[0] + cols[-1]) / 2) / 10)
    out = Image.new('RGBA', (48 * k, 32 * k), (0, 0, 0, 0))
    for row, (x0, x1) in enumerate(((cols[0], cols[middle] + 1), (cols[middle + 1], cols[-1] + 1))):
        word = im.crop((int(x0), 0, int(x1), im.height)); word = word.crop((0, word.getbbox()[1], word.width, word.getbbox()[3]))
        assert word.width <= out.width, (h, word.width)
        out.alpha_composite(word, (0, row * 16 * k + max(0, (16 * k - word.height) // 2)))
    out.save(f)
    print('stacked', h, k)
