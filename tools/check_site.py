#!/usr/bin/env python3
"""静的サイト（GitHub Pages 配信用）の検査スクリプト。

Python 3 標準ライブラリのみを使い、ネットワークにはアクセスしない。
"""

from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

BASE_URL = "https://ken00355.github.io/KanjiBiyori-Support/"
GRADE_DIR_RE = re.compile(r"^grade\d+/")
EXCLUDED_DIRS = {".git", "tools"}
GOOGLE_VERIFICATION_RE = re.compile(r"^google[0-9a-f]+\.html$")

# 外部からの読み込みが禁止されている link の rel
RESOURCE_LINK_RELS = {
    "stylesheet",
    "preload",
    "modulepreload",
    "icon",
    "shortcut",
    "apple-touch-icon",
    "apple-touch-icon-precomposed",
    "mask-icon",
    "manifest",
    "prefetch",
    "font",
    "prerender",
}
# src に外部リソースを書いてはいけない要素
RESOURCE_SRC_TAGS = {
    "script",
    "img",
    "source",
    "video",
    "iframe",
    "audio",
    "embed",
    "track",
    "input",
}


class _PageParser(HTMLParser):
    """1 ページ分のタグ・id・title・script を集めるパーサー。"""

    def __init__(self) -> None:
        # convert_charrefs=True で &amp; などを実体参照としてデコードする
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.ids: list[str] = []
        self.titles: list[str] = []
        self.scripts: list[tuple[dict[str, str], str]] = []
        self._title_buf: list[str] | None = None
        self._script_attrs: dict[str, str] | None = None
        self._script_buf: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_dict: dict[str, str] = {}
        for key, value in attrs:
            key = key.lower()
            value = "" if value is None else value
            attr_dict[key] = value
            if key == "id" and value:
                self.ids.append(value)
        self.tags.append((tag.lower(), attr_dict))
        if tag.lower() == "title":
            self._title_buf = []
        elif tag.lower() == "script":
            self._script_attrs = attr_dict
            self._script_buf = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title" and self._title_buf is not None:
            self.titles.append("".join(self._title_buf))
            self._title_buf = None
        elif tag == "script" and self._script_buf is not None:
            self.scripts.append((self._script_attrs or {}, "".join(self._script_buf)))
            self._script_attrs = None
            self._script_buf = None

    def handle_data(self, data: str) -> None:
        if self._title_buf is not None:
            self._title_buf.append(data)
        if self._script_buf is not None:
            self._script_buf.append(data)

    def finish(self) -> None:
        """閉じタグの無い title / script の内容も取りこぼさない。"""
        if self._title_buf is not None:
            self.titles.append("".join(self._title_buf))
            self._title_buf = None
        if self._script_buf is not None:
            self.scripts.append((self._script_attrs or {}, "".join(self._script_buf)))
            self._script_attrs = None
            self._script_buf = None


@dataclass
class _Page:
    path: Path
    rel: str
    parser: _PageParser


def _parse_html(text: str) -> _PageParser:
    parser = _PageParser()
    parser.feed(text)
    parser.close()
    parser.finish()
    return parser


def _meta_attrs(page: _Page) -> list[dict[str, str]]:
    return [attrs for tag, attrs in page.parser.tags if tag == "meta"]


def _page_title(page: _Page) -> str:
    for raw in page.parser.titles:
        title = " ".join(raw.split())
        if title:
            return title
    return ""


def _page_description(page: _Page) -> str:
    for attrs in _meta_attrs(page):
        if attrs.get("name", "").strip().lower() == "description":
            return attrs.get("content", "").strip()
    return ""


def _page_url(rel: str) -> str:
    """ページの相対パスから公開 URL を作る（index.html は末尾スラッシュ）。"""
    if rel == "index.html":
        return BASE_URL
    if rel.endswith("/index.html"):
        directory = rel[: -len("index.html")]
        return BASE_URL + directory
    return BASE_URL + rel


def _iter_srcset(value: str):
    """srcset 属性から URL だけを取り出す（記述子と data: のカンマに対応）。"""
    s = value
    i = 0
    n = len(s)
    while i < n:
        while i < n and (s[i].isspace() or s[i] == ","):
            i += 1
        if i >= n:
            break
        start = i
        if s[i : i + 5].lower() == "data:":
            # data URL はカンマを含むので空白までを 1 つの URL とみなす
            while i < n and not s[i].isspace():
                i += 1
        else:
            while i < n and not s[i].isspace() and s[i] != ",":
                i += 1
        url = s[start:i]
        while i < n and s[i] != ",":
            i += 1
        if url:
            yield url


def _is_external(raw: str) -> bool:
    s = raw.strip()
    if s.startswith("//"):
        return True
    scheme = urlsplit(s).scheme.lower()
    return scheme in {"http", "https", "ftp"}


def _error(errors: list[str], path: str, message: str) -> None:
    errors.append(f"ERROR {path}: {message}")


def _discover(root_abs: Path) -> tuple[list[_Page], list[str]]:
    pages: list[_Page] = []
    errors: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root_abs):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        for name in sorted(filenames):
            if not name.endswith(".html"):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(root_abs).as_posix()
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                _error(errors, rel, f"ファイルを読めません: {exc}")
                continue
            # Google Search Console の所有権確認用ファイル（ルート直下、決まった1行だけ）はページではない
            if GOOGLE_VERIFICATION_RE.match(rel) and text.strip() == f"google-site-verification: {rel}":
                continue
            pages.append(_Page(path, rel, _parse_html(text)))
    pages.sort(key=lambda p: p.rel)
    return pages, errors


def _check_reference(
    page: _Page,
    raw: str,
    root_abs: Path,
    errors: list[str],
    ids_cache: dict[Path, set[str]],
) -> None:
    """相対参照（href/src/srcset/poster の 1 件）を検査する。"""
    s = raw.strip()
    if s == "#":
        _error(errors, page.rel, "参照先が # だけになっています")
        return
    if s.startswith("//"):
        # 外部オリジン。存在確認の対象外（リソースなら別途チェックする）
        return
    parts = urlsplit(s)
    if parts.scheme:
        # mailto:, tel:, data:, http(s): などは存在確認しない
        return
    raw_path = parts.path
    decoded = unquote(raw_path)
    if raw_path.startswith("/") or decoded.startswith("/"):
        _error(errors, page.rel, f"/ で始まる絶対パスは使えません: {raw}")
        return

    if decoded == "":
        target = page.path.resolve()
    else:
        target = (page.path.parent / decoded).resolve()
    try:
        target.relative_to(root_abs)
    except ValueError:
        _error(errors, page.rel, f"ROOT の外を指しています: {raw}")
        return

    if decoded.endswith("/") or target.is_dir():
        target = (target / "index.html").resolve()
        try:
            target.relative_to(root_abs)
        except ValueError:
            _error(errors, page.rel, f"ROOT の外を指しています: {raw}")
            return

    if not target.is_file():
        _error(errors, page.rel, f"参照先がありません: {raw}")
        return

    if parts.fragment:
        if target.suffix.lower() != ".html":
            _error(errors, page.rel, f"フラグメント先が HTML ではありません: {raw}")
            return
        key = target.resolve()
        if key not in ids_cache:
            try:
                text = key.read_text(encoding="utf-8", errors="replace")
                ids_cache[key] = set(_parse_html(text).ids)
            except OSError:
                ids_cache[key] = set()
        fragment = unquote(parts.fragment)
        if fragment not in ids_cache[key]:
            _error(errors, page.rel, f"フラグメント先の id がありません: {raw}")


def _check_links(page: _Page, root_abs: Path, errors: list[str], ids_cache: dict[Path, set[str]]) -> None:
    """全ページ: 相対参照の実在確認と絶対パス・フラグメント検査。"""
    for _tag, attrs in page.parser.tags:
        if "href" in attrs:
            _check_reference(page, attrs["href"], root_abs, errors, ids_cache)
        if "src" in attrs:
            _check_reference(page, attrs["src"], root_abs, errors, ids_cache)
        if "poster" in attrs:
            _check_reference(page, attrs["poster"], root_abs, errors, ids_cache)
        # スクリプトが読み込むデータ（筆順・3Dモデル）。data-strokes はパスのときだけ
        for name in ("data-model", "data-strokes"):
            if attrs.get(name, "").strip() and not attrs[name].lstrip().startswith("["):
                _check_reference(page, attrs[name], root_abs, errors, ids_cache)
        if "srcset" in attrs:
            for url in _iter_srcset(attrs["srcset"]):
                _check_reference(page, url, root_abs, errors, ids_cache)


def _check_external_loads(page: _Page, errors: list[str]) -> None:
    """全ページ: 外部オリジンからのリソース読み込みを禁止する。"""
    for tag, attrs in page.parser.tags:
        candidates: list[str] = []
        if tag in RESOURCE_SRC_TAGS and "src" in attrs:
            candidates.append(attrs["src"])
        if tag == "video" and "poster" in attrs:
            candidates.append(attrs["poster"])
        if tag == "object" and "data" in attrs:
            candidates.append(attrs["data"])
        if "srcset" in attrs:
            candidates.extend(_iter_srcset(attrs["srcset"]))
        if tag == "link":
            rels = set(attrs.get("rel", "").lower().split())
            if rels & RESOURCE_LINK_RELS:
                if "href" in attrs:
                    candidates.append(attrs["href"])
                if "imagesrcset" in attrs:
                    candidates.extend(_iter_srcset(attrs["imagesrcset"]))
        for raw in candidates:
            if _is_external(raw):
                _error(errors, page.rel, f"外部リソースを読み込んでいます: {raw.strip()}")


def _check_basic(page: _Page, errors: list[str]) -> None:
    """全ページ: 基本メタデータ・id 重複・h1・img 属性。"""
    tags = page.parser.tags

    html_attrs = [attrs for tag, attrs in tags if tag == "html"]
    if not html_attrs or not html_attrs[0].get("lang", "").strip():
        _error(errors, page.rel, "<html> に lang がありません")

    if not _page_title(page):
        _error(errors, page.rel, "<title> がありません")

    if not any(
        attrs.get("name", "").strip().lower() == "description"
        and attrs.get("content", "").strip()
        for attrs in _meta_attrs(page)
    ):
        _error(errors, page.rel, "meta description がありません")

    viewport_ok = any(
        attrs.get("name", "").strip().lower() == "viewport"
        and attrs.get("content", "").strip()
        for attrs in _meta_attrs(page)
    )
    if not viewport_ok:
        _error(errors, page.rel, "meta viewport がありません")

    h1_count = sum(1 for tag, _attrs in tags if tag == "h1")
    if h1_count != 1:
        _error(errors, page.rel, f"h1 が 1 つではありません（{h1_count} 個）")

    seen: set[str] = set()
    reported: set[str] = set()
    for value in page.parser.ids:
        if value in seen and value not in reported:
            reported.add(value)
            _error(errors, page.rel, f"id が重複しています: {value}")
        seen.add(value)

    for tag, attrs in tags:
        if tag != "img":
            continue
        src = attrs.get("src", "")
        label = f"img(src={src})" if src else "img"
        if "alt" not in attrs:
            _error(errors, page.rel, f"{label} に alt 属性がありません")
        for dim in ("width", "height"):
            if dim not in attrs or not attrs[dim].strip():
                _error(errors, page.rel, f"{label} に {dim} 属性がありません")


def _meta_content(page: _Page, key: str) -> str | None:
    """meta の property/name が key のものを探し、content を返す。"""
    for attrs in _meta_attrs(page):
        for attr in ("property", "name"):
            if attrs.get(attr, "").strip().lower() == key:
                return attrs.get("content", "").strip()
    return None


def _local_urls(data):
    """JSON-LD の中の、このサイトを指す URL を集める。"""
    if isinstance(data, dict):
        data = list(data.values())
    if isinstance(data, list):
        return [url for item in data for url in _local_urls(item)]
    return [data] if isinstance(data, str) and data.startswith(BASE_URL) else []


def _store_url(root_abs: Path, rel: str) -> str | None:
    """tools/grades.json に書いた、その学年の App Store のリンク。ファイルがなければ None。"""
    config = root_abs / "tools" / "grades.json"
    if not config.is_file():
        return None
    for grade in json.loads(config.read_text(encoding="utf-8"))["grades"]:
        if rel.startswith(f"grade{grade['grade']}/"):
            return grade["store_url"]
    return None


def _check_grade_page(
    page: _Page,
    root_abs: Path,
    errors: list[str],
    titles_seen: dict[str, str],
    descriptions_seen: dict[str, str],
) -> None:
    """grade<数字>/ 配下のページだけに適用する SEO・構造化データ検査。"""
    tags = page.parser.tags
    expected_url = _page_url(page.rel)

    # canonical
    canonicals = [
        attrs.get("href", "").strip()
        for tag, attrs in tags
        if tag == "link" and "canonical" in attrs.get("rel", "").lower().split()
    ]
    canonical_value: str | None = None
    if not canonicals:
        _error(errors, page.rel, "link rel=canonical がありません")
    else:
        canonical_value = canonicals[0]
        for href in canonicals:
            if href != expected_url:
                _error(errors, page.rel, f"canonical が一致しません: {href}")

    # OGP・Twitter Card
    required_meta = (
        "og:title",
        "og:description",
        "og:image",
        "og:url",
        "og:type",
        "twitter:card",
    )
    meta_values: dict[str, str] = {}
    for key in required_meta:
        value = _meta_content(page, key)
        meta_values[key] = value or ""
        if not value:
            _error(errors, page.rel, f"{key} がありません")

    og_url = meta_values["og:url"]
    if og_url:
        compare_to = canonical_value if canonical_value is not None else expected_url
        if og_url != compare_to:
            _error(errors, page.rel, f"og:url が canonical と一致しません: {og_url}")

    og_image = meta_values["og:image"]
    if og_image:
        if not og_image.startswith(BASE_URL):
            _error(errors, page.rel, f"og:image がベース URL 以下ではありません: {og_image}")
        else:
            rem = og_image[len(BASE_URL) :]
            rem = rem.split("#", 1)[0].split("?", 1)[0]
            rem_decoded = unquote(rem)
            target = (root_abs / rem_decoded).resolve()
            try:
                target.relative_to(root_abs)
            except ValueError:
                _error(errors, page.rel, f"og:image が ROOT の外を指しています: {og_image}")
            else:
                if not target.is_file() or rem_decoded.endswith("/"):
                    _error(errors, page.rel, f"og:image のファイルがありません: {og_image}")

    # JSON-LD
    ld_scripts = [
        text
        for attrs, text in page.parser.scripts
        if attrs.get("type", "").split(";")[0].strip().lower() == "application/ld+json"
    ]
    if not ld_scripts:
        _error(errors, page.rel, "JSON-LD（application/ld+json）の script がありません")
    for index, text in enumerate(ld_scripts, start=1):
        try:
            data = json.loads(text)
        except ValueError as exc:
            _error(errors, page.rel, f"JSON-LD が JSON として読めません（{index} 個目）: {exc}")
            continue
        for url in _local_urls(data):
            target = root_abs / unquote(url[len(BASE_URL):].split("#", 1)[0].split("?", 1)[0])
            if not (target / "index.html" if target.is_dir() else target).is_file():
                _error(errors, page.rel, f"JSON-LD の URL に対応するファイルがありません: {url}")

    # App Store リンク
    apple_links: list[str] = []
    for tag, attrs in tags:
        if tag != "a" or "href" not in attrs:
            continue
        href = attrs["href"].strip()
        try:
            host = urlsplit(href).hostname
        except ValueError:
            host = None
        if host and host.lower() == "apps.apple.com":
            apple_links.append(href)
    if not apple_links:
        _error(errors, page.rel, "apps.apple.com へのリンクがありません")
    expected_store = _store_url(root_abs, page.rel)
    for href in apple_links:
        if expected_store and href != expected_store:
            _error(errors, page.rel, f"App Store のリンクが tools/grades.json と違います: {href}")
        query = parse_qs(urlsplit(href).query, keep_blank_values=True)
        has_pt = any(v.strip() for v in query.get("pt", []))
        has_ct = any(v.strip() for v in query.get("ct", []))
        if not (has_pt and has_ct):
            _error(
                errors,
                page.rel,
                f"apps.apple.com のリンクに pt= と ct= のクエリがありません: {href}",
            )

    # title・description の長さと重複
    title = _page_title(page)
    if title:
        if len(title) > 60:
            _error(errors, page.rel, f"title が 60 文字以内ではありません（{len(title)} 文字）")
        if title in titles_seen:
            _error(
                errors,
                page.rel,
                f"title が他のページと重複しています（{titles_seen[title]} と同じ）",
            )
        else:
            titles_seen[title] = page.rel

    description = _page_description(page)
    if description:
        if not 50 <= len(description) <= 160:
            _error(
                errors,
                page.rel,
                f"description が 50〜160 文字ではありません（{len(description)} 文字）",
            )
        if description in descriptions_seen:
            _error(
                errors,
                page.rel,
                f"description が他のページと重複しています（{descriptions_seen[description]} と同じ）",
            )
        else:
            descriptions_seen[description] = page.rel

    # robots noindex
    for attrs in _meta_attrs(page):
        if attrs.get("name", "").strip().lower() in {"robots", "googlebot"}:
            tokens = [t for t in re.split(r"[,\s]+", attrs.get("content", "").lower()) if t]
            if "noindex" in tokens:
                _error(errors, page.rel, "robots に noindex が指定されています")


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _check_sitemap(root_abs: Path, pages: list[_Page], errors: list[str]) -> None:
    """sitemap.xml の XML・loc の妥当性・grade ページの網羅を検査する。"""
    grade_pages = [p for p in pages if GRADE_DIR_RE.match(p.rel)]
    sitemap_path = root_abs / "sitemap.xml"

    if not sitemap_path.is_file():
        if grade_pages:
            _error(errors, "sitemap.xml", "grade ページがあるのに sitemap.xml がありません")
        return

    try:
        tree = ET.parse(sitemap_path)
    except (ET.ParseError, OSError) as exc:
        _error(errors, "sitemap.xml", f"XML として読めません: {exc}")
        return
    sitemap_root = tree.getroot()

    pages_by_path = {page.path.resolve(): page for page in pages}
    located: set[Path] = set()
    for elem in sitemap_root.iter():
        if _local_name(elem.tag) != "loc":
            continue
        loc = (elem.text or "").strip()
        if not loc.startswith(BASE_URL):
            _error(errors, "sitemap.xml", f"loc がベース URL 以下ではありません: {loc}")
            continue
        rem = loc[len(BASE_URL) :]
        rem = rem.split("#", 1)[0].split("?", 1)[0]
        rem_decoded = unquote(rem)
        if rem_decoded == "" or rem_decoded.endswith("/"):
            path_str = rem_decoded + "index.html"
        else:
            path_str = rem_decoded
        target = (root_abs / path_str).resolve()
        try:
            target.relative_to(root_abs)
        except ValueError:
            _error(errors, "sitemap.xml", f"loc が ROOT の外を指しています: {loc}")
            continue
        if target.is_dir():
            target = (target / "index.html").resolve()
            try:
                target.relative_to(root_abs)
            except ValueError:
                _error(errors, "sitemap.xml", f"loc が ROOT の外を指しています: {loc}")
                continue
        page = pages_by_path.get(target)
        if page is None:
            _error(errors, "sitemap.xml", f"loc が実在ページに対応しません: {loc}")
        else:
            located.add(page.path.resolve())

    for page in grade_pages:
        if page.path.resolve() not in located:
            _error(
                errors,
                "sitemap.xml",
                f"grade ページが含まれていません: {_page_url(page.rel)}",
            )


def _check_required_pages(root_abs: Path, pages: list[_Page], errors: list[str]) -> None:
    """既存 URL 維持のため index.html と privacy/index.html の存在・id を確認する。"""
    index_path = root_abs / "index.html"
    if not index_path.is_file():
        _error(errors, "index.html", "ファイルがありません")

    privacy_path = root_abs / "privacy" / "index.html"
    if not privacy_path.is_file():
        _error(errors, "privacy/index.html", "ファイルがありません")
        return
    privacy_page = next((p for p in pages if p.path.resolve() == privacy_path.resolve()), None)
    if privacy_page is not None:
        ids = set(privacy_page.parser.ids)
    else:
        try:
            text = privacy_path.read_text(encoding="utf-8", errors="replace")
            ids = set(_parse_html(text).ids)
        except OSError:
            ids = set()
    if "contact-data" not in ids:
        _error(errors, "privacy/index.html", 'id="contact-data" がありません')


def _inspect(root: Path) -> tuple[list[_Page], list[str]]:
    root_abs = root.resolve()
    if not root_abs.is_dir():
        return [], [f"ERROR {root}: ディレクトリがありません"]

    pages, errors = _discover(root_abs)
    ids_cache: dict[Path, set[str]] = {
        page.path.resolve(): set(page.parser.ids) for page in pages
    }

    titles_seen: dict[str, str] = {}
    descriptions_seen: dict[str, str] = {}
    for page in pages:
        _check_links(page, root_abs, errors, ids_cache)
        _check_external_loads(page, errors)
        _check_basic(page, errors)
        if GRADE_DIR_RE.match(page.rel):
            _check_grade_page(page, root_abs, errors, titles_seen, descriptions_seen)

    _check_sitemap(root_abs, pages, errors)
    _check_required_pages(root_abs, pages, errors)
    return pages, errors


def check(root: Path) -> list[str]:
    """ROOT 以下の静的サイトを検査し、問題を `ERROR path: message` の一覧で返す。"""
    _pages, errors = _inspect(Path(root))
    return errors


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        root = Path(argv[0])
    else:
        root = Path(__file__).resolve().parent.parent
    pages, errors = _inspect(root)
    for line in errors:
        print(line)
    if errors:
        return 1
    print(f"OK {len(pages)} ページ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
