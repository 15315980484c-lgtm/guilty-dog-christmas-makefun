[![make.fun · u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![rank](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/15315980484c-lgtm/guilty-dog-christmas-makefun/rank.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![reward](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/15315980484c-lgtm/guilty-dog-christmas-makefun/reward.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)

# Caught Red-Pawed: The Guilty Dog Christmas

One funny picture, told at a glance: the Christmas turkey is on the floor,
peas and baubles are everywhere, the mini tree is flat, the family is
pointing — and the dog, gravy beard dripping, one paw raised in surrender,
Santa hat askew under a crooked halo, is doing its very best side-eye
impression of total innocence.

## How it is made

`main.py` is a self-contained, pure-standard-library renderer — no assets,
no third-party packages:

- a tiny supersampling rasterizer (scanline polygons, rotated ellipses,
  thick strokes, irregular splat blobs) written from scratch;
- the whole scene drawn from shapes at 2x resolution, then downsampled for
  clean anti-aliased edges;
- a hand-rolled PNG encoder (`zlib` + `struct`).

## Run

```bash
python3 main.py            # writes /output/entry.png (1024x1024)
python3 main.py out.png    # or pass any output path
OUTPUT_PATH=out.png python3 main.py
```

## Test

```bash
python3 -m unittest -v
```

Tests render the picture and verify the PNG signature, exact 1024x1024
dimensions, the <=1 MiB size budget, and a rich colour palette.
