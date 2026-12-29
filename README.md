<p align="center"><img src="docs/banner.svg" alt="por-recomp, native PC port" width="100%"></p>

<p align="center">A native Windows build of <b>Fire Emblem: Path of Radiance</b>, made on your PC from <b>your own disc</b>.<br>
No emulator to configure, and no game files in this repository.</p>

> **Work in progress.** The game itself builds and runs from this setup. The newer steps that make the
> HD art, button pictures and menu art are still being tested on Windows. See [Status](#status).

## Features

- **Widescreen**, fullscreen and resolutions up to 4K
- **Port menu** (F1) styled after the game's own menus: display, graphics, sound and controls
- **Controller button pictures** for Xbox, PlayStation, Nintendo and keyboard, picked automatically
- **Button remapping** and hold-to-fast-forward
- Anti-aliasing and optional screen effects (brightness, color, sharpen, glow, scanlines, color assist)
- **HD textures and portraits**, upscaled automatically from your disc
- **HD movies**, upscaled on your graphics card while they play

The HD art is made by an AI upscaler ([Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)).
It is not hand-drawn and it is not a texture pack, so expect some softness or odd edges in places.

## What you need

- 64-bit Windows 10 or 11, or 64-bit Linux (see below)
- A disc image of the **USA** release (`GFEE01`) that you made from your own copy: `.iso`, `.rvz`, `.ciso` or `.gcm`
- A graphics card with Vulkan support
- About 30 GB of free space and an internet connection

## Install on Windows

1. Download this repository (**Code > Download ZIP**) and unzip it to a short path such as `C:\por`.
2. Double-click `setup.cmd`.
3. Pick your disc image.
4. Press **Install** if any build tools are missing (Git, Python, Visual Studio C++ Build Tools).
5. Press **Build**, then **Play**.

The first build is long, likely **a few hours**: the game's code is translated and compiled on your PC,
then the HD art is upscaled. Later launches start right away.

## Install on Linux

1. Download and unzip this repository.
2. In that folder, run `./setup.sh` (or `sh setup.sh`). If it says Tk is missing, install the package it names.
3. Press **Install** if build tools are missing. **GCC 14 or newer** is required.
4. Pick your disc image, press **Build**, then **Play**.

Linux support is new. The build was tested from a clean Ubuntu 24.04 system, and the game was run through its opening movie.

## Status

| Part | State |
| --- | --- |
| Translate and compile the game | Tested on Windows |
| Setup window, **Install** button | Not yet tested |
| HD textures and portraits | Being tested |
| HD movies | Being tested: may drop frames as a movie starts |
| Button pictures, port menu art | Being tested |

## How it works

The game's PowerPC code is translated to C++ with [NWiiRecomp](https://github.com/BlackLineInteractive/NWiiRecomp)
and compiled for your PC. Graphics go through [Aurora](https://github.com/encounter/aurora).
The changes to both are in [`patches/`](patches), and the port's own code is in [`aurora_port/`](aurora_port).

## Credits and license

Built on NWiiRecomp by Volodymyr Vovchok (BlackLine Interactive) and Aurora by Luke Street.
Setup also downloads [decomp-toolkit](https://github.com/encounter/decomp-toolkit), Real-ESRGAN and the DejaVu fonts.

**Non-commercial use only.** See [`NOTICE`](NOTICE).

Not affiliated with or endorsed by Nintendo or Intelligent Systems.
