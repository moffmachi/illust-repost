"""投稿用の画像（JPEG）を作る。"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps

X_MAX_BYTES = 5 * 1024 * 1024       # Xの画像上限 5MB
IG_MAX_BYTES = 8 * 1024 * 1024      # Instagramの画像上限 8MB
IG_MIN_RATIO, IG_MAX_RATIO = 4 / 5, 1.91  # Instagramが受け付ける 横÷縦 の範囲


def _open_rgb(path: Path, bg: str) -> Image.Image:
    img = ImageOps.exif_transpose(Image.open(path))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        base = Image.new("RGB", img.size, bg)
        base.paste(img, mask=img.split()[-1])
        return base
    return img.convert("RGB")


def _jpeg_under(img: Image.Image, max_bytes: int, max_side: int) -> bytes:
    if max(img.size) > max_side:
        img = img.copy()
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    for q in (95, 90, 85, 80, 75, 70):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, subsampling=0 if q >= 90 else 2)
        if buf.tell() <= max_bytes:
            return buf.getvalue()
    img = img.copy()
    img.thumbnail((max_side * 3 // 4,) * 2, Image.LANCZOS)
    return _jpeg_under(img, max_bytes, max_side * 3 // 4)


def for_x(path: Path, bg: str) -> bytes:
    return _jpeg_under(_open_rgb(path, bg), X_MAX_BYTES, 4096)


def for_instagram(path: Path, bg: str) -> bytes:
    img = _open_rgb(path, bg)
    w, h = img.size
    ratio = w / h
    if ratio < IG_MIN_RATIO:      # 縦長すぎ → 左右に余白
        new_w = round(h * IG_MIN_RATIO)
        canvas = Image.new("RGB", (new_w, h), bg)
        canvas.paste(img, ((new_w - w) // 2, 0))
        img = canvas
    elif ratio > IG_MAX_RATIO:    # 横長すぎ → 上下に余白
        new_h = round(w / IG_MAX_RATIO)
        canvas = Image.new("RGB", (w, new_h), bg)
        canvas.paste(img, (0, (new_h - h) // 2))
        img = canvas
    return _jpeg_under(img, IG_MAX_BYTES, 1440)
