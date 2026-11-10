# FABLE 5.2 — a motion film rendered entirely in code

A 70-second, 1080p / 30 fps title film with an original score. There are no stock assets, no
footage and no samples: every pixel comes from WebGL2 shaders driven by a deterministic timeline,
and every sound is synthesized with numpy.

> *Once upon a prompt…*

| Time | Act | What happens |
| --- | --- | --- |
| 0:00 | Prelude | A cursor types the first line in drifting gold dust, then collapses into a point of light |
| 0:06 | I · The Spark | The point detonates into a 120,000-star spiral galaxy |
| 0:15 | II · The Weave | The stars are drawn out into warp and weft: a cloth of light |
| 0:21 | III · The Page | The cloth folds into an open book; its threads become lines of text, pages turn, glyphs lift off |
| 0:36 | IV · The Fables | The glyphs rise into a star atlas where three Aesop constellations are drawn |
| 0:51 | The Jump | The sky stretches into a warp tunnel |
| 0:57 | Title | The streaks swirl into **FABLE 5.2** |
| 1:04 | Coda | The title scatters to dust and the cursor returns: *What shall we write next?* |

## Build

Requires Node 20+, Google Chrome (headless; software WebGL is fine), ffmpeg, and Python 3 with
`audio/requirements.txt`.

```sh
pip install -r audio/requirements.txt
make video          # out/fable-5.2.mp4  (picture + score)
make preview        # out/preview.jpg    (24-frame contact sheet)
```

`render.mjs` can also render any subset, which is how the film was art-directed:

```sh
node render.mjs --times=10,27,60 --stills --out=out/still_%02d.jpg
node render.mjs --from=1700 --to=1800 --out=out/clip.mp4
```

A full render takes roughly 25 minutes on two CPU cores with software WebGL. Where long-running
commands are not allowed, render resumable segments instead (`--from=N --budget=500` stops after
500 s and prints the next frame) and join them with ffmpeg's concat demuxer.

## How it works

- `film/film.js` — the film itself: camera spline, colour scripts per act, particle shapes and the
  morphs between them, thread/book/atlas geometry, typography. Everything is a pure function of
  time, so any frame can be rendered on its own.
- `film/engine.js` — a small WebGL2 engine: HDR additive particles with depth of field, anti-aliased
  instanced lines, glyph sprites, a procedural nebula, and the post chain (rotational motion blur,
  bloom pyramid, light shafts, anamorphic streaks, chromatic aberration, ACES tone map, grain).
- `film/figures.js` — the three constellation drawings as hand-plotted control points.
- `render.mjs` — serves the page to headless Chrome, which posts raw frames back to be piped into
  ffmpeg.
- `audio/score.py` — the score and sound design, with every cue locked to the picture timeline.

Fonts are Cinzel, Cormorant Garamond and JetBrains Mono (SIL Open Font License; see `film/fonts`).
