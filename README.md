[![make.fun · u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)

[![rank](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/oy-builds/sleepy-owl-brew-20261217/rank.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)

[![reward](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/oy-builds/sleepy-owl-brew-20261217/reward.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)

# Brewed to Perfection: A Sleepy Owl Barista's First Latte Art

A tiny, ruffled owl barista in a sage cafe apron — one eye half-shut,
Zzz still drifting off her ear tufts, tongue out in concentration —
pours steamed milk from a steel pitcher into an oversized ceramic mug.
The foam heart she is so earnest about comes out hilariously crooked:
one lobe huge, the other a nub, the tip drooping over the rim, with a
runaway foam blob escaping across the coffee.

## How it works

`main.py` is a stdlib-only deterministic renderer (no network, no
assets, no randomness). It rasterises the scene from vector shapes —
ellipses, scanline polygons, capsules, beziers and a skewed parametric
heart squashed into coffee-surface perspective — on a 2x supersampled
canvas, box-downsamples to 1024x1024, and writes a PNG to
`/output/entry.png` (falling back to `./entry.png` when `/output` is
absent). Output is ~60 KB, well under the 1 MiB gate, and renders in
a few seconds.

## Run

```sh
python3 -P -s main.py
```
