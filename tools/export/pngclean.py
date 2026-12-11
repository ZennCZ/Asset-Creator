"""Copy a PNG without its text / EXIF metadata (Blender renders store the local .blend path there).
The pixels are unchanged (lossless re-encode)."""
import shutil

from PIL import Image


def clean_png(src, dst):
    """Copies a PNG without its text / EXIF metadata (Blender renders store the local .blend path there);
    the pixels are unchanged (lossless re-encode)."""
    im = Image.open(src)
    if not any(k for k in im.info if k not in ("dpi", "gamma", "srgb", "chromaticity", "icc_profile", "transparency")):
        shutil.copyfile(src, dst)
        return
    im.load()
    kw = {"icc_profile": im.info["icc_profile"]} if "icc_profile" in im.info else {}
    im.save(dst, format="PNG", optimize=True, **kw)
