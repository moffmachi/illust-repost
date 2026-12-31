"""次に投稿する作品を選ぶルール。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from works import Work, last_posted_map


def _md(text: str) -> tuple[int, int]:
    m, d = text.split("-")
    return int(m), int(d)


def season_active(span: list[str], today: date) -> bool:
    start, end = _md(span[0]), _md(span[1])
    t = (today.month, today.day)
    if start <= end:
        return start <= t <= end
    return t >= start or t <= end  # 年をまたぐ期間


@dataclass
class Choice:
    work: Work
    seasonal: bool
    reason: str


def choose(works: list[Work], history: list[dict], cfg: dict, today: date) -> Choice | None:
    seasons_cfg: dict = cfg["seasons"]
    cooldown = int(cfg["cooldown_days"])
    last = last_posted_map(history)

    unknown = sorted({s for w in works for s in w.seasons if s not in seasons_cfg})
    if unknown:
        print(f"⚠ config.yml に無い季節名があります（この季節タグは無視します）: {'、'.join(unknown)}")

    def sort_key(w: Work):
        # まだ一度も投稿していない作品 → 最後の投稿が古い作品 の順
        d = last.get(w.key)
        return (d is not None, d or date.min, w.order)

    usable = [w for w in works if w.enabled and w.image_paths]
    missing = [w.file for w in works if w.enabled and not w.image_paths]
    if missing:
        print(f"⚠ images フォルダに見つからない作品（または画像の入っていないフォルダ）があります（スキップ）: {'、'.join(missing)}")

    in_season, all_year = [], []
    for w in usable:
        known = [s for s in w.seasons if s in seasons_cfg]
        if not known:
            all_year.append(w)
        elif any(season_active(seasons_cfg[s], today) for s in known):
            in_season.append(w)
        # 季節ものだが季節外 → 候補にしない

    def fresh(ws):
        return sorted(
            [w for w in ws if w.key not in last or (today - last[w.key]).days >= cooldown],
            key=sort_key,
        )

    season_c, normal_c = fresh(in_season), fresh(all_year)

    last_was_seasonal = bool(history) and bool(history[-1].get("seasonal"))
    want_season = season_c and (cfg["seasonal_mode"] == "always" or not last_was_seasonal)

    if want_season:
        return Choice(season_c[0], True, "季節の期間中なので季節ものを優先")
    if normal_c:
        why = "季節もの→通常の交互ルール" if season_c else "通常の順番"
        return Choice(normal_c[0], False, why)
    if season_c:
        return Choice(season_c[0], True, "通常作品の候補が無いため季節もの")

    # すべて再投稿禁止期間中 → 一番前に投稿した作品を出す
    fallback = sorted(in_season + all_year, key=sort_key)
    if fallback:
        w = fallback[0]
        return Choice(w, w in in_season, f"全作品が{cooldown}日以内に投稿済みのため、一番前に投稿した作品")
    return None
