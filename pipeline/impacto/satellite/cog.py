"""Cache only intersecting TIFF blocks. Reject servers that ignore Range."""

import io
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
import numpy as np
import tifffile

from .catalog import CACHE


def block(client, url, key: Path, start, count):
    if key.exists() and key.stat().st_size == count:
        return key.read_bytes()
    end = start + count - 1
    for attempt in range(4):
        try:
            with client.stream("GET", url, headers={"Range": f"bytes={start}-{end}"}) as res:
                res.raise_for_status()
                if res.status_code != 206 or not res.headers.get("content-range", "").startswith(
                    f"bytes {start}-{end}/"
                ):
                    raise ValueError(f"Expected byte range {start}-{end} from {url}")
                data = res.read()
                if len(data) != count:
                    raise ValueError("Incomplete TIFF block")
            break
        except httpx.HTTPError:
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    key.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=key.parent, delete=False) as temp:
        temp.write(data)
    Path(temp.name).replace(key)
    return data


def window(client, url, x, y, width, height):
    # Both providers put the full-resolution IFD and tile index in the first 64 KiB.
    folder = CACHE / url.split("/")[-2] / url.split("/")[-1]
    header = block(client, url, folder / "header", 0, 65536)
    with tifffile.TiffFile(io.BytesIO(header)) as tif:
        page = tif.pages[0]
        if not (0 <= x < x + width <= page.imagewidth and 0 <= y < y + height <= page.imagelength):
            raise ValueError(f"Window outside {url}")
        w, h = page.tilewidth, page.tilelength
        result = np.zeros((height, width), dtype=page.dtype)
        for row in range(y // h, (y + height - 1) // h + 1):
            for col in range(x // w, (x + width - 1) // w + 1):
                k = row * ((page.imagewidth + w - 1) // w) + col
                size = page.databytecounts[k]
                if not size:
                    continue
                chunk = block(client, url, folder / str(k), page.dataoffsets[k], size)
                tile = page.decode(chunk, k)[0][0, :, :, 0]
                r, c = row * h - y, col * w - x
                result[max(r, 0) : r + h, max(c, 0) : c + w] = tile[
                    max(0, -r) : height - r, max(0, -c) : width - c
                ]
    return result
