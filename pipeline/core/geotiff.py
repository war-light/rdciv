"""Read one level of a tiled, Deflate-compressed, 8-bit GeoTIFF (such as ESA WorldCover's cloud-optimised files).

Standard library only. Handles classic (not Big) TIFF, either byte order, horizontal predictor 1 or 2, and the
reduced-resolution levels (overviews) that cloud-optimised GeoTIFFs keep after the full-resolution image.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

_TYPES = {1: "B", 2: "s", 3: "H", 4: "I", 12: "d", 16: "Q"}
_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 12: 8, 16: 8}


@dataclass
class Level:
    width: int
    height: int
    tile_w: int
    tile_h: int
    offsets: list[int]
    counts: list[int]
    compression: int
    predictor: int


def _ifds(data: bytes) -> tuple[str, list[dict[int, tuple]]]:
    bo = "<" if data[:2] == b"II" else ">"
    if struct.unpack(bo + "H", data[2:4])[0] != 42:
        raise ValueError("not a classic TIFF (BigTIFF is not supported)")
    off = struct.unpack(bo + "I", data[4:8])[0]
    out = []
    while off:
        n = struct.unpack(bo + "H", data[off : off + 2])[0]
        tags = {}
        for k in range(n):
            tag, typ, count, val = struct.unpack(bo + "HHI4s", data[off + 2 + 12 * k : off + 14 + 12 * k])
            size = _SIZES.get(typ, 1) * count
            raw = val if size <= 4 else data[struct.unpack(bo + "I", val)[0] :][:size]
            fmt = _TYPES.get(typ)
            if fmt is None or fmt == "s":
                tags[tag] = (raw[:size],)
            else:
                tags[tag] = struct.unpack(f"{bo}{count}{fmt}", raw[:size])
        out.append(tags)
        off = struct.unpack(bo + "I", data[off + 2 + 12 * n : off + 6 + 12 * n])[0]
    return bo, out


class GeoTiff:
    """A georeferenced, north-up GeoTIFF in a lon/lat CRS: `levels[0]` is full resolution, then the overviews."""

    def __init__(self, path: Path):
        self.data = Path(path).read_bytes()
        _, ifds = _ifds(self.data)
        first = ifds[0]
        sx, sy, _ = first[33550]
        _, _, _, x0, y0, _ = first[33922]
        self.west, self.north, self.sx, self.sy = x0, y0, sx, sy
        self.levels = [
            Level(t[256][0], t[257][0], t[322][0], t[323][0], list(t[324]), list(t[325]), t[259][0], t.get(317, (1,))[0])
            for t in ifds
            if 322 in t and t.get(277, (1,))[0] == 1 and t.get(258, (8,))[0] == 8
        ]

    def read(self, level: int) -> tuple[list[bytes], float, float, float, float]:
        """(rows as bytes, west, north, pixel width, pixel height) in degrees, of the given level."""
        lv = self.levels[level]
        if lv.compression not in (1, 8):
            raise ValueError(f"compression {lv.compression} is not supported")
        across = -(-lv.width // lv.tile_w)
        down = -(-lv.height // lv.tile_h)
        rows = [bytearray(lv.width) for _ in range(lv.height)]
        for t, (off, n) in enumerate(zip(lv.offsets, lv.counts)):
            ty, tx = divmod(t, across)
            if ty >= down or not n:
                continue
            raw = self.data[off : off + n]
            buf = zlib.decompress(raw) if lv.compression == 8 else raw
            for r in range(lv.tile_h):
                y = ty * lv.tile_h + r
                if y >= lv.height:
                    break
                line = bytearray(buf[r * lv.tile_w : (r + 1) * lv.tile_w])
                if lv.predictor == 2:
                    acc = 0
                    for k in range(len(line)):
                        acc = (acc + line[k]) & 0xFF
                        line[k] = acc
                x = tx * lv.tile_w
                w = min(lv.tile_w, lv.width - x)
                rows[y][x : x + w] = line[:w]
        scale = self.levels[0].width / lv.width
        return [bytes(r) for r in rows], self.west, self.north, self.sx * scale, self.sy * scale
