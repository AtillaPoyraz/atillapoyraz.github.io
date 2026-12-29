#!/usr/bin/env python3
"""Check the bilingual public portfolio without external network dependencies."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin, unquote
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://atillapoyraz.github.io"
PREFIX = "/portfolio/"
PATHS = (
    PREFIX, PREFIX+"tr/", PREFIX+"resume/", PREFIX+"resume/tr/",
    PREFIX+"case-studies/", PREFIX+"case-studies/tr/",
)
PAIRS = ((PATHS[0],PATHS[1]),(PATHS[2],PATHS[3]),(PATHS[4],PATHS[5]))

class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.meta, self.rels = [], [], {}, []
        self.lang, self.h1, self.title = None, 0, False
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attributes):
        a = dict(attributes)
        if "id" in a: self.ids.append(a["id"])
        if tag == "html": self.lang = a.get("lang")
        if tag == "h1": self.h1 += 1
        if tag == "title": self.title = True
        if tag == "meta": self.meta[a.get("name") or a.get("property")] = a.get("content")
        if tag == "link": self.rels.append(a)
        if tag in ("a", "link") and a.get("href"): self.links.append(a["href"])
        if tag in ("img", "script", "source") and a.get("src"): self.links.append(a["src"])
        if tag == "img" and "alt" not in a: raise AssertionError("image missing alt text")

def file_for(url_path):
    target = (ROOT / unquote(url_path).lstrip("/")).resolve()
    assert target.is_relative_to(ROOT), f"link escapes repository: {url_path}"
    if target.is_dir() or url_path.endswith("/"): target /= "index.html"
    return target

def main():
    pages = {}
    for path in PATHS:
        target = file_for(path)
        assert target.is_file(), f"missing page: {path}"
        page = Page(target.read_text(encoding="utf-8"))
        pages[path] = page
        assert page.lang == ("tr" if path.endswith("/tr/") else "en"), path
        assert page.title and page.h1 == 1, f"title/H1: {path}"
        assert len(page.ids) == len(set(page.ids)), f"duplicate ID: {path}"
        assert any(a.get("rel") == "canonical" and a.get("href") == BASE+path for a in page.rels), f"canonical: {path}"
        for meta in ("description", "viewport", "og:title", "og:description", "og:url", "og:image", "og:locale", "twitter:card", "twitter:title", "twitter:description"):
            assert page.meta.get(meta), f"{path}: missing {meta}"
        assert page.meta["og:url"] == BASE+path, f"og:url: {path}"
        print(f"PASS page metadata: {path}")
    for en,tr in PAIRS:
        expected = {"en": BASE+en, "tr": BASE+tr, "x-default": BASE+en}
        for path in (en,tr):
            actual = {a.get("hreflang"):a.get("href") for a in pages[path].rels if a.get("rel")=="alternate"}
            assert actual == expected, f"incorrect alternate languages: {path} {actual}"
    local_count = 0
    external = set()
    for path,page in pages.items():
        for href in page.links:
            url = urlsplit(urljoin(BASE+path, href))
            if url.scheme not in ("http","https"): continue
            if url.netloc != urlsplit(BASE).netloc:
                external.add(href)
                continue
            target = file_for(url.path)
            assert target.is_file(), f"{path}: missing local target {href}"
            if url.fragment and target.suffix.lower()==".html":
                destination = Page(target.read_text(encoding="utf-8"))
                assert unquote(url.fragment) in destination.ids, f"{path}: broken fragment {href}"
            local_count += 1
    sitemap = ET.parse(ROOT/"portfolio/sitemap.xml")
    urls = {node.text for node in sitemap.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    assert urls == {BASE+p for p in PATHS}, "sitemap does not match portfolio pages"
    assert f"Sitemap: {BASE}/portfolio/sitemap.xml" in (ROOT/"robots.txt").read_text(encoding="utf-8")
    print(f"PASS: {len(pages)} pages, {local_count} internal references, bilingual alternates, sitemap and robots.txt")
    print(f"External references not network-tested: {len(external)}")

if __name__ == "__main__":
    main()
