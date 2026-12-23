#!/usr/bin/env python3
"""紹介ページ（grade<N>/）と sitemap.xml を作る。

使い方: python3 tools/build_site.py
入力: tools/grades.json（学年ごとの値）、tools/templates/*.tmpl、tools/data/grade<N>.json
サポート（index.html）とプライバシーポリシー（privacy/）は手書きのページなので、ここでは触らない。
"""
import html
import json
from pathlib import Path
from string import Template

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
CONFIG = json.loads((TOOLS / "grades.json").read_text("utf-8"))
BASE = CONFIG["base"]

ROW_NAMES = ["あ行", "か行", "さ行", "た行", "な行", "は行", "ま行", "や行", "ら・わ行"]

TOYS = [  # 画像名, 商品名, 幅, 高さ, 無料版でも手に入るか
    ("ufo-catcher", "クレーンゲーム", 468, 640, False),
    ("tabletop-basketball", "卓上バスケット", 480, 392, False),
    ("space-pinball-explorer", "ピンボール・宇宙探検", 480, 392, False),
    ("commuter-train-blue-line", "通勤電車（3種）", 480, 332, False),
    ("pop-it-pastel", "ポップイット・パステル", 480, 347, True),
    ("fluffy-bread", "ふわもち食パン", 480, 398, False),
    ("metal-spinner-emerald-green", "メタルスピナー（4種）", 480, 249, False),
    ("pop-it-heart-special", "ポップイット（ほか2種）", 480, 230, False),
    ("mini-keyboard", "ミニキーボード", 480, 239, True),
]


def katakana(text):
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in text)


def load_kanji(grade):
    kanji = json.loads((TOOLS / f"data/grade{grade}.json").read_text("utf-8"))
    okurigana = {}
    for line in (TOOLS / f"data/grade{grade}-okurigana.txt").read_text("utf-8").splitlines():
        if line and not line.startswith("#"):
            c, stem, tail = line.split()
            okurigana[c, stem] = tail
    for k in kanji:
        k["on"] = [katakana(r) for r, kind in k["r"] if kind == "音"]
        k["kun"] = [(r, okurigana.get((k["c"], r), "")) for r, kind in k["r"] if kind == "訓"]
    return kanji


def stroke_paths(strokes):
    return "".join(f'<path class="stroke" d="{d}"/>' for d in strokes)


def ghost_path(strokes):
    """書き始める前に下にうすく見せるお手本"""
    return f'<path class="ghost" d="{"".join(strokes)}"/>'


def readings_html(k):
    parts = [f'<span class="r"><i>音</i>{r}</span>' for r in k["on"]]
    parts += [f'<span class="r"><i>訓</i>{stem}' + (f"<small>{tail}</small>" if tail else "") + "</span>" for stem, tail in k["kun"]]
    return "".join(parts)


def kanji_sections(kanji, row_starts):
    """学年別漢字配当表の並び（音読みの五十音順）のまま、行の見出しで区切る。row_starts は各行の最初の字"""
    assert kanji[0]["c"] == row_starts[0], "row_starts の最初の字が一覧の先頭と違う"
    groups = {}
    for k in kanji:
        if k["c"] in row_starts:
            name = ROW_NAMES[row_starts.index(k["c"])]
        groups.setdefault(name, []).append(k)
    assert list(groups) == ROW_NAMES[:len(row_starts)], "row_starts の順が一覧の並びと合わない"
    nav, body = [], []
    for i, (name, items) in enumerate(groups.items(), 1):
        nav.append(f'<a href="#row-{i}">{name}</a>')
        cells = "\n".join(
            f'<li><button type="button" data-kanji="{k["c"]}" aria-label="{k["c"]}の書き順を見る">{k["c"]}</button>'
            f'<p>{readings_html(k)}</p><p class="strokes-count">{len(k["s"])}画</p></li>' for k in items)
        body.append(f'<section aria-labelledby="row-{i}"><h2 id="row-{i}">{name}<small>{len(items)}字</small></h2><ul>\n{cells}\n</ul></section>')
    return "\n".join(nav), "\n".join(body)


def picker_html(chars, by_char):
    out = []
    for i, c in enumerate(chars):
        k = by_char[c]
        strokes = html.escape(json.dumps(k["s"], separators=(",", ":")))
        out.append(f'<label><input type="radio" name="stroke-kanji" value="{c}" data-label="「{c}」の書き順（{len(k["s"])}画）" '
                   f'data-strokes="{strokes}"{" checked" if i == 0 else ""}><span>{c}</span></label>')
    return "\n".join(out)


def toys_html():
    out = []
    for image, name, w, h, free in TOYS:
        label = name.replace("・", "・<wbr>").replace("（", "<wbr>（")
        tag = '<span class="tag">無料版でも</span>' if free else ""
        out.append(f'<li class="toy-{image}"><img src="../assets/toys/{image}.webp" width="{w}" height="{h}" alt="" loading="lazy" decoding="async"><p>{label}{tag}</p></li>')
    return "\n".join(out)


def faq_items(v):
    return [
        ("無料でどこまで使えますか？",
         f"ダウンロードは無料で、最初の{v['free_count']}字を学習できます。手書きの判定、書き順のお手本、復習、コイン、おもちゃ（3つ）も無料版で使えます。"),
        ("月額料金はかかりますか？",
         f"かかりません。全機能版は{v['price']}円の買い切りです。一度の購入で{v['kanji_count']}字すべてを学習でき、すべてのおもちゃが対象になります。おもちゃは学習でためたコインと交換します。"),
        ("Apple Pencil は必要ですか？",
         "なくても使えます。指でそのまま書けます。iPad では Apple Pencil にも対応しています。"),
        ("1日にどれくらいの時間がかかりますか？",
         "標準の設定は1日8問で、5分ほどが目安です。設定で6問・8問・12問から選べます。"),
        ("子どもがひとりで購入してしまいませんか？",
         "購入画面は「おうちの方へ」の中にあり、開くには保護者向けの確認が必要です。購入には Apple の確認画面も表示されます。"),
        ("インターネットにつながっていなくても使えますか？",
         "学習はオフラインでできます。購入と購入の復元には通信が必要です。"),
        ("Android でも使えますか？",
         f"いいえ。{v['os']}の iPhone・iPad 専用です。"),
    ]


def json_ld(*items):
    # </script> で閉じられないよう < を避ける
    return "\n".join('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", **i}, ensure_ascii=False).replace("<", "\\u003c") + "</script>" for i in items)


def breadcrumb(*steps):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(steps, 1)]}


def render(template, values):
    return Template((TOOLS / "templates" / template).read_text("utf-8")).substitute(values)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")
    print(path.relative_to(ROOT))


def build_grade(v, grades):
    n = v["grade"]
    url = f"{BASE}grade{n}/"
    kanji = load_kanji(n)
    assert len(kanji) == v["kanji_count"], f"{n}年の字数が違う: {len(kanji)}"
    by_char = {k["c"]: k for k in kanji}
    faq = faq_items(v)
    others = [g for g in grades if g["grade"] != n]
    footer_grades = "".join(f'<a href="{{up}}grade{g["grade"]}/">小学{g["grade"]}年生版</a>' for g in others)
    nav, sections = kanji_sections(kanji, v["row_starts"])
    common = {k: html.escape(str(x)) for k, x in v.items() if not isinstance(x, list)}
    common |= {"base": BASE, "url": url}

    title = f"小学{n}年生の漢字書き取りアプリ｜かんじ日和 {n}年生【広告なし】"
    description = (f"小学{n}年生で習う漢字{v['kanji_count']}字を、書いて覚える iPad・iPhone アプリ。書き順までその場でチェックし、苦手な字はくり返し出題。"
                   f"広告なし、{v['free_count']}字まで無料、全{v['kanji_count']}字は{v['price']}円の買い切りです。")
    app = {"@type": "MobileApplication", "name": v["app_name"], "url": url, "image": f"{url}images/icon.webp", "description": description,
           "applicationCategory": "EducationalApplication", "operatingSystem": v["os"], "inLanguage": "ja", "installUrl": v["store_url"],
           "audience": {"@type": "EducationalAudience", "educationalRole": "student", "audienceType": f"小学{n}年生"},
           "publisher": {"@type": "Organization", "name": "かんじ日和", "url": BASE},
           "offers": [{"@type": "Offer", "name": f"無料版（{v['free_count']}字）", "price": 0, "priceCurrency": "JPY"},
                      {"@type": "Offer", "name": f"全機能版（{v['kanji_count']}字・買い切り）", "price": v["price"], "priceCurrency": "JPY"}]}
    video = {"@type": "VideoObject", "name": f"かんじ日和 {n}年生 紹介動画", "description": "漢字を書いて練習し、コインで3Dおもちゃを集めるまでの流れを紹介します。",
             "thumbnailUrl": f"{url}video/poster-wide.jpg", "contentUrl": f"{url}video/preview-wide.mp4",
             "uploadDate": f"{v['video_date']}T00:00:00+09:00", "duration": v["video_duration"]}
    faq_ld = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    hero = by_char[v["hero_kanji"]]
    write(ROOT / f"grade{n}/index.html", render("landing.tmpl", common | {
        "title": title, "description": description,
        "json_ld": json_ld(app, video, faq_ld, breadcrumb(("かんじ日和", BASE), (f"小学{n}年生版", url))),
        "hero_ghost": ghost_path(hero["s"]), "hero_strokes": stroke_paths(hero["s"]),
        "picker": picker_html(v["picker_kanji"], by_char), "picker_first": v["picker_kanji"][0],
        "picker_strokes": stroke_paths(by_char[v["picker_kanji"][0]]["s"]), "picker_count": len(by_char[v["picker_kanji"][0]]["s"]),
        "toys": toys_html(), "kanji_sample": "".join(f"<span>{k['c']}</span>" for k in kanji),
        "faq": "\n".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>" for q, a in faq),
        "footer_grades": footer_grades.replace("{up}", "../")}))

    kurl = f"{url}kanji/"
    ktitle = f"小学{n}年生で習う漢字一覧 {v['kanji_count']}字（読み・画数・書き順）｜かんじ日和"
    kdesc = (f"小学{n}年生で習う漢字{v['kanji_count']}字の一覧です。音読み・訓読みと画数を五十音順にまとめました。"
             "字を押すと、書き順のアニメーションを1画ずつ確認できます。家庭学習や復習にお使いください。")
    write(ROOT / f"grade{n}/kanji/index.html", render("kanji.tmpl", common | {
        "title": ktitle, "description": kdesc, "kanji_url": kurl, "row_nav": nav, "sections": sections,
        "json_ld": json_ld(breadcrumb(("かんじ日和", BASE), (f"小学{n}年生版", url), ("漢字一覧", kurl))),
        "footer_grades": footer_grades.replace("{up}", "../../")}))
    write(ROOT / f"grade{n}/kanji/strokes.json", json.dumps({k["c"]: k["s"] for k in kanji}, ensure_ascii=False, separators=(",", ":")) + "\n")
    return [(url, v["updated"]), (kurl, v["updated"])]


def main():
    grades = CONFIG["grades"]
    pages = [(BASE, None), (f"{BASE}privacy/", None)]
    for g in grades:
        pages += build_grade(g, grades)
    rows = "\n".join(f"  <url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>" for u, d in pages)
    write(ROOT / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}\n</urlset>\n')


if __name__ == "__main__":
    main()
