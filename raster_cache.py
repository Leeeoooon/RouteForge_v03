"""Validate downloaded IGN cache entries before reuse; never mutate them."""


def valid_mnt(path, *, key, layer, width, height, transform, crs=2154):
    import numpy as np
    import rasterio
    from rasterio.errors import RasterioError

    try:
        with rasterio.open(path) as src:
            tags = src.tags()
            if (tags.get('request_id') != key or tags.get('layer') != layer or
                    src.crs is None or src.crs.to_epsg() != crs or
                    src.width != width or src.height != height or src.count != 1 or
                    src.transform != transform or src.dtypes != ('float32',) or
                    src.nodata != -99999):
                return False
            # Read all blocks to catch corruption without allocating the full raster.
            valid = False
            for _, window in src.block_windows(1):
                block = src.read(1, window=window, masked=True)
                values = block.compressed()
                if not np.isfinite(values).all():
                    return False
                valid |= bool(values.size)
            return valid
    except (OSError, ValueError, RasterioError):
        return False


def valid_ortho(path, *, width, height, service_url, layer, licence):
    from PIL import Image

    try:
        with Image.open(path) as img:
            if (img.format != 'PNG' or img.mode != 'RGB' or img.size != (width, height) or
                    img.info.get('layer') != layer or img.info.get('service') != service_url or
                    img.info.get('provider') != 'IGN' or img.info.get('licence') != licence):
                return False
            img.verify()
        return True
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return False
