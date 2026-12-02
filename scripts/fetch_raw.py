#!/usr/bin/env python3
"""Save the FPL API files that backtest.py, bench.py and tune_ep.py read into raw/ (git-ignored).

    python3 scripts/fetch_raw.py            # -> raw/
    python3 scripts/fetch_raw.py OUT_DIR

Writes bootstrap.json, fixtures.json and live{g}.json for every gameweek up to the current one. build.py does not
write raw/; this is the only thing that does.

Missing or late data: build.get retries each request 4 times, then raises. Everything is downloaded into a temporary
folder first and only replaces OUT_DIR once every file has arrived, so a failed run leaves the previous raw/ as it was
(no half-new folder). Before GW1 starts (no current gameweek) it raises instead of writing a raw/ with no live files.
"""
import json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from build import get  # noqa: E402  (same User-Agent and retries as the live build)


def fetch(out_dir):
    boot = get("/bootstrap-static/")
    cur = next((e["id"] for e in boot["events"] if e["is_current"]), None)
    if cur is None:
        raise SystemExit("fetch_raw: no current gameweek in bootstrap-static (season not started), nothing to backtest")
    files = {"bootstrap.json": boot, "fixtures.json": get("/fixtures/")}
    for g in range(1, cur + 1):
        files[f"live{g}.json"] = get(f"/event/{g}/live/")
    parent = os.path.dirname(os.path.abspath(out_dir))
    tmp = tempfile.mkdtemp(prefix=".raw-", dir=parent)
    try:
        for name, data in files.items():
            with open(os.path.join(tmp, name), "w") as f:
                json.dump(data, f)
        if os.path.isdir(out_dir):
            shutil.rmtree(out_dir)
        os.replace(tmp, out_dir)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    finished = max((e["id"] for e in boot["events"] if e["finished"]), default=0)
    print(f"fetch_raw: wrote {len(files)} files to {out_dir} (live1-{cur}; last finished GW{finished})")
    return files


if __name__ == "__main__":
    fetch(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "raw"))
