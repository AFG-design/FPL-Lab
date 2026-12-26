#!/usr/bin/env bash
# Redraw every kit picture in site/kits (about 10 minutes). Set up first: see README.md.
set -euo pipefail
cd "$(dirname "$0")"
export KIT_WORK="${KIT_WORK:-$PWD/kit-work}"
PY="${PYTHON:-python3}"
vneck=$("$PY" -c "import kits; print(*[c for c in kits.CODE if kits.NECK.get(c) == 'v'])")
rest=$("$PY" -c "import kits; print(*[c for c in kits.CODE if kits.NECK.get(c) != 'v'])")
keepers=$("$PY" -c "import kits; print(*[c + '_1' for c in kits.CODE])")
for cut in match matchv keeper; do [ -f "$KIT_WORK/$cut.npz" ] || "$PY" drape.py "$cut"; done
for view in front back; do   # one at a time: each run needs about 8 GB
  "$PY" render.py "$view" $rest; "$PY" render.py "$view" $vneck; "$PY" render.py "$view" $keepers
done
