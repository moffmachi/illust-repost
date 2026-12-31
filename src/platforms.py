"""X と Instagram への投稿処理。"""
from __future__ import annotations

import os
import time

import requests
from requests.auth import AuthBase, HTTPBasicAuth

X_API = "https://api.x.com/2"
X_TOKEN_URL = "https://api.x.com/2/oauth2/token"


class PostError(RuntimeError):
    pass


def _check(resp: requests.Response, what: str) -> dict:
    if resp.status_code >= 300:
        raise PostError(f"{what} に失敗しました（{resp.status_code}）: {resp.text[:500]}")
    return resp.json() if resp.content else {}


# ---------------------------------------------------------------- X
class _Bearer(AuthBase):
    def __init__(self, token: str):
        self.token = token

    def __call__(self, r):
        r.headers["Authorization"] = f"Bearer {self.token}"
        return r


def _x_auth() -> _Bearer:
    token = os.environ.get("X_ACCESS_TOKEN")
    if not token:
        raise PostError("Xのアクセストークンがありません（トークン更新の手順で失敗している可能性があります）")
    return _Bearer(token)


def refresh_x_token() -> tuple[str, str] | None:
    """Xのリフレッシュトークンから、投稿用のアクセストークン（2時間有効）を取り直す。
    返り値: (アクセストークン, 新しいリフレッシュトークン)。リフレッシュトークンは使うたびに変わる。"""
    cid, secret, refresh = (os.environ.get(k) for k in ("X_CLIENT_ID", "X_CLIENT_SECRET", "X_REFRESH_TOKEN"))
    if not (cid and secret and refresh):
        return None
    res = _check(requests.post(X_TOKEN_URL, timeout=60, auth=HTTPBasicAuth(cid, secret), data={
        "grant_type": "refresh_token", "refresh_token": refresh, "client_id": cid,
    }), "Xトークンの更新")
    return res["access_token"], res.get("refresh_token", refresh)


X_MAX_IMAGES = 4
IG_MAX_IMAGES = 10


def post_to_x(images: list[bytes], text: str) -> str:
    auth = _x_auth()
    media_ids = [_x_upload(auth, img) for img in images[:X_MAX_IMAGES]]
    res = _check(requests.post(f"{X_API}/tweets", auth=auth, timeout=60,
                               json={"text": text, "media": {"media_ids": media_ids}}), "Xへの投稿")
    return res["data"]["id"]


def _x_upload(auth, image: bytes) -> str:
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
    return media_id


# ---------------------------------------------------------------- Instagram
# Instagramへの接続は2通りに対応:
#   ・Facebookログイン方式（トークンが「EAA」で始まる）… Facebookページのトークンを使う。期限なし
#   ・Instagramログイン方式（トークンが「IG」で始まる）… 2026年以前に作ったアプリ向け。60日ごとに延長
def _ig_is_facebook(token: str) -> bool:
    return not token.startswith("IG")


def _ig_base(token: str = "") -> str:
    host = "graph.facebook.com" if _ig_is_facebook(token or os.environ.get("IG_ACCESS_TOKEN", "")) \
        else "graph.instagram.com"
    return f"https://{host}/{os.environ.get('IG_API_VERSION', 'v23.0')}"


def _ig_creds() -> tuple[str, str]:
    uid, token = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        raise PostError("Instagramのアクセストークンが設定されていません: IG_ACCESS_TOKEN")
    if not uid:  # ユーザーIDが未登録なら、トークンから調べる
        if _ig_is_facebook(token):
            me = _check(requests.get(f"{_ig_base(token)}/me", timeout=60, params={
                "fields": "instagram_business_account", "access_token": token,
            }), "InstagramのユーザーIDの取得")
            uid = (me.get("instagram_business_account") or {}).get("id")
            if not uid:
                raise PostError("FacebookページにInstagramアカウントがつながっていません")
        else:
            me = _check(requests.get(f"{_ig_base(token)}/me", timeout=60, params={
                "fields": "user_id,username", "access_token": token,
            }), "InstagramのユーザーIDの取得")
            uid = me["user_id"]
    return uid, token


def post_to_instagram(image_urls: list[str], caption: str) -> str:
    uid, token = _ig_creds()
    base = _ig_base()
    urls = image_urls[:IG_MAX_IMAGES]
    if len(urls) == 1:
        cid = _check(requests.post(f"{base}/{uid}/media", timeout=60, data={
            "image_url": urls[0], "caption": caption, "access_token": token,
        }), "Instagramへの画像登録")["id"]
    else:  # 複数画像（カルーセル）: 1枚ずつ登録してから、まとめる
        children = []
        for i, url in enumerate(urls, 1):
            child = _check(requests.post(f"{base}/{uid}/media", timeout=60, data={
                "image_url": url, "is_carousel_item": "true", "access_token": token,
            }), f"Instagramへの画像登録（{i}枚目）")["id"]
            _ig_wait(base, child, token)
            children.append(child)
        cid = _check(requests.post(f"{base}/{uid}/media", timeout=60, data={
            "media_type": "CAROUSEL", "children": ",".join(children),
            "caption": caption, "access_token": token,
        }), "Instagramへの複数画像のまとめ")["id"]
    _ig_wait(base, cid, token)
    res = _check(requests.post(f"{base}/{uid}/media_publish", timeout=60, data={
        "creation_id": cid, "access_token": token,
    }), "Instagramへの投稿")
    return res["id"]


def _ig_wait(base: str, cid: str, token: str) -> None:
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


def refresh_instagram_token() -> str | None:
    """Instagramの長期トークン（60日有効）を延長する。新しいトークンを返す。"""
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token or _ig_is_facebook(token):  # Facebookページのトークンは期限なしなので延長不要
        return None
    res = _check(requests.get("https://graph.instagram.com/refresh_access_token", timeout=60, params={
        "grant_type": "ig_refresh_token", "access_token": token,
    }), "Instagramトークンの延長")
    return res.get("access_token")
