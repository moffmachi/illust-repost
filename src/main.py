"""過去作 自動投稿ツール

使い方:
  python src/main.py sync          images にある新しい画像を works.csv に追加
  python src/main.py preview       この先の投稿予定を試算して表示（投稿はしない）
  python src/main.py prepare       次に投稿する作品を選び、Instagram用の画像を用意
  python src/main.py publish       用意した作品を X と Instagram に投稿
  python src/main.py refresh-tokens XとInstagramのトークンを更新（GitHub Actions用）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import image_prep  # noqa: E402
import platforms  # noqa: E402
from selector import choose  # noqa: E402
from works import (ROOT, Work, load_config, load_history, load_works,  # noqa: E402
                   save_history, sync_works_csv)

JST = timezone(timedelta(hours=9))
PUBLIC_DIR = ROOT / "public_media"
PENDING_JSON = ROOT / "data" / "pending.json"
X_LIMIT = 280  # Xの文字数上限（日本語は1文字=2として数える）


def today_jst() -> date:
    return datetime.now(JST).date()


def x_weight(text: str) -> int:
    return sum(1 if ord(c) <= 0x10FF else 2 for c in text)


def build_texts(w: Work, cfg: dict) -> tuple[str, str]:
    body = w.caption or cfg["default_caption"]
    x_text = body + (f"\n\n{w.tags_x}" if w.tags_x else "")
    if x_weight(x_text) > X_LIMIT:
        print(f"⚠ Xの文字数上限を超えるため、本文を短くします: {w.file}")
        tail = f"…\n\n{w.tags_x}" if w.tags_x else "…"
        while body and x_weight(body + tail) > X_LIMIT:
            body = body[:-1]
        x_text = body + tail
    ig_text = (w.caption or cfg["default_caption"]) + (f"\n\n{w.tags_ig}" if w.tags_ig else "")
    return x_text, ig_text


def cmd_sync(_args) -> None:
    added = sync_works_csv()
    print(f"works.csv に {len(added)} 件追加しました: {'、'.join(added)}" if added else "新しい画像はありません")


def cmd_preview(args) -> None:
    cfg = load_config()
    works = load_works()
    history = list(load_history())
    start = date.fromisoformat(args.date) if args.date else today_jst()
    days = {int(d) for d in args.weekdays.split(",")}  # 0=月 … 6=日
    d, shown = start, 0
    print(f"投稿予定の試算（{start} から {args.count} 回分・実際には投稿しません）\n")
    while shown < args.count:
        if d.weekday() in days:
            c = choose(works, history, cfg, d)
            if not c:
                print("投稿できる作品がありません")
                return
            mark = "🍂季節" if c.seasonal else "　通常"
            count = f"（{len(c.work.image_paths)}枚）" if c.work.is_set else ""
            print(f"{d} ({'月火水木金土日'[d.weekday()]})  {mark}  {c.work.file}{count}   … {c.reason}")
            history.append({"file": c.work.file, "date": d.isoformat(), "seasonal": c.seasonal})
            shown += 1
        d += timedelta(days=1)


def cmd_prepare(_args) -> None:
    cfg = load_config()
    added = sync_works_csv()
    if added:
        print(f"新しい画像を works.csv に追加: {'、'.join(added)}")
    today = today_jst()
    c = choose(load_works(), load_history(), cfg, today)
    if not c:
        sys.exit("投稿できる作品がありません。images フォルダと works.csv を確認してください。")
    print(f"今回の作品: {c.work.file}（{c.reason}）")

    images = c.work.image_paths
    if c.work.is_set:
        print(f"まとめて投稿する画像（{len(images)}枚）: {'、'.join(p.name for p in images)}")
        if cfg["post_to_x"] and len(images) > platforms.X_MAX_IMAGES:
            print(f"⚠ Xは1回に{platforms.X_MAX_IMAGES}枚までのため、名前順で先頭の{platforms.X_MAX_IMAGES}枚を投稿します")
        if cfg["post_to_instagram"] and len(images) > platforms.IG_MAX_IMAGES:
            print(f"⚠ Instagramは1回に{platforms.IG_MAX_IMAGES}枚までのため、名前順で先頭の{platforms.IG_MAX_IMAGES}枚を投稿します")

    PUBLIC_DIR.mkdir(exist_ok=True)
    for old in PUBLIC_DIR.glob("*.jpg"):  # 前回の公開用画像は片付ける
        old.unlink()
    ig_names = []
    if cfg["post_to_instagram"]:
        ig_images = images[:platforms.IG_MAX_IMAGES]
        # 複数画像は1枚目の比率にそろえる（そろえないと2枚目以降が切り抜かれる）
        ratio = image_prep.first_ratio(ig_images[0]) if len(ig_images) > 1 else None
        for i, img_path in enumerate(ig_images, 1):
            name = f"{today.isoformat()}-{i:02}.jpg"  # URLに使うため英数字だけの名前にする
            (PUBLIC_DIR / name).write_bytes(
                image_prep.for_instagram(img_path, cfg["instagram_padding_color"], ratio))
            ig_names.append(name)
    x_text, ig_text = build_texts(c.work, cfg)
    PENDING_JSON.parent.mkdir(exist_ok=True)
    PENDING_JSON.write_text(json.dumps({
        "file": c.work.file, "seasonal": c.seasonal, "date": today.isoformat(),
        "x_text": x_text, "ig_caption": ig_text, "ig_images": ig_names,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n--- Xの本文 ---\n" + x_text + "\n\n--- Instagramの本文 ---\n" + ig_text)


def cmd_publish(_args) -> None:
    cfg = load_config()
    if not PENDING_JSON.exists():
        sys.exit("先に prepare を実行してください")
    p = json.loads(PENDING_JSON.read_text(encoding="utf-8"))
    record = {"file": p["file"], "date": p["date"], "seasonal": p["seasonal"]}
    errors = []

    if cfg["post_to_x"]:
        try:
            work = Work(file=p["file"])
            imgs = [image_prep.for_x(path, cfg["instagram_padding_color"])
                    for path in work.image_paths[:platforms.X_MAX_IMAGES]]
            record["x_post_id"] = platforms.post_to_x(imgs, p["x_text"])
            print(f"✅ Xに投稿しました: https://x.com/i/status/{record['x_post_id']}")
        except Exception as e:  # noqa: BLE001
            errors.append(f"X: {e}")
    if cfg["post_to_instagram"] and p.get("ig_images"):
        try:
            repo, branch = os.environ["GITHUB_REPOSITORY"], os.environ.get("GITHUB_REF_NAME", "main")
            urls = [f"https://raw.githubusercontent.com/{repo}/{branch}/public_media/{n}" for n in p["ig_images"]]
            record["ig_media_id"] = platforms.post_to_instagram(urls, p["ig_caption"])
            print(f"✅ Instagramに投稿しました（ID: {record['ig_media_id']}）")
        except Exception as e:  # noqa: BLE001
            errors.append(f"Instagram: {e}")

    if "x_post_id" in record or "ig_media_id" in record:
        history = load_history()
        history.append(record)
        save_history(history)
    PENDING_JSON.unlink()
    if errors:
        sys.exit("❌ 投稿に失敗したものがあります\n" + "\n".join(errors))


def _output(name: str, value: str) -> None:
    """GitHub Actions の次のステップに値を渡す（ログには伏せ字で表示）。"""
    print(f"::add-mask::{value}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"{name}={value}\n")


def cmd_refresh_tokens(_args) -> None:
    cfg = load_config()
    if cfg["post_to_x"]:
        x = platforms.refresh_x_token()
        if not x:
            sys.exit("Xのキー（X_CLIENT_ID / X_CLIENT_SECRET / X_REFRESH_TOKEN）が登録されていません")
        access, refresh = x
        _output("x_access", access)
        if refresh != os.environ.get("X_REFRESH_TOKEN"):
            _output("x_refresh", refresh)
        print("Xのトークンを更新しました")
    if cfg["post_to_instagram"]:
        try:
            new = platforms.refresh_instagram_token()
        except platforms.PostError as e:
            print(f"⚠ {e}")  # 延長に失敗しても、今のトークンが有効なら投稿はできる
            new = None
        if new and new != os.environ.get("IG_ACCESS_TOKEN"):
            _output("ig_token", new)
        if new:
            print("Instagramのトークンを延長しました")


def main() -> None:
    ap = argparse.ArgumentParser(description="過去作 自動投稿ツール")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sync").set_defaults(func=cmd_sync)
    pv = sub.add_parser("preview")
    pv.add_argument("--date", help="試算を始める日（例: 2027-03-01）")
    pv.add_argument("--count", type=int, default=10, help="何回分を表示するか")
    pv.add_argument("--weekdays", default="2,6", help="投稿する曜日 0=月…6=日（初期値: 水と日）")
    pv.set_defaults(func=cmd_preview)
    sub.add_parser("prepare").set_defaults(func=cmd_prepare)
    sub.add_parser("publish").set_defaults(func=cmd_publish)
    sub.add_parser("refresh-tokens").set_defaults(func=cmd_refresh_tokens)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
