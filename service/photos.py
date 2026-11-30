"""Job photos for the AI review: read a JPEG, PNG or HEIC, turn it upright, shrink it to at most 1568 px on the
long side and save it as a JPEG.

Photos come from email, so the service runs this file in its own process with a time limit, as it does the checker:

    python -I service/photos.py <out_dir> <photo> [<photo> ...]

It prints one JSON list, in the order given: [{"src", "out", "size": [w, h], "error"}]. A photo that cannot be read
gets "out": null and a short "error"; the others are still done.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

LONG_SIDE = 1568
QUALITY = 85


def _open(path: Path):
    from PIL import Image

    if path.suffix.lower() == ".heic":
        import pillow_heif

        pillow_heif.register_heif_opener()
    return Image.open(path)


def prepare(src: Path, out: Path) -> tuple[int, int]:
    """Write src as an upright RGB JPEG at most LONG_SIDE px on its long side. Returns the new size."""
    from PIL import ImageOps

    with _open(src) as img:
        img.draft("RGB", (LONG_SIDE, LONG_SIDE))         # JPEG: decode at a smaller scale when it can
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img.thumbnail((LONG_SIDE, LONG_SIDE))
        img.save(out, "JPEG", quality=QUALITY, optimize=True)
        return img.size


def _reason(exc: Exception) -> str:
    name = type(exc).__name__
    if name in ("UnidentifiedImageError",):
        return "not a readable image"
    if name == "DecompressionBombError":
        return "image too large"
    return f"could not be read ({name})"


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    out_dir = Path(argv[0])
    out_dir.mkdir(parents=True, exist_ok=True)
    result = []
    for i, src in enumerate(argv[1:]):
        out = out_dir / f"photo-{i}.jpg"
        try:
            w, h = prepare(Path(src), out)
            result.append(dict(src=src, out=str(out), size=[w, h], error=None))
        except Exception as exc:                          # any bad file: skip it, keep the others
            result.append(dict(src=src, out=None, size=None, error=_reason(exc)))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
