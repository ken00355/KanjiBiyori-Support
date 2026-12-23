#!/usr/bin/env python3
"""tools/check_site.py の unittest。一時ディレクトリに小さなサイトを組み立てて検査する。"""

import tempfile
import unittest
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_site import BASE_URL, check  # noqa: E402

ROOT_TITLE = "サポート｜かんじ日和"
ROOT_DESC = "漢字の書き取り練習アプリ「かんじ日和 小学4年生」のサポートページです。"
PRIVACY_TITLE = "プライバシーポリシー｜かんじ日和"
PRIVACY_DESC = "漢字の書き取り練習アプリ「かんじ日和」のプライバシーポリシーです。"
GRADE4_TITLE = "小学4年生の漢字練習アプリ｜かんじ日和"
GRADE4_DESC = (
    "小学4年生で習う漢字202字を、毎日少しずつ練習できる書き取りアプリ"
    "「かんじ日和」の紹介ページです。書き順や形のアドバイスがあり、"
    "楽しみながら続けられます。"
)
KANJI_TITLE = "小学4年生で習う漢字202字の一覧｜かんじ日和"
KANJI_DESC = (
    "書き取り練習アプリ「かんじ日和 小学4年生」で学べる、小学4年生で習う"
    "漢字202字の一覧ページです。読み方と例文を確認して、毎日の練習に"
    "役立ててください。"
)
APPLE_HREF = "https://apps.apple.com/jp/app/id1234567890?pt=123456&amp;ct=web"

ROOT_BODY = """<h1 id="top">かんじ日和 サポート</h1>
<a href="privacy/">プライバシーポリシー</a>
<a href="privacy/index.html?from=root#contact-data">お問い合わせ情報</a>
<a href="./">ホーム</a>
<a href="#top">先頭へ</a>
<a href="assets/%73tyle.css">スタイル</a>
<a href="https://example.com/">外部サイト</a>
<img src="assets/og.png" alt="" width="16" height="16" srcset="assets/og.png 1x, assets/og.png 2x">
"""

PRIVACY_BODY = """<h1>プライバシーポリシー</h1>
<h2 id="contact-data">お問い合わせで受け取る情報</h2>
<a href="../">サポート</a>
<a href="../privacy/">このページ</a>
"""


def _document(title, description, body, head_extra="", *, lang="ja", viewport=True):
    parts = ["<!doctype html>"]
    if lang is None:
        parts.append("<html>")
    else:
        parts.append(f'<html lang="{lang}">')
    parts.append("<head>")
    parts.append('<meta charset="utf-8">')
    if viewport:
        parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    if title is not None:
        parts.append(f"<title>{title}</title>")
    if description is not None:
        parts.append(f'<meta name="description" content="{description}">')
    if head_extra:
        parts.append(head_extra)
    parts.extend(["</head>", "<body>", body, "</body>", "</html>"])
    return "\n".join(parts) + "\n"


def _meta(prop, content):
    return f'<meta property="{prop}" content="{content}">'


def _grade_head(
    canonical,
    *,
    title,
    description,
    image=None,
    url=None,
    og_type="website",
    card="summary",
    include_canonical=True,
    include_og_title=True,
    include_og_description=True,
    include_og_image=True,
    include_og_url=True,
    include_og_type=True,
    include_twitter_card=True,
    ld_json='{"@context": "https://schema.org", "@type": "WebPage"}',
    include_ld=True,
    extra="",
):
    lines = []
    if include_canonical:
        lines.append(f'<link rel="canonical" href="{canonical}">')
    if include_og_title:
        lines.append(_meta("og:title", title))
    if include_og_description:
        lines.append(_meta("og:description", description))
    if include_og_image:
        lines.append(_meta("og:image", image if image is not None else BASE_URL + "assets/og.png"))
    if include_og_url:
        lines.append(_meta("og:url", url if url is not None else canonical))
    if include_og_type:
        lines.append(_meta("og:type", og_type))
    if include_twitter_card:
        lines.append(f'<meta name="twitter:card" content="{card}">')
    if include_ld:
        lines.append(f'<script type="application/ld+json">{ld_json}</script>')
    if extra:
        lines.append(extra)
    return "\n".join(lines)


def _sitemap(locs):
    body = "\n".join(f"  <url><loc>{loc}</loc></url>" for loc in locs)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n"
        "</urlset>\n"
    )


class CheckSiteTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.write("assets/style.css", "body {}\n")
        self.write("assets/og.png", "dummy png\n")
        self.write(
            "index.html",
            _document(
                ROOT_TITLE,
                ROOT_DESC,
                ROOT_BODY,
                '<link rel="stylesheet" href="assets/style.css">',
            ),
        )
        self.write(
            "privacy/index.html",
            _document(
                PRIVACY_TITLE,
                PRIVACY_DESC,
                PRIVACY_BODY,
                '<link rel="stylesheet" href="../assets/style.css">',
            ),
        )
        self.write_grade(
            "grade4/index.html",
            canonical_path="grade4/",
            title=GRADE4_TITLE,
            desc=GRADE4_DESC,
            body_extra='<a href="./kanji/">漢字一覧</a>',
        )
        self.write_grade(
            "grade4/kanji/index.html",
            canonical_path="grade4/kanji/",
            title=KANJI_TITLE,
            desc=KANJI_DESC,
            body_extra='<a href="../">紹介ページ</a>',
        )
        self.write(
            "sitemap.xml",
            _sitemap([BASE_URL, BASE_URL + "privacy/", BASE_URL + "grade4/", BASE_URL + "grade4/kanji/"]),
        )

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_grade(
        self,
        rel,
        *,
        canonical_path="grade4/",
        title=GRADE4_TITLE,
        desc=GRADE4_DESC,
        canonical_url=None,
        og_url=None,
        apple_links=(APPLE_HREF,),
        extra_head="",
        body_extra="",
        **head_kw,
    ):
        canonical = canonical_url if canonical_url is not None else BASE_URL + canonical_path
        url = og_url if og_url is not None else canonical
        head = _grade_head(canonical, title=title, description=desc, url=url, **head_kw)
        if extra_head:
            head = head + "\n" + extra_head
        links = "".join(f'<a href="{href}">App Store</a>' for href in apple_links)
        body = f"<h1>{title}</h1>{links}{body_extra}"
        self.write(rel, _document(title, desc, body, head))

    def assert_error(self, *needles, path=None):
        errors = check(self.root)
        for error in errors:
            if path is not None and f"ERROR {path}:" not in error:
                continue
            if all(needle in error for needle in needles):
                return error
        self.fail(f"該当するエラーがありません: needles={needles} path={path} errors={errors}")

    def assert_no_errors(self):
        errors = check(self.root)
        self.assertEqual(errors, [], f"予期しないエラーがあります: {errors}")

    # --- 正常系 ---

    def test_valid_site_has_no_errors(self):
        self.assert_no_errors()

    def test_excluded_dirs_are_ignored(self):
        self.write("tools/bad.html", "<p>invalid</p>")
        self.write(".git/bad.html", "<p>invalid</p>")
        self.assert_no_errors()

    def test_google_verification_file_is_ignored(self):
        name = "google0123456789abcdef.html"
        self.write(name, f"google-site-verification: {name}")
        self.assert_no_errors()

    def test_google_like_page_is_still_checked(self):
        # 名前が似ていても、中身が違うものやルート以外にあるものは通常のページとして検査する
        self.write("google0123456789abcdef.html", "<p>invalid</p>")
        self.assert_error("title", path="google0123456789abcdef.html")
        self.write("grade4/google01.html", "google-site-verification: google01.html")
        self.assert_error("title", path="grade4/google01.html")

    # --- 1. 相対参照・フラグメント ---

    def test_missing_relative_target(self):
        body = '<h1>見出し</h1><a href="missing.html">なし</a>'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("missing.html", path="index.html")

    def test_missing_srcset_candidate(self):
        body = (
            '<h1>見出し</h1><img src="assets/og.png" srcset="assets/og.png 1x, '
            'assets/missing.png 2x" alt="" width="1" height="1">'
        )
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("assets/missing.png", path="index.html")

    def test_parent_traversal_outside_root_is_error(self):
        body = '<h1>見出し</h1><a href="../../outside.html">外</a>'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("ROOT の外", "outside.html", path="index.html")

    def test_root_absolute_path_is_error(self):
        body = '<h1>見出し</h1><a href="/KanjiBiyori-Support/index.html">絶対</a>'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("絶対パス", path="index.html")

    def test_hash_only_href_is_error(self):
        body = '<h1>見出し</h1><a href="#">空</a>'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("#", path="index.html")

    def test_missing_fragment_id(self):
        body = '<h1>見出し</h1><a href="privacy/#no-such-id">なし</a><a href="#local">なし</a>'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("no-such-id", path="index.html")
        self.assert_error("#local", path="index.html")

    # --- 2. 基本構造 ---

    def test_duplicate_id_is_error(self):
        body = '<h1 id="dup">見出し</h1><p id="dup">重複</p>'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("id", "重複", path="index.html")

    def test_missing_required_head_items(self):
        cases = [
            {"lang": None, "needle": "lang"},
            {"title": None, "needle": "title"},
            {"title": "", "needle": "title"},
            {"description": None, "needle": "description"},
            {"description": "", "needle": "description"},
            {"viewport": False, "needle": "viewport"},
        ]
        for case in cases:
            with self.subTest(case=case["needle"]):
                kwargs = {k: v for k, v in case.items() if k != "needle"}
                title = kwargs.pop("title", ROOT_TITLE)
                description = kwargs.pop("description", ROOT_DESC)
                doc = _document(title, description, "<h1>見出し</h1>", **kwargs)
                self.write("index.html", doc)
                self.assert_error(case["needle"], path="index.html")

    def test_h1_count_must_be_one(self):
        for body in ("<p>h1 なし</p>", "<h1>1</h1><h1>2</h1>"):
            with self.subTest(body=body):
                self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
                self.assert_error("h1", path="index.html")

    def test_img_requires_alt_width_height(self):
        body = '<h1>見出し</h1><img src="assets/og.png">'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body))
        self.assert_error("alt", path="index.html")
        self.assert_error("width", path="index.html")
        self.assert_error("height", path="index.html")

    # --- 3. 外部リソース ---

    def test_external_resources_are_errors(self):
        cases = [
            ("script src", {"body": '<h1>x</h1><script src="https://cdn.example.com/a.js"></script>'}),
            (
                "img src",
                {"body": '<h1>x</h1><img src="https://cdn.example.com/a.png" alt="" width="1" height="1">'},
            ),
            (
                "source srcset",
                {"body": '<h1>x</h1><picture><source srcset="https://cdn.example.com/a.webp 1x"></picture>'},
            ),
            ("iframe src", {"body": '<h1>x</h1><iframe src="//cdn.example.com/embed"></iframe>'}),
            (
                "link stylesheet",
                {"head": '<link rel="stylesheet" href="https://cdn.example.com/a.css">'},
            ),
            (
                "link preload",
                {"head": '<link rel="preload" href="https://cdn.example.com/a.woff2" as="font">'},
            ),
            ("link icon", {"head": '<link rel="icon" href="https://cdn.example.com/favicon.ico">'}),
        ]
        for label, case in cases:
            with self.subTest(label=label):
                body = case.get("body", "<h1>見出し</h1>")
                head = case.get("head", "")
                self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body, head))
                self.assert_error("外部リソース", "cdn.example.com", path="index.html")

    def test_external_anchor_and_canonical_link_are_allowed(self):
        body = '<h1>見出し</h1><a href="https://example.com/page">外部</a>'
        head = '<link rel="canonical" href="https://example.com/page">'
        self.write("index.html", _document(ROOT_TITLE, ROOT_DESC, body, head))
        self.assert_no_errors()

    # --- 4. grade ページ ---

    def test_grade_canonical_mismatch_and_missing(self):
        self.write_grade(
            "grade4/index.html",
            canonical_path="grade4/",
            canonical_url=BASE_URL + "grade4/index.html",
        )
        self.assert_error("canonical", "grade4/index.html", path="grade4/index.html")

        self.write_grade("grade4/index.html", canonical_path="grade4/", include_canonical=False)
        self.assert_error("canonical", path="grade4/index.html")

    def test_grade_required_meta_fields(self):
        flags = [
            ("include_og_title", "og:title"),
            ("include_og_description", "og:description"),
            ("include_og_image", "og:image"),
            ("include_og_url", "og:url"),
            ("include_og_type", "og:type"),
            ("include_twitter_card", "twitter:card"),
        ]
        for flag, key in flags:
            with self.subTest(key=key):
                self.write_grade("grade4/index.html", canonical_path="grade4/", **{flag: False})
                self.assert_error(key, path="grade4/index.html")

    def test_grade_og_url_mismatch(self):
        self.write_grade(
            "grade4/index.html",
            canonical_path="grade4/",
            og_url=BASE_URL + "grade4/other/",
        )
        self.assert_error("og:url", path="grade4/index.html")

    def test_grade_og_image_validation(self):
        for image in (
            BASE_URL + "assets/missing.png",
            "https://example.com/og.png",
        ):
            with self.subTest(image=image):
                self.write_grade("grade4/index.html", canonical_path="grade4/", image=image)
                self.assert_error("og:image", path="grade4/index.html")

    def test_grade_json_ld(self):
        self.write_grade(
            "grade4/index.html",
            canonical_path="grade4/",
            ld_json='{"@context": ',
        )
        self.assert_error("JSON-LD", path="grade4/index.html")

        self.write_grade("grade4/index.html", canonical_path="grade4/", include_ld=False)
        self.assert_error("JSON-LD", path="grade4/index.html")

    def test_grade_apple_links(self):
        self.write_grade("grade4/index.html", canonical_path="grade4/", apple_links=())
        self.assert_error("apps.apple.com", path="grade4/index.html")

        for bad in (
            "https://apps.apple.com/jp/app/id1?pt=123",
            "https://apps.apple.com/jp/app/id1?ct=web",
        ):
            with self.subTest(href=bad):
                self.write_grade(
                    "grade4/index.html",
                    canonical_path="grade4/",
                    apple_links=(APPLE_HREF, bad),
                )
                self.assert_error("apps.apple.com", "pt", "ct", path="grade4/index.html")

    def test_grade_title_and_description_lengths(self):
        self.write_grade("grade4/index.html", canonical_path="grade4/", title="あ" * 61)
        self.assert_error("60", path="grade4/index.html")

        self.write_grade("grade4/index.html", canonical_path="grade4/", desc="い" * 49)
        self.assert_error("50", "160", path="grade4/index.html")

        self.write_grade("grade4/index.html", canonical_path="grade4/", desc="う" * 161)
        self.assert_error("50", "160", path="grade4/index.html")

        # 境界値は通る
        self.write_grade(
            "grade4/index.html",
            canonical_path="grade4/",
            title="え" * 60,
            desc="お" * 50,
        )
        self.assert_no_errors()

        self.write_grade(
            "grade4/index.html",
            canonical_path="grade4/",
            title="か" * 60,
            desc="き" * 160,
        )
        self.assert_no_errors()

    def test_grade_duplicate_title_and_description(self):
        self.write_grade(
            "grade4/kanji/index.html",
            canonical_path="grade4/kanji/",
            title=GRADE4_TITLE,
            desc=KANJI_DESC,
        )
        self.assert_error("title", "重複", path="grade4/kanji/index.html")

        self.write_grade(
            "grade4/kanji/index.html",
            canonical_path="grade4/kanji/",
            title=KANJI_TITLE,
            desc=GRADE4_DESC,
        )
        self.assert_error("description", "重複", path="grade4/kanji/index.html")

    def test_grade_robots_noindex(self):
        self.write_grade(
            "grade4/index.html",
            canonical_path="grade4/",
            extra_head='<meta name="robots" content="noindex, nofollow">',
        )
        self.assert_error("noindex", path="grade4/index.html")

    # --- 5. sitemap.xml ---

    def test_sitemap_missing_with_grade_pages(self):
        (self.root / "sitemap.xml").unlink()
        self.assert_error("sitemap.xml", path="sitemap.xml")

    def test_sitemap_missing_without_grade_pages_is_ok(self):
        (self.root / "sitemap.xml").unlink()
        (self.root / "grade4/index.html").unlink()
        (self.root / "grade4/kanji/index.html").unlink()
        self.assert_no_errors()

    def test_sitemap_invalid_xml(self):
        self.write("sitemap.xml", "<urlset><url>")
        self.assert_error("XML", path="sitemap.xml")

    def test_sitemap_loc_outside_base(self):
        self.write(
            "sitemap.xml",
            _sitemap(
                [
                    BASE_URL,
                    BASE_URL + "privacy/",
                    BASE_URL + "grade4/",
                    BASE_URL + "grade4/kanji/",
                    "https://example.com/page/",
                ]
            ),
        )
        self.assert_error("ベース URL", "example.com", path="sitemap.xml")

    def test_sitemap_loc_not_existing_page(self):
        self.write(
            "sitemap.xml",
            _sitemap(
                [
                    BASE_URL,
                    BASE_URL + "privacy/",
                    BASE_URL + "grade4/",
                    BASE_URL + "grade4/kanji/",
                    BASE_URL + "grade4/missing/",
                ]
            ),
        )
        self.assert_error("実在ページ", "grade4/missing/", path="sitemap.xml")

    def test_sitemap_missing_grade_page_entry(self):
        self.write(
            "sitemap.xml",
            _sitemap([BASE_URL, BASE_URL + "privacy/", BASE_URL + "grade4/"]),
        )
        self.assert_error("grade4/kanji/", "含まれていません", path="sitemap.xml")

    # --- 6. 既存 URL ---

    def test_missing_root_index(self):
        (self.root / "index.html").unlink()
        self.assert_error("ファイルがありません", path="index.html")

    def test_missing_privacy_index(self):
        (self.root / "privacy/index.html").unlink()
        self.assert_error("ファイルがありません", path="privacy/index.html")

    def test_privacy_requires_contact_data_id(self):
        body = '<h1>プライバシーポリシー</h1><h2 id="other">別の見出し</h2>'
        self.write("privacy/index.html", _document(PRIVACY_TITLE, PRIVACY_DESC, body))
        self.assert_error("contact-data", path="privacy/index.html")

    # --- 7. レビューで足した検査 ---

    def test_store_link_must_match_config(self):
        url = "https://apps.apple.com/app/id1?pt=1&ct=other"
        self.write("tools/grades.json", '{"grades": [{"grade": 4, "store_url": "%s"}]}' % url)
        self.assert_error("grades.json と違います", path="grade4/index.html")

    def test_script_data_files_must_exist(self):
        self.write_grade("grade4/index.html", body_extra='<div data-model="car.toymesh"></div><i data-strokes="[1]"></i>')
        self.assert_error("car.toymesh", path="grade4/index.html")
        self.write("grade4/car.toymesh", "x")
        self.assert_no_errors()

    def test_json_ld_local_urls_must_exist(self):
        self.write_grade("grade4/index.html", ld_json='{"video": [{"contentUrl": "%sgrade4/no.mp4"}]}' % BASE_URL)
        self.assert_error("no.mp4", path="grade4/index.html")


if __name__ == "__main__":
    unittest.main()
