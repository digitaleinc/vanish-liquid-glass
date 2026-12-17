# VANISH — Liquid Glass Motion Study

**New: reference-inspired glass cards and prompt planning.** See [LIQUID_VIDEO.md](LIQUID_VIDEO.md). Run `.venv/bin/python liquid_video.py render specs/vanish_cards.json --output renders/vanish_glass_cards.mp4` for the new card-based version. The original ring study below remains available.

A fully procedural 18-second promo test for **Vanish: Hide & Seek**, the real-world multiplayer game. Python controls rendering, typography, timing, audio synthesis and video export. A ModernGL fragment shader renders animated glass on the GPU. No stock footage, paid services, AI video credits or external assets are required.

## Watch

`renders/vanish_liquid_glass.mp4` — 1920 × 1080, 30 fps, H.264 with AAC stereo sound.

## Render

The existing `.venv` has all required packages. FFmpeg must be on PATH.

```sh
.venv/bin/python main.py
```

Quick preview:

```sh
.venv/bin/python main.py --width 960 --height 540 --fps 24 --output renders/preview.mp4
```

Export a frame at a particular time:

```sh
.venv/bin/python main.py --still 7 --output renders/frame.png
```

For a fresh environment, install `requirements.txt` and FFmpeg (`brew install ffmpeg` on macOS). The default font is macOS Helvetica, with a Linux DejaVu fallback. To use a specific brand typeface, add licensed `assets/Regular.ttf` and `assets/Bold.ttf` files.

## Creative direction

| Time | Copy | Visual |
| --- | --- | --- |
| 0–4.5 s | Your city. Your game. | Animated schematic city, cyan signals, liquid glass ring |
| 4.5–9 s | One team vanishes. | Violet hider accent, flowing refractive title transition |
| 9–13.5 s | Follow the clues. | Cyan seeker accent and pulsing location signals |
| 13.5–18 s | VANISH | Temporary wordmark, game tagline, closing fade |

The concept follows the game's existing ideation: real-world hide-and-seek with friends, a defined play zone and investigation through clues. Graphics are illustrative; the map is fictional, the wordmark is provisional and the film does not represent recorded gameplay or a finished app interface. There is no release date or store-availability claim.

## How it works

- `main.py`: editable copy in `title_layer`, scene timing, smooth easing, Pillow typography textures, original synthesized sound bed and FFmpeg export.
- `shaders/glass.frag`: ray-marched fluid ring and merging droplet, surface normals, Fresnel reflections, simulated studio lights, RGB dispersion and screen-space refraction of the map and typography. Fluid title wipes use the same timeline.
- `pymotion_example.py`: the original project example, preserved. The pre-existing `output.mp4` is also preserved.

This is a stylized real-time glass approximation. It does not trace physical internal reflections or volumetric light transport. For this motion-design test it allows fast, deterministic rendering, with direct control of every frame.

## Customize

Edit text, colors, font sizes and title layout in `title_layer()`. Edit glass shape in `shape()`, lighting in `studio()`, and schematic streets and markers in `city()`. Transition duration is `.85` seconds inside `frame()`; the timeline uses four 4.5-second scenes. Output size is configurable for the existing 16:9 composition; portrait layouts require repositioning typography and the glass center.

Audio is synthesized locally from tones, pulses and filtered noise. No third-party music recording is bundled.

## References

- [ModernGL standalone contexts](https://moderngl.readthedocs.io/en/stable/the_guide/getting_started/low_start/creating_context.html)
- [glcontext platform backends, including macOS](https://github.com/moderngl/glcontext)
