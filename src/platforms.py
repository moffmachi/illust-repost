"""X と Instagram への投稿処理。"""
from __future__ import annotations

import os
import time

import requests
from requests_oauthlib import OAuth1

X_API = "https://api.x.com/2"


class PostError(RuntimeError):
    pass


def _check(resp: requests.Response, what: str) -> dict:
    if resp.status_code >= 300:
        raise PostError(f"{what} に失敗しました（{resp.status_code}）: {resp.text[:500]}")
    return resp.json() if resp.content else {}


# ---------------------------------------------------------------- X
def _x_auth() -> OAuth1:
    keys = ["X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET"]
    missing = [k for k in keys if not os.environ.get(k)]
    if missing:
        raise PostError(f"Xのキーが設定されていません: {', '.join(missing)}")
    return OAuth1(*(os.environ[k] for k in keys))


def post_to_x(image: bytes, text: str) -> str:
    auth = _x_auth()
    init = _check(requests.post(
        f"{X_API}/media/upload/initialize", auth=auth, timeout=60,
        json={"media_type": "image/jpeg", "total_bytes": len(image), "media_category": "tweet_image"},
    ), "Xへの画像アップロード（開始）")
    media_id = init["data"]["id"]
    _check(requests.post(
        f"{X_API}/media/upload/{media_id}/append", auth=auth, timeout=120,
        data={"segment_index": 0}, files={"media": ("image.jpg", image, "image/jpeg")},
    ), "Xへの画像アップロード（送信）")
    fin = _check(requests.post(f"{X_API}/media/upload/{media_id}/finalize", auth=auth, timeout=60),
                 "Xへの画像アップロード（完了）")
    info = fin.get("data", {}).get("processing_info")
    while info and info.get("state") in ("pending", "in_progress"):
        time.sleep(info.get("check_after_secs", 2))
        st = _check(requests.get(f"{X_API}/media/upload", auth=auth, timeout=60,
                                 params={"command": "STATUS", "media_id": media_id}), "Xの画像処理の確認")
        info = st.get("data", {}).get("processing_info")
    if info and info.get("state") == "failed":
        raise PostError(f"Xで画像の処理に失敗しました: {info}")
    res = _check(requests.post(f"{X_API}/tweets", auth=auth, timeout=60,
                               json={"text": text, "media": {"media_ids": [media_id]}}), "Xへの投稿")
    return res["data"]["id"]


# ---------------------------------------------------------------- Instagram
def _ig_base() -> str:
    return f"https://graph.instagram.com/{os.environ.get('IG_API_VERSION', 'v23.0')}"


def _ig_creds() -> tuple[str, str]:
    uid, token = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    if not uid or not token:
        raise PostError("Instagramのキーが設定されていません: IG_USER_ID, IG_ACCESS_TOKEN")
    return uid, token


def post_to_instagram(image_url: str, caption: str) -> str:
    uid, token = _ig_creds()
    base = _ig_base()
    cont = _check(requests.post(f"{base}/{uid}/media", timeout=60, data={
        "image_url": image_url, "caption": caption, "access_token": token,
    }), "Instagramへの画像登録")
    cid = cont["id"]
    for _ in range(30):  # 画像の取り込み完了を待つ（最大約5分）
        st = _check(requests.get(f"{base}/{cid}", timeout=60, params={
            "fields": "status_code,status", "access_token": token,
        }), "Instagramの画像処理の確認")
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise PostError(f"Instagramで画像の処理に失敗しました: {st}")
        time.sleep(10)
    else:
        raise PostError("Instagramの画像処理が時間内に終わりませんでした")
    res = _check(requests.post(f"{base}/{uid}/media_publish", timeout=60, data={
        "creation_id": cid, "access_token": token,
    }), "Instagramへの投稿")
    return res["id"]


def refresh_instagram_token() -> str | None:
    """Instagramの長期トークン（60日有効）を延長する。新しいトークンを返す。"""
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        return None
    res = _check(requests.get("https://graph.instagram.com/refresh_access_token", timeout=60, params={
        "grant_type": "ig_refresh_token", "access_token": token,
    }), "Instagramトークンの延長")
    return res.get("access_token")
