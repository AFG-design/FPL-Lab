# The club shirts (FL-353)

Draws every shirt in `site/kits/`: 20 clubs, each with an outfield and a goalkeeper's shirt, front and blank back. The site
adds the captain's name and number to the back itself (`shirtBack` in `site/js/components/pitch.js`). Nothing here runs in the
refresh; only the finished pictures are published. Goalkeepers wear short sleeves, in the outfield cut: long ones stuck out stiffly
and the pitch cards cut them off at the arm (owner, 26 Dec 2026).

| File | What |
|---|---|
| `kits.py` | The kits as data: colours, pattern, collar, cuffs and sponsor colours for each club |
| `drape.py` | Cuts the shirt, wraps it round a mannequin and lets a cloth simulation make the folds |
| `render.py` | Paints the kit on, lights it and takes the picture (Blender) |
| `all.sh` | Runs the lot |
| `sponsor.png`, `logo.png` | Our sponsor lettering (from Mona Sans, open licence) and logo, as masks |

## Redraw them

Blender's Python package needs its own environment: Python 3.13, about 8 GB of memory, 10 to 20 minutes on 4 cores.

```
python3.13 -m venv /tmp/kits-env
/tmp/kits-env/bin/pip install bpy==5.3.1 numba scipy pillow triangle
PYTHON=/tmp/kits-env/bin/python tools/kits/all.sh
```

One shirt again: `KIT_WORK=... python render.py front ARS` (or `ARS_1` for the goalkeeper), once `drape.py` has run.

## Each summer

1. In `kits.py`, add the promoted clubs' FPL codes to `CODE`, take the relegated ones out, and update colours and patterns.
   Only colours and simple patterns: no crests, real sponsors, makers' logos or makers' shoulder stripes.
2. Run `all.sh`, delete the relegated clubs' files from `site/kits/`, and set the lettering colour of new shirts
   (`KIT_DARK`, `KIT_INK` in `pitch.js`; white if not listed).
3. Until then a promoted club's players show without a shirt, and Data health names the club (`check_kits` in `validate.py`).
