# Real-ESRGAN (ncnn, any Vulkan graphics card) over a whole folder at once, so the model loads once.
import os, subprocess

def folder(source, target, model='realesrgan-x4plus-anime'):
    exe = os.environ['POR_UPSCALER']
    os.makedirs(target, exist_ok=True)
    subprocess.run([exe, '-i', os.path.abspath(source), '-o', os.path.abspath(target), '-n', model, '-s', '4', '-f', 'png',
                    '-t', '128', '-j', '1:1:1',  # small tiles: an 8 GB card crawls on large pictures otherwise
                    '-m', os.path.join(os.path.dirname(exe), 'models')], check=True, stderr=subprocess.DEVNULL)
