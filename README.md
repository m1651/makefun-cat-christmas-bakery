# A Cat Secretly Running a Christmas Bakery

[![Competition](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![Rank](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/m1651/makefun-cat-christmas-bakery/rank.svg)](https://make.fun/leaderboard)
[![Reward](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/m1651/makefun-cat-christmas-bakery/reward.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)

Entry for the make.fun picture contest "A Cat Secretly Running a Christmas
Bakery". The shop is CLOSED, the humans are away, and a ginger tabby in a
baker's hat and apron has taken over: tray of fresh gingerbread in one paw,
the other paw raised in a guilty "shh!", eyes glancing sideways at whoever
just caught it. Around the cat: a snowy night window with a wreath, a
glowing brick oven, shelves of mince pies and cupcakes, string lights, a
garlanded counter with glass display cases, a gingerbread house, stockings,
and a trail of floury paw prints across the floor.

## How it works

`main.py` is a self-contained illustration program using only the Python
standard library. It implements a small supersampled raster canvas
(span-filled rectangles, ellipses, polygons, thick lines and bezier curves,
plus a tiny 5x7 bitmap font for the shop signs), box-downscales the result
for smooth edges, and encodes a PNG with `zlib`/`struct`. All artwork is
original and drawn procedurally in code.

## Run

```sh
python3 main.py
```

Writes one 1024x1024 PNG to `/output/entry.png` (falls back to `entry.png`
next to the script if `/output` is not writable).
