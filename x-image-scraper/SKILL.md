---
name: x-image-scraper
description: X（Twitter）のポストとリプライから画像をスクレイピングして保存するスキル。XのURL、TwitterのURLを指定して画像を取得したい時、ポストの画像をスクショしたい時、リプライの画像も含めて保存したい時に使用。
---

# X Image Scraper

PlaywrightでX（Twitter）のポストから画像を取得し、指定ディレクトリに保存する。

## 特徴

- **Edit imageビュー方式**: スレッド内の全画像を一括取得
- **最大解像度**: `name=orig` で元画像をダウンロード
- **リプライ対応**: メインポストとリプライの画像を自動取得
- **実画像保存**: スクリーンショットではなく実際の画像ファイルを保存

## ワークフロー

```
1. 初回のみ: ログインスクリプトでXにログイン
2. 画像取得スクリプトでURLと保存先を指定して実行
3. Edit imageビューから全画像URLを取得
4. 最大解像度で画像をダウンロード
```

## セットアップ

```bash
npm install playwright
npx playwright install chromium
```

## ログイン（初回のみ）

Xはボット検出があるため対策が必要。詳細は [references/bot-detection.md](references/bot-detection.md) を参照。

ログインスクリプト: `scripts/login-x.js`

```bash
X_USERNAME=your_name X_PASSWORD=your_pass node scripts/login-x.js
```

または `.env` ファイルを作成:
```bash
export X_USERNAME=your_name
export X_PASSWORD=your_pass
source .env && node scripts/login-x.js
```

## 画像取得

画像取得スクリプト: `scripts/scrape-images.js`

```bash
source .env && node scripts/scrape-images.js
```

※ URL・保存先はスクリプト内で設定

## 保存形式

```
保存先ディレクトリ/
└── YYYY-MM-DD/          # ポストの日付
    ├── image-01.jpg     # 最大解像度の実画像
    ├── image-02.jpg
    └── ...
```

## カスタマイズ

- **URL変更**: `scripts/scrape-images.js` の `POST_URL` 変数
- **保存先変更**: `scripts/scrape-images.js` の `SAVE_BASE_DIR` 変数
- **認証情報**: 環境変数 `X_USERNAME` と `X_PASSWORD` で指定

## 仕組み

1. ポストページにアクセス
2. 画像をクリックしてビューアを開く
3. 「Edit image」ボタンをクリック
4. Edit imageビューではスレッド全体のメディアがDOMにロードされる
5. 全画像URLを取得し、`name=orig` に変換して最大解像度でダウンロード
