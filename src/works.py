"""作品リスト（works.csv）・設定・投稿履歴の読み書き。"""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = ROOT / "images"
WORKS_CSV = ROOT / "works.csv"
CONFIG_YML = ROOT / "config.yml"
HISTORY_JSON = ROOT / "data" / "history.json"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
HEADERS = ["ファイル名", "本文", "Xハッシュタグ", "Instagramハッシュタグ", "季節", "投稿する"]
OFF_VALUES = {"×", "x", "no", "false", "0", "しない", "いいえ", "-"}


@dataclass
class Work:
    file: str
    caption: str = ""
    tags_x: str = ""
    tags_ig: str = ""
    seasons: list[str] = field(default_factory=list)
    enabled: bool = True
    order: int = 0  # 作品リスト上の順番（同点のときの並び順に使う）

    @property
    def path(self) -> Path:
        return IMAGES_DIR / self.file


def load_config() -> dict:
    with open(CONFIG_YML, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("cooldown_days", 120)
    cfg.setdefault("seasonal_mode", "alternate")
    cfg.setdefault("default_caption", "")
    cfg.setdefault("post_to_x", True)
    cfg.setdefault("post_to_instagram", True)
    cfg.setdefault("instagram_padding_color", "#FFFFFF")
    cfg.setdefault("seasons", {})
    for name, span in cfg["seasons"].items():
        if not (isinstance(span, list) and len(span) == 2):
            raise ValueError(f"config.yml の季節「{name}」は [\"開始 月-日\", \"終了 月-日\"] の形で書いてください")
    return cfg


def _read_csv_text() -> str:
    raw = WORKS_CSV.read_bytes()
    for enc in ("utf-8-sig", "cp932"):  # Excel(Windows)で保存したCSVにも対応
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("works.csv の文字コードを読み取れませんでした（UTF-8で保存してください）")


def split_seasons(text: str) -> list[str]:
    return [s for s in re.split(r"[、,，/／\s]+", text or "") if s]


def load_works() -> list[Work]:
    if not WORKS_CSV.exists():
        return []
    rows = list(csv.DictReader(_read_csv_text().splitlines(keepends=True)))
    works = []
    for i, row in enumerate(rows):
        name = (row.get("ファイル名") or "").strip()
        if not name:
            continue
        flag = (row.get("投稿する") or "").strip().lower()
        works.append(Work(
            file=name,
            caption=(row.get("本文") or "").strip(),
            tags_x=(row.get("Xハッシュタグ") or "").strip(),
            tags_ig=(row.get("Instagramハッシュタグ") or "").strip(),
            seasons=split_seasons(row.get("季節") or ""),
            enabled=flag not in OFF_VALUES,
            order=i,
        ))
    return works


def sync_works_csv() -> list[str]:
    """images フォルダにあるのに作品リストに無い画像を、リストの末尾に追加する。"""
    existing = {w.file for w in load_works()}
    new_files = sorted(
        p.relative_to(IMAGES_DIR).as_posix()
        for p in IMAGES_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )
    added = [f for f in new_files if f not in existing]
    if not added:
        return []
    write_header = not WORKS_CSV.exists() or WORKS_CSV.stat().st_size == 0
    text = "" if write_header else _read_csv_text()
    with open(WORKS_CSV, "w", encoding="utf-8-sig", newline="") as f:
        if write_header:
            csv.writer(f).writerow(HEADERS)
        else:
            f.write(text if text.endswith("\n") else text + "\n")
        w = csv.writer(f)
        for name in added:
            w.writerow([name, "", "", "", "", "○"])
    return added


def load_history() -> list[dict]:
    if not HISTORY_JSON.exists():
        return []
    return json.loads(HISTORY_JSON.read_text(encoding="utf-8"))


def save_history(history: list[dict]) -> None:
    HISTORY_JSON.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_JSON.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def last_posted_map(history: list[dict]) -> dict[str, date]:
    result: dict[str, date] = {}
    for h in history:
        d = date.fromisoformat(h["date"])
        if h["file"] not in result or d > result[h["file"]]:
            result[h["file"]] = d
    return result
