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
- `images` の中にサブフォルダを作った場合は `2024/sakura.png` のように書きます
- Xは文字数に上限があるため、長すぎる本文は自動で短くなります

### 画像についての注意

- Instagramに渡すため、**投稿する画像はこのリポジトリ経由で一時的に公開されます**。リポジトリは「Public（公開）」にする必要があり、`images` に入れた画像も見られる状態になります。**原寸の原画ではなく、SNS投稿用のサイズの画像を入れてください**
- Instagramは縦長すぎる画像（4:5より縦長）や横長すぎる画像を受け付けないため、自動で余白を足して収めます。余白の色は `config.yml` の `instagram_padding_color` で変えられます

---

## 最初のセットアップ

### 1. GitHubにリポジトリを作る

1. GitHubで新しいリポジトリを **Public** で作る
2. このフォルダの中身をすべてアップロードする（`.github` フォルダも忘れずに）
3. サンプル画像（`images/sample_*.png`）と `works.csv` のサンプル行は消して、自分の作品に置き換える

### 2. Xのキーを用意する

1. https://console.x.com で開発者アカウントを作り、プロジェクトとアプリを作る
2. アプリの「User authentication settings」で、権限（App permissions）を **Read and write** にする
3. 「Keys and tokens」で次の4つを発行する（**権限を変えた後に**発行し直すこと）
   - API Key / API Key Secret
   - Access Token / Access Token Secret
4. APIクレジットを購入する（投稿1件 $0.015 程度。週2回なら月 $0.15 ほど）

### 3. Instagramのキーを用意する

1. Instagramアプリの設定から、アカウントを **プロアカウント（クリエイター）** に切り替える
2. https://developers.facebook.com でアプリを作り、ユースケースで「Instagram API」（Instagramのコンテンツ管理）を選ぶ
3. 「Instagramログインによる API 設定」の画面で自分のInstagramアカウントを追加し、アクセストークンを発行する
   - 権限は `instagram_business_basic` と `instagram_business_content_publish`
4. 表示される **InstagramのユーザーID** と **アクセストークン** を控える

※ Metaの管理画面は表記がよく変わります。分からない画面があればスクリーンショットを見せてください。

### 4. トークン延長用のGitHubトークンを作る

Instagramのトークンは60日で切れるため、投稿のたびに自動で延長し、GitHubに保存し直します。そのための鍵です。

1. GitHubの Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token
2. 対象リポジトリをこのリポジトリだけにし、Permissions の **Secrets** を **Read and write** にする
3. 有効期限を決めて作成する（期限が来たら作り直して登録し直す）

### 5. GitHubにキーを登録する

リポジトリの Settings → Secrets and variables → Actions → **New repository secret** で、次の7つを登録します。

| 名前 | 中身 |
|---|---|
| `X_API_KEY` | XのAPI Key |
| `X_API_SECRET` | XのAPI Key Secret |
| `X_ACCESS_TOKEN` | XのAccess Token |
| `X_ACCESS_TOKEN_SECRET` | XのAccess Token Secret |
| `IG_USER_ID` | InstagramのユーザーID |
| `IG_ACCESS_TOKEN` | Instagramのアクセストークン |
| `SECRETS_PAT` | 手順4で作ったGitHubトークン |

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
| `.github/workflows/post.yml` | 自動実行のスケジュール |
