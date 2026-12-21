"""After each build: write _site/se-search.json, one entry per page, with the page's
title and the visible text of its main content (header, menu and footer left out)."""
import json, pathlib, re
from html.parser import HTMLParser

SITE = pathlib.Path("_site")

class Main(HTMLParser):
    def __init__(self):
        super().__init__(); self.depth = 0; self.skip = 0; self.parts = []; self.title = ""; self.in_title = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title": self.in_title = True
        if tag == "main": self.depth += 1
        elif self.depth and tag in ("script", "style", "header", "footer"): self.skip += 1
        if self.depth and tag in ("p", "li", "h1", "h2", "h3", "div", "br"): self.parts.append(" ")
    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
        if tag == "main": self.depth -= 1
        elif self.depth and tag in ("script", "style", "header", "footer") and self.skip: self.skip -= 1
    def handle_data(self, data):
        if self.in_title: self.title += data
        elif self.depth and not self.skip: self.parts.append(data)

entries = []
for f in sorted(SITE.glob("*.html")):
    if f.name == "search.html": continue
    p = Main(); p.feed(f.read_text(encoding="utf-8"))
    text = re.sub(r"\s+", " ", "".join(p.parts)).strip()
    title = p.title.split("·")[0].strip() or f.stem
    if f.name == "index.html": title = "Home"
    entries.append({"href": f.name, "title": title, "text": text})
(SITE / "se-search.json").write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
print(f"search index: {len(entries)} pages")
