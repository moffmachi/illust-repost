# 過去作 自動投稿ツール

`images` フォルダのイラストから1枚を選び、**毎週 水曜・日曜の20時ごろ**に X と Instagram へ自動で投稿します。
動かすのは GitHub Actions なので、パソコンの電源を入れておく必要はありません。

## 作品の選び方

1. 「投稿する」欄が × の作品と、`cooldown_days`（初期値120日）以内に投稿した作品は候補から外します
2. 季節タグの付いた作品は、その季節の期間だけ候補になります（7月にクリスマスの絵は出ません）
3. 季節の期間中は「季節もの → 通常 → 季節もの…」と交互に出します（`config.yml` で毎回季節ものにも変えられます）
4. それ以外は「まだ一度も投稿していない作品 → 最後の投稿が一番古い作品」の順に出します
5. 全作品が再投稿禁止期間に入った場合は、一番前に投稿した作品を出します

## ふだんの使い方

| やりたいこと | やり方 |
|---|---|
| 作品を追加する | `images` フォルダに画像を入れる（PNG / JPG / WebP）。次の投稿時に作品リストへ自動で追加されます |
| 複数の画像をまとめて投稿する | `images` の中にフォルダを作り、まとめたい画像を入れる（下記） |
| 本文・ハッシュタグ・季節を設定する | `works.csv` を編集する（下記） |
| 一時的に投稿しない作品を作る | `works.csv` の「投稿する」欄を `×` にする |
| 季節や期間を変える・増やす | `config.yml` の `seasons` を編集する |
| 投稿の曜日・時刻を変える | `.github/workflows/post.yml` の `cron` を編集する |

### works.csv（作品リスト）

Googleスプレッドシートや Numbers で開いて編集し、CSV（UTF-8）で保存し直せます。

| ファイル名 | 本文 | Xハッシュタグ | Instagramハッシュタグ | 季節 | 投稿する |
|---|---|---|---|---|---|
| sakura.png | 春の過去作です🌸 | #イラスト | #イラスト #illustration #桜 | 桜 | ○ |
| xmas.png | メリークリスマス🎄 | #イラスト | #イラスト #クリスマス | クリスマス | ○ |
| girl.png | （空欄なら config.yml のいつもの本文） | #イラスト | #イラスト | （空欄＝通年） | ○ |

- 季節は `config.yml` にある名前を書きます。複数あるときは `正月、冬` のように区切ります
- フォルダの作品は `夏の連作/` のように、名前の最後に `/` を付けて書きます（自動追加でもこの形になります）
- Xは文字数に上限があるため、長すぎる本文は自動で短くなります

### 複数の画像をまとめて投稿する

`images` の直下にフォルダを作って画像を入れると、そのフォルダが「まとめて投稿する1作品」になります。

```
images/
├── sakura.png          ← 1枚で投稿
├── xmas.png            ← 1枚で投稿
└── 夏の連作/            ← 中の画像をまとめて1回で投稿
    ├── 01.png
    ├── 02.png
    └── 03.png
```

- 画像は **ファイル名の順** に並びます。順番を決めたいときは `01_`、`02_` のように番号を付けてください
- 1回に投稿できる枚数は **Xが4枚まで、Instagramが10枚まで** です。それより多い場合は、名前順で先頭から上限の枚数までを投稿します
- Instagramの複数画像投稿は、全部の画像が1枚目と同じ比率になります。比率の違う画像は、切り抜かずに余白を足してそろえます
- 作品リスト・季節・再投稿禁止期間などは、フォルダ単位で1作品として扱います
- フォルダの中にさらにフォルダを作っても、その中の画像は使われません

### 画像についての注意

- Instagramに渡すため、**投稿する画像はこのリポジトリ経由で一時的に公開されます**。リポジトリは「Public（公開）」にする必要があり、`images` に入れた画像も見られる状態になります。**原寸の原画ではなく、SNS投稿用のサイズの画像を入れてください**
- Instagramは縦長すぎる画像（4:5より縦長）や横長すぎる画像を受け付けないため、自動で余白を足して収めます。余白の色は `config.yml` の `instagram_padding_color` で変えられます

---

## 最初のセットアップ

### 1. GitHubにリポジトリを作る

1. GitHubで新しいリポジトリを **Public** で作る
2. このフォルダの中身をすべてアップロードする（`.github` フォルダも忘れずに）
3. サンプル画像（`images/sample_*.png`）と `works.csv` のサンプル行は消して、自分の作品に置き換える

### 2. Xの準備

Xは2026年12月から、新しく作るアプリでは OAuth 2.0 という方式しか使えません。このツールはその方式に対応しています。

1. https://console.x.com にXアカウントでログインし、開発者規約に同意する
2. 「Apps」→「Create App」でアプリを作る
   - 名前と説明（例：「自分の過去イラストを定期投稿するための個人用ツール」）を入力
   - API access は **Pay Per Use** / **Production** を選ぶ
3. アプリの「User authentication settings」（認証設定）を開き、次のように設定して保存する
   - App permissions：**Read and write**
   - Type of App：**Web App, Automated App or Bot**
   - Callback URI / Redirect URL：`http://127.0.0.1:8765/callback`
   - Website URL：自分のサイトやSNSのURL
4. 「Keys and tokens」の **OAuth 2.0 Client ID and Client Secret** を控える（Secretは一度しか表示されません）
5. 「Billing」などからAPIクレジットを購入する（最低額でOK。投稿1件 $0.015）
6. パソコンで `x_login.py` を実行して、自分のXアカウントと連携する
   - Mac：ターミナルでこのフォルダに移動し `python3 x_login.py`
   - Windows：python.org からPythonを入れ、`py x_login.py`
   - Client ID と Client Secret を入力 → ブラウザで「許可」→ 表示された **X_REFRESH_TOKEN** を控える

### 3. Instagramの準備

2026年以降に作ったMetaのアプリでは「Instagramログイン」の方式が使えないため、**Facebookページ経由**で接続します。この方式のトークンは期限がなく、更新の手間もありません。

**3-1. InstagramとFacebookページをつなぐ**
1. Instagramを **プロアカウント（クリエイター）** にし、公開アカウントにしておく
2. Facebookページを用意する（無ければ Facebook →「ページ」→「新しいページを作成」。作家名のページで大丈夫です）
3. Facebookページの「設定」→「リンク済みのアカウント」（または「Instagram」）→ Instagramアカウントを接続する

**3-2. Metaのアプリを用意する**
1. https://developers.facebook.com のアプリで、ユースケース「Instagramでのメッセージとコンテンツを管理」→「カスタマイズ」を開く
2. **「Facebookログインによる API設定」** を選び、画面の案内に沿って進める
3. 「アクセス許可と機能」で、次を「追加」しておく：`instagram_basic`、`instagram_content_publish`、`pages_show_list`、`pages_read_engagement`、`business_management`

**3-3. トークンを取る（グラフAPIエクスプローラ）**
1. https://developers.facebook.com/tools/explorer/ を開く
2. 右側の「Metaアプリ」で自分のアプリを選び、「ユーザーまたはページ」は「ユーザートークン」にする
3. 「アクセス許可」に 3-2 の5つを追加し、「Generate Access Token」を押す
4. ログイン画面で、つないだFacebookページとInstagramアカウントを選んで許可する
5. 表示されたトークンの左の「ⓘ」→「アクセストークンツールで開く」→ 下の **「アクセストークンを延長」** を押し、出てきた長いトークンをコピーする
6. エクスプローラに戻り、トークン欄にそのトークンを貼る。上の入力欄に
   `me/accounts?fields=name,access_token,instagram_business_account` と入れて「送信」
7. 結果のうち、自分のページの
   - `access_token` → **IG_ACCESS_TOKEN**（`EAA` で始まる長い文字列）
   - `instagram_business_account` の `id` → **IG_USER_ID**
8. 確認：アクセストークンデバッガー（https://developers.facebook.com/tools/debug/accesstoken/ ）に IG_ACCESS_TOKEN を貼り、「有効期限」が **「受け取りません」（Never）** になっていればOK

※ Metaの管理画面は表記がよく変わります。分からない画面があればスクリーンショットを見せてください。

### 4. トークン保存用のGitHubトークンを作る

Xのトークンは投稿のたびに新しくなるため、ツールがGitHubに自動で保存し直します。そのための鍵です。**これが無いとXの投稿が2回目以降止まります。**

1. GitHubの Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token
2. 対象リポジトリをこのリポジトリだけにし、Permissions の **Secrets** を **Read and write** にする
3. 有効期限を決めて作成する（期限が来たら作り直して登録し直す）

### 5. GitHubにキーを登録する

リポジトリの Settings → Secrets and variables → Actions → **New repository secret** で、次を登録します。

| 名前 | 中身 |
|---|---|
| `X_CLIENT_ID` | XのOAuth 2.0 Client ID |
| `X_CLIENT_SECRET` | XのOAuth 2.0 Client Secret |
| `X_REFRESH_TOKEN` | x_login.py で表示された文字列 |
| `IG_ACCESS_TOKEN` | Facebookページのアクセストークン（手順3-3の7） |
| `IG_USER_ID` | InstagramのユーザーID（手順3-3の7。省略可） |
| `SECRETS_PAT` | 手順4で作ったGitHubトークン |

`X_REFRESH_TOKEN` は一度使うと古いものが無効になります。登録したら、x_login.py はもう実行しなくて大丈夫です（実行し直した場合は、新しい値で登録し直してください）。

### 6. 試しに動かす

1. リポジトリの **Actions** タブ →「過去作の自動投稿」→ **Run workflow**
2. mode を **dry-run** にして実行すると、選ばれる作品と本文がログに出ます（投稿はされません）
3. 問題なければ mode を **post** にして1回実行し、実際に投稿されるか確認する
4. あとは毎週 水曜・日曜に自動で動きます

投稿に失敗すると、GitHubから登録メールアドレスに通知が届きます。

---

## 投稿時刻の考え方

初期値の「水曜・日曜の20時ごろ」は、一般的な調査で反応が集まりやすい時間帯（平日夜・週末夜）から選んだ出発点です。
1〜2か月続けたら、XのアナリティクスとInstagramのインサイトで反応の良い曜日・時間を確かめて調整してください。

`.github/workflows/post.yml` の時刻は **UTC（日本時間 − 9時間）** で書きます。

```
- cron: "45 10 * * 0,3"
#        分 時          曜日（0=日 1=月 2=火 3=水 4=木 5=金 6=土）
# → 日本時間 19:45 に起動（GitHubの混雑で少し遅れて20時前後に投稿）
```

例：金曜と日曜の21時ごろにしたい → `"45 11 * * 0,5"`

## パソコンで試す（任意）

Pythonが入っていれば、投稿予定の試算ができます（実際には投稿しません）。

```
pip install -r requirements.txt
python src/main.py preview --count 10
python src/main.py preview --date 2027-03-01 --count 10   # 3月からの予定
```

## ファイルの中身

| ファイル | 役割 |
|---|---|
| `images/` | 投稿するイラスト |
| `works.csv` | 作品リスト（本文・ハッシュタグ・季節） |
| `config.yml` | 設定（再投稿禁止日数・季節の期間など） |
| `data/history.json` | 投稿履歴（自動で更新。手で消すと「未投稿」扱いに戻ります） |
| `public_media/` | Instagram用に一時公開する画像（自動で作成・削除） |
| `src/` | プログラム本体 |
| `x_login.py` | Xとの連携（最初の1回だけパソコンで実行） |
| `.github/workflows/post.yml` | 自動実行のスケジュール |
