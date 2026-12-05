# Living-art baseline

This record covers the original August baseline and the December 5, 2026
qualification of `dev` at `97dbf317eb978b83b3494e50002008d9e96bac13`.
Manifest v2 and checked-in GIFs supply the fleet measurements.

## Reachable history

The August 12 measurement of `main` at
`8bc966e804a84330cd450c4f9d2f7a1bce4e8cfa` reported a 5.28 GiB pack. To
avoid double-counting the repository and docs mirrors, deduplicate object IDs
before summing the sizes of uncompressed GIF blobs. For the current
qualification, run the measurement from a non-shallow Git object store for
`dev` and suppress lazy fetches while checking object presence.

```bash
git rev-list --objects 97dbf317eb978b83b3494e50002008d9e96bac13 -- \
  '.github/assets/img/living-*.gif' \
  'docs/public/showcase/living-*.gif' \
  | awk '{print $1}' | sort -u \
  | GIT_NO_LAZY_FETCH=1 git cat-file --batch-check='%(objectname) %(objecttype) %(objectsize)' \
  | awk '$2 == "blob" { count++; bytes += $3 }
      $2 == "missing" { missing++ }
      END { printf "%d blobs, %.0f bytes, %d missing\n", count, bytes, missing }'
```

The August baseline contained 337 unique GIF blobs totaling 2,373,159,009
bytes (2.210177 GiB). The December `dev` measurement found 469 unique GIF
blobs totaling 2,852,819,123 bytes (2.6569 GiB) with zero missing GIF blobs.
Its sole-branch bare clone used a `blob:limit=12m` filter and occupied a
5.89 GiB pack. The branch and fetch scope differ between the two pack
measurements.

## Checked-in fleet

The manifest-v2 descriptors are the source of truth for per-asset dimensions,
frames, playback duration, loop behavior, byte count, and SHA-256. The six
August baseline assets totaled 20,665,377 bytes at 400 × 400 pixels, with
89–118 frames and 29,660–29,730 ms of playback. The six December qualification
assets total 21,517,162 bytes. Each is 400 × 400 pixels with 120 frames,
29,660 ms of playback, and loop value 0. The repository and docs-showcase
copies are byte-identical.

## Sequential workflow runtime

Dev workflow run `31747469378` rendered Ink Garden in 73.5 seconds and
Topography in 1,149.8 seconds, then crossed the renderer's shared 1,200-second
budget and correctly failed because the other four requested outputs were
missing. Earlier run `31657889993` recorded a 1,410.7-second Topography render
and only appeared successful because stale checked-out peer GIFs satisfied the
older inventory check. These observations justify independent per-style
timeout domains and a fresh-output exact-six fan-in; they do not change media
quality, frame, dimension, or playback contracts.

Reproduce the current measurement with:

```bash
jq '{manifest_version,total_assets,total_bytes,assets:[.assets[] |
  {name,bytes,width,height,frames,duration_ms,loop,sha256}]}' \
  .github/assets/img/living-art-manifest.json
```

## December encoder benchmark

The benchmark used Gifsicle 1.98, Pillow 13.0.0, and librsvg 2.63.4 on
arm64 macOS. Outputs were temporary. For each checked-in style, the
production GIF fingerprint compared dimensions, frame count, every frame
duration, loop behavior, and the SHA-256 of every composited RGBA frame.
Matching those values keeps the original visual detail and timing.

| Style | Shipped bytes | O1 bytes | O2 bytes | O3 bytes | Smallest recolored bytes | O3 seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ferrofluid | 3,526,058 | 3,655,636 | 3,558,315 | 3,526,058 | 2,118,560 | 16.09 |
| Genetic | 1,082,912 | 2,178,329 | 1,164,561 | 1,082,144 | 469,521 | 4.71 |
| Ink Garden | 6,337,049 | 9,016,056 | 6,461,474 | 6,338,600 | 3,627,984 | 11.19 |
| Lenia | 892,231 | 965,766 | 897,999 | 892,231 | 546,263 | 1.06 |
| Physarum | 2,154,369 | 2,336,791 | 2,225,004 | 2,154,369 | 1,086,755 | 1.13 |
| Topography | 7,524,543 | 8,609,289 | 7,579,708 | 7,524,543 | 3,682,197 | 2.93 |

All O1, O2, O3, and O3 with `--optimize=keep-empty` candidates matched the
checked-in playback contract. Keeping empty frames produced the same sizes
as ordinary O3. Global palette variants at 256, 192, and 128 colors, each
with and without dithering, all changed rendered pixels. The smallest
recolored variants used 128 colors without dithering. A second O3 pass
saved 768 bytes on Genetic (0.071% of its GIF and 0.004% of the fleet) and
used an additional 4.71 seconds on this machine. Benchmark timings were
observed during a two-worker run and include subprocess time only.

The pre-encode comparison rendered eight 400 × 400 source frames for each
style from the same checked-in rehearsal metrics and history in
`tests/test_living_art_e2e_rehearsal.py`. It capped the daily spine on March
10, 2025 and selected day indices 0, 474, 948, 1421, 1445, 1470, 1765, and
1895. Every variant received identical source PNGs for its style, used
Pillow's median-cut quantizer and the normal playback durations, then
applied the production single-pass O3 acceptance rule.

| Style | Render seconds | 192 colors, production bytes | 128 colors, bytes |
| --- | ---: | ---: | ---: |
| Ferrofluid | 5.84 | 14,986 | 13,251 |
| Genetic | 10.46 | 4,077 | 3,848 |
| Ink Garden | 48.51 | 338,195 | 299,880 |
| Lenia | 5.76 | 8,906 | 8,603 |
| Physarum | 6.87 | 10,850 | 9,255 |
| Topography | 60.66 | 263,929 | 251,011 |

Pillow coalesced repeated fixture frames into four frames with 29,990 ms
of total playback for every variant. The 192-color undithered output tied
the production size and pixels for every style. The 256-color setting
tied for Lenia and was larger with changed pixels for the other five.
Every 128-color output changed pixels. Despite the synthetic fixture's
limited complexity, the production-size checks above exercised all 720
published frames. The December test retains each style's existing encoder
settings and budgets. The Genetic second pass is the only pixel-exact byte
saving and trades extra render time for less than 1 KiB.

To repeat the checked-in comparison, run from the measured checkout with
the locked Python environment and Gifsicle installed.

```bash
uv run --locked python - <<'PY'
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from time import perf_counter

from scripts.art._gif_optimize import _gif_fingerprint, _preserves_playback_contract

settings = [("--optimize=1",), ("--optimize=2",), ("--optimize=3",),
            ("--optimize=3", "--optimize=keep-empty")]
settings += [
    ("--optimize=3", f"--colors={colors}", dither)
    for colors in (256, 192, 128)
    for dither in ("--no-dither", "--dither")
]
with TemporaryDirectory() as directory:
    candidate = Path(directory) / "candidate.gif"
    for source in sorted(Path(".github/assets/img").glob("living-*.gif")):
        baseline = _gif_fingerprint(source)
        for flags in settings:
            start = perf_counter()
            run(["gifsicle", *flags, "--no-warnings", "--no-ignore-errors",
                 "--output", str(candidate), str(source)], check=True, timeout=180)
            seconds = perf_counter() - start
            measured = _gif_fingerprint(candidate)
            print(source.name, flags, measured.byte_size, round(seconds, 3),
                  _preserves_playback_contract(baseline, measured))
PY
```

The focused media, handoff, gallery publication, and CLI rehearsal suites
passed all 119 tests. The run included the exact-six round trip, rejection
of invalid media before mutation, and injected failures during primary
replacement, companion generation, and public synchronization. Both
managed surfaces were restored in all three cases.
