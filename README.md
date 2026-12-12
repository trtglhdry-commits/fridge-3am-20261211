# One Image: The Fridge at 3 A.M. — "Caught Mid-Party"

[![make.fun](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/trtglhdry-commits/fridge-3am-20261211/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/trtglhdry-commits/fridge-3am-20261211/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

The door opens at 3 a.m. — and the food is frozen mid-party.

String lights, a disco ball, confetti in the air, and every single
resident of the fridge caught in the act: the milk carton centre-stage
with its party blower drooping, cheese with sunglasses pushed up on its
forehead spilling its drink, ketchup in a bowtie, a carrot and a cake
slice mid-dance, four eggs bouncing in their carton, soda cans with
bendy straws, and a pickle jar that definitely was not expecting
company. Wide eyes all round, staring straight at whoever opened the
door. A hand grips the door edge; the cat watches from the light spill;
the wall clock says exactly 3:00.

## How it works

`main.py` is pure Python stdlib — no image libraries. A small scanline
rasterizer (rects, ellipses, polygons, capsules, alpha blends) draws the
scene at 2× supersample, box-downsamples to 1024×1024 for clean edges,
and encodes one PNG to `/output/entry.png` (well under the 1 MiB cap).

Run it:

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # or an explicit path
```
