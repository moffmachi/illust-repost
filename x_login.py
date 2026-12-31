"""Xとの連携（最初の1回だけ使います）

パソコンのターミナルで実行すると、ブラウザでXの許可画面が開きます。
「アプリにアクセスを許可」を押すと、GitHubに登録する X_REFRESH_TOKEN が表示されます。

  Mac:     python3 x_login.py
  Windows: py x_login.py

追加のインストールは不要です（Python本体だけで動きます）。
"""
import base64
import getpass
import hashlib
import http.server
import json
import secrets
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

PORT = 8765
REDIRECT_URI = f"http://127.0.0.1:{PORT}/callback"
SCOPES = "tweet.read tweet.write users.read media.write offline.access"

print("Xの開発者画面（console.x.com）の「Keys and tokens」にある OAuth 2.0 の値を入力してください。\n")
client_id = input("Client ID: ").strip()
client_secret = getpass.getpass("Client Secret（入力しても画面には表示されません）: ").strip()

verifier = secrets.token_urlsafe(64)
challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
state = secrets.token_urlsafe(16)
auth_url = "https://x.com/i/oauth2/authorize?" + urllib.parse.urlencode({
    "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT_URI,
    "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
})
result = {}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" not in q:
            self._reply("許可されませんでした。ターミナルを確認してください。")
            result["error"] = q.get("error", ["不明なエラー"])[0]
            return
        if q.get("state", [""])[0] != state:
            self._reply("確認用の値が一致しませんでした。もう一度やり直してください。")
            result["error"] = "state mismatch"
            return
        # 許可コードは30秒で切れるので、すぐにトークンと交換する
        body = urllib.parse.urlencode({
            "grant_type": "authorization_code", "code": q["code"][0], "redirect_uri": REDIRECT_URI,
            "code_verifier": verifier, "client_id": client_id,
        }).encode()
        basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
        req = urllib.request.Request("https://api.x.com/2/oauth2/token", data=body, headers={
            "Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {basic}",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                result.update(json.load(r))
            self._reply("連携できました！このタブは閉じて、ターミナルに戻ってください。")
        except urllib.error.HTTPError as e:
            result["error"] = f"{e.code} {e.read().decode(errors='replace')}"
            self._reply("トークンの取得に失敗しました。ターミナルを確認してください。")
        except (urllib.error.URLError, OSError) as e:
            result["error"] = f"Xに接続できませんでした: {e}"
            self._reply("Xに接続できませんでした。ターミナルを確認してください。")

    def _reply(self, msg):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(f"<p style='font:18px sans-serif;margin:3em'>{msg}</p>".encode())


server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
print("\nブラウザでXの許可画面を開きます。開かない場合は、次のURLをブラウザに貼り付けてください:\n")
print(auth_url + "\n")
webbrowser.open(auth_url)
while not result:
    server.handle_request()

if "refresh_token" in result:
    print("✅ 連携できました。次の文字列を GitHub の Secrets に「X_REFRESH_TOKEN」として登録してください。\n")
    print(result["refresh_token"])
    print("\n（この文字列はパスワードと同じ扱いです。人に見せたり、チャットに貼ったりしないでください）")
else:
    print("❌ 連携に失敗しました:", result.get("error", result))
