# -*- coding: utf-8 -*-
"""
Build custom transparent Arena 16.20 symbol library: WestGate_Characters.plb
Clones General.plb and patches 6 square-aspect OLE Enhanced Metafile (EMF+)
embeddings with our 6 cohesive flat-vector transparent character PNGs using
native Windows GDI+ (EmfTypeEmfPlusDual) so Arena renders true transparency
with zero white boxes.

Mapping (1-based pictureIndex in ep.SetPicture -> Embedding N in General.plb):
  pic_idx =  3 -> Embedding  3 (160x160): icon_visitor_normal.png   (Picture.Person)
  pic_idx =  4 -> Embedding  4 (151x160): icon_visitor_stroller.png (Picture.Green Ball)
  pic_idx = 12 -> Embedding  7 (152x160): icon_visitor_reject.png   (Picture.Red Ball)
  pic_idx = 15 -> Embedding 10 (160x160): icon_campus_walk.png      (Picture.Yellow Ball)
  pic_idx = 16 -> Embedding 11 (160x160): icon_campus_bike.png      (Picture.Bike)
  pic_idx = 17 -> Embedding 12 (153x160): icon_photo_tourist.png    (Picture.Blue Ball)
"""

import ctypes
import os
import shutil
import struct
import tempfile
import pythoncom
from PIL import Image
from win32com.storagecon import STGM_READWRITE, STGM_SHARE_EXCLUSIVE, STGC_DEFAULT

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON_DIR = os.path.join(BASE_DIR, "arena_model", "assets", "icons_png")
OUT_PLB = os.path.join(BASE_DIR, "arena_model", "assets", "WestGate_Characters.plb")
SRC_PLB = os.path.join(
    os.environ.get("PUBLIC", r"C:\Users\Public"),
    "Documents", "Rockwell Software", "Arena", "PictureLibraries", "General.plb",
)

# (embedding_num, pic_idx, arena_state_name, png_filename)
SLOTS = [
    (3,  3,  "Picture.Person",      "icon_visitor_normal.png"),
    (4,  4,  "Picture.Green Ball",  "icon_visitor_stroller.png"),
    (7,  12, "Picture.Red Ball",    "icon_visitor_reject.png"),
    (10, 15, "Picture.Yellow Ball", "icon_campus_walk.png"),
    (11, 16, "Picture.Bike",        "icon_campus_bike.png"),
    (12, 17, "Picture.Blue Ball",   "icon_photo_tourist.png"),
]


class GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ("GdiplusVersion", ctypes.c_uint32),
        ("DebugEventCallback", ctypes.c_void_p),
        ("SuppressBackgroundThread", ctypes.c_int),
        ("SuppressExternalCodecs", ctypes.c_int),
    ]


class RectF(ctypes.Structure):
    _fields_ = [
        ("X", ctypes.c_float),
        ("Y", ctypes.c_float),
        ("Width", ctypes.c_float),
        ("Height", ctypes.c_float),
    ]


def prep_transparent_gif(src_png: str, dst_gif: str, w: int, h: int) -> None:
    """Tight-crop transparent margins, preserve aspect ratio inside (w, h), save 8-bit transparent GIF89a."""
    im = Image.open(src_png).convert("RGBA")
    px = im.load()
    iw, ih = im.size
    for y in range(ih):
        for x in range(iw):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r, g, b, 255)
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    pad = max(2, int(min(w, h) * 0.03))
    inner_w = max(8, w - 2 * pad)
    inner_h = max(8, h - 2 * pad)
    scale = min(inner_w / im.width, inner_h / im.height)
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    im_rs = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.paste(im_rs, ((w - nw) // 2, (h - nh) // 2), im_rs)

    # Quantize opaque RGB pixels to 255 palette colors; reserve index 255 as transparent
    alpha = canvas.getchannel("A")
    rgb_img = canvas.convert("RGB")
    p_img = rgb_img.quantize(colors=255, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    # Build full 768-byte palette with index 255 set to pure magenta/white key (transparent)
    pal = p_img.getpalette()[: 255 * 3]
    pal += [0] * (255 * 3 - len(pal))
    pal += [255, 255, 255]
    p_img.putpalette(pal)
    mask = alpha.point(lambda a: 255 if a < 128 else 0)
    p_img.paste(255, mask)
    p_img.save(dst_gif, "GIF", transparency=255, disposal=2, optimize=False)


def png_to_emf_bytes(png_path: str, w: int, h: int, orig_frame: tuple) -> bytes:
    """Record a native Windows GDI+ EmfTypeEmfPlusDual transparent metafile from a PNG."""
    gdiplus = ctypes.windll.gdiplus
    user32 = ctypes.windll.user32

    token = ctypes.c_ulong()
    si = GdiplusStartupInput(1, None, 0, 0)
    if gdiplus.GdiplusStartup(ctypes.byref(token), ctypes.byref(si), None) != 0:
        raise RuntimeError("GdiplusStartup failed")

    with tempfile.NamedTemporaryFile(suffix=".emf", delete=False) as tf:
        emf_path = tf.name

    try:
        img = ctypes.c_void_p()
        st = gdiplus.GdipLoadImageFromFile(ctypes.c_wchar_p(png_path), ctypes.byref(img))
        if st != 0:
            raise RuntimeError(f"GdipLoadImageFromFile failed: {st}")

        hdc = user32.GetDC(0)
        meta = ctypes.c_void_p()
        # EmfTypeEmfPlusDual = 5, MetafileFrameUnitPixel = 2
        frame = RectF(0.0, 0.0, float(w), float(h))
        st = gdiplus.GdipRecordMetafileFileName(
            ctypes.c_wchar_p(emf_path), hdc, 5, ctypes.byref(frame), 2, None, ctypes.byref(meta)
        )
        if st != 0:
            raise RuntimeError(f"GdipRecordMetafileFileName failed: {st}")

        gfx = ctypes.c_void_p()
        st = gdiplus.GdipGetImageGraphicsContext(meta, ctypes.byref(gfx))
        if st != 0:
            raise RuntimeError(f"GdipGetImageGraphicsContext failed: {st}")

        # HighQualityBicubic = 7, SmoothingModeAntiAlias = 4
        gdiplus.GdipSetInterpolationMode(gfx, 7)
        gdiplus.GdipSetSmoothingMode(gfx, 4)
        st = gdiplus.GdipDrawImageRectI(gfx, img, 0, 0, w, h)
        if st != 0:
            raise RuntimeError(f"GdipDrawImageRectI failed: {st}")

        gdiplus.GdipDeleteGraphics(gfx)
        gdiplus.GdipDisposeImage(meta)
        gdiplus.GdipDisposeImage(img)
        user32.ReleaseDC(0, hdc)

        emf = bytearray(open(emf_path, "rb").read())
        # Align rclFrame (bytes 24..40) with original PLB embedding's physical size (0.01mm)
        # so Arena displays consistent icon dimensions without unexpected zoom distortion.
        fl, ft, fr, fb = orig_frame
        struct.pack_into("<4i", emf, 24, fl, ft, fr, fb)
        return bytes(emf)
    finally:
        gdiplus.GdiplusShutdown(token)
        if os.path.exists(emf_path):
            os.remove(emf_path)


def build_plb():
    if not os.path.exists(SRC_PLB):
        raise FileNotFoundError(f"Arena General.plb not found at {SRC_PLB}")

    os.makedirs(os.path.dirname(OUT_PLB), exist_ok=True)
    shutil.copy2(SRC_PLB, OUT_PLB)

    stg = pythoncom.StgOpenStorage(OUT_PLB, None, STGM_READWRITE | STGM_SHARE_EXCLUSIVE, None, 0)
    try:
        for emb_num, pic_idx, state_name, png_name in SLOTS:
            src_png = os.path.join(ICON_DIR, png_name)
            if not os.path.exists(src_png):
                raise FileNotFoundError(f"Missing icon PNG: {src_png}")

            emb = stg.OpenStorage(f"Embedding {emb_num}", None, STGM_READWRITE | STGM_SHARE_EXCLUSIVE, None, 0)
            stream = emb.OpenStream("CONTENTS", None, STGM_READWRITE | STGM_SHARE_EXCLUSIVE, 0)
            orig_hdr = stream.Read(64)
            l, t, r, b, fl, ft, fr, fb = struct.unpack("<8i", orig_hdr[12:44])
            slot_w = r - l + 1
            slot_h = b - t + 1

            with tempfile.NamedTemporaryFile(suffix=".gif", delete=False) as tf:
                tmp_gif = tf.name
            try:
                prep_transparent_gif(src_png, tmp_gif, slot_w, slot_h)
                emf_bytes = png_to_emf_bytes(tmp_gif, slot_w, slot_h, (fl, ft, fr, fb))
            finally:
                if os.path.exists(tmp_gif):
                    os.remove(tmp_gif)

            payload = struct.pack("<I", 108) + emf_bytes[:108] + emf_bytes
            stream.Seek(0, 0)
            stream.SetSize(len(payload))
            stream.Write(payload)
            stream.Commit(STGC_DEFAULT)
            emb.Commit(STGC_DEFAULT)
            print(f"  [OK] Embedding {emb_num:2d} (pic_idx={pic_idx:2d}, {state_name:19s}) <- {png_name} [{slot_w}x{slot_h}, {len(payload):,} B]")

        stg.Commit(STGC_DEFAULT)
    finally:
        del stg

    print(f"\nBuilt custom Arena symbol library: {OUT_PLB} ({os.path.getsize(OUT_PLB):,} B)")


if __name__ == "__main__":
    build_plb()
