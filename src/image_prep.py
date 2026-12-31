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


def clamp_ratio(ratio: float) -> float:
    return min(max(ratio, IG_MIN_RATIO), IG_MAX_RATIO)


def first_ratio(path: Path) -> float:
    """複数画像の投稿で使う比率（1枚目の比率を、Instagramが受け付ける範囲に収めたもの）。"""
    w, h = ImageOps.exif_transpose(Image.open(path)).size
    return clamp_ratio(w / h)


def for_instagram(path: Path, bg: str, target_ratio: float | None = None) -> bytes:
    """Instagram用の画像を作る。target_ratio を指定すると、その比率になるよう余白を足す
    （複数画像の投稿は全部同じ比率でないと、2枚目以降が切り抜かれてしまうため）。"""
    img = _open_rgb(path, bg)
    w, h = img.size
    target = target_ratio or clamp_ratio(w / h)
    ratio = w / h
    if ratio < target - 0.005:    # 目標より縦長 → 左右に余白
        new_w = round(h * target)
        canvas = Image.new("RGB", (new_w, h), bg)
        canvas.paste(img, ((new_w - w) // 2, 0))
        img = canvas
    elif ratio > target + 0.005:  # 目標より横長 → 上下に余白
        new_h = round(w / target)
        canvas = Image.new("RGB", (w, new_h), bg)
        canvas.paste(img, (0, (new_h - h) // 2))
        img = canvas
    return _jpeg_under(img, IG_MAX_BYTES, 1440)
