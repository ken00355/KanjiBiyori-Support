# かんじ日和 公式サイト

iPad・iPhone 向けアプリ「かんじ日和」の紹介ページと、サポートページ、プライバシーポリシーです。GitHub Pages で公開します。

| URL | ファイル | 作り方 |
| --- | --- | --- |
| `/` サポート | `index.html` | 手書き |
| `/privacy/` プライバシーポリシー | `privacy/index.html` | 手書き |
| `/grade4/` 小学4年生版の紹介 | `grade4/index.html` | 生成 |
| `/grade4/kanji/` 4年生の漢字一覧 | `grade4/kanji/` | 生成 |

`/` と `/privacy/` は App Store とアプリから参照しているので、URL を変えないでください。外部のフォント・スクリプト・アクセス解析・広告は読み込みません。

## 紹介ページを直す

`grade4/` の HTML は直接直さず、もとのファイルを直して作り直します（Python 3 だけで動きます）。

- 文章・構成: `tools/templates/landing.tmpl`、`tools/templates/kanji.tmpl`
- 価格・字数・App Store のリンクなど: `tools/grades.json`
- よくある質問・おもちゃの一覧: `tools/build_site.py`
- 見た目と動き: `assets/site/`（サポートページの `assets/style.css` とは別）

```sh
python3 tools/build_site.py
python3 tools/check_site.py
python3 -m http.server 4173
```

確認は http://localhost:4173/grade4/ で行います。

## 学年を足す

1. `python3 tools/import_app_data.py <アプリのリポジトリ> 3` で読みと筆順を取り込み、`tools/data/grade3-okurigana.txt` に訓読みの送りがなを書く
2. `grade3/images/`（`icon.webp`、`icon-180.png`、`icon-96.png`、`og.jpg`、`write`・`record`・`stamp` の `-ipad.webp` と `-phone.webp`）と `grade3/video/` を置く
3. `tools/grades.json` の `grades` に1件足す（App Store のリンクは学年ごとに用意する）。`row_starts` は配当表の並びで各行の最初にくる字。冒頭の例文と4年生だけの文章はテンプレートで見直す
4. 上の手順で作り直す。学年どうしのリンクと `sitemap.xml` は自動で増える

## ライセンス

漢字の筆順データ（`tools/data/grade*.json`、`grade*/kanji/strokes.json`、各ページの筆順）は [KanjiVG](https://kanjivg.tagaini.net/)（© Ulrich Apel）を変換したもので、[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) で提供します。アプリの画像・動画・3Dモデルは対象外です。
