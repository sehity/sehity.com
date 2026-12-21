"""Build the 'Recent reading' list on the landing page from the IMBEP Zotero group.

Picks the most recently added references and the references whose PDFs carry the
most annotations (highlights, underlines, comments), formats them in APA 7 via the
Zotero web API and writes them to _primer.md. Without an API key, or if Zotero
cannot be reached, the existing _primer.md is left unchanged.
"""
import collections
import json
import os
import sys
import urllib.parse
import urllib.request

GROUP = "256885"
N_RECENT = 4
N_ANNOTATED = 3
API = f"https://api.zotero.org/groups/{GROUP}"
KEY = os.environ.get("ZOTERO_API_KEY", "").strip()
OUT = "_primer.md"


def get(path, **params):
    url = f"{API}/{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Zotero-API-Version": "3", "Zotero-API-Key": KEY})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r), r.headers


def has_doi(item):
    return bool(item.get("data", {}).get("DOI", "").strip())


def recent_items():
    items, _ = get("items/top", sort="dateAdded", direction="desc", limit=50, format="json")
    return [i for i in items if has_doi(i)]


def annotation_counts():
    counts, start = collections.Counter(), 0
    while start < 5000:
        batch, headers = get("items", itemType="annotation", limit=100, start=start, format="json")
        for a in batch:
            parent = a.get("data", {}).get("parentItem")
            if parent:
                counts[parent] += 1
        total = int(headers.get("Total-Results", 0))
        start += 100
        if start >= total:
            break
    return counts


def top_item_for(attachment_key, cache):
    if attachment_key not in cache:
        att, _ = get(f"items/{attachment_key}", format="json")
        cache[attachment_key] = att.get("data", {}).get("parentItem")
    return cache[attachment_key]


def bib(keys):
    if not keys:
        return {}
    items, _ = get("items", itemKey=",".join(keys), format="json", include="bib", style="apa", linkwrap="1")
    return {i["key"]: i["bib"] for i in items}


def main():
    if not KEY:
        print("No ZOTERO_API_KEY set; keeping the existing reading list.")
        return
    try:
        recent = [i["key"] for i in recent_items()][:N_RECENT]
        counts, cache, by_item = annotation_counts(), {}, collections.Counter()
        for att, n in counts.items():
            parent = top_item_for(att, cache)
            if parent:
                by_item[parent] += n
        ranked = [k for k, _ in by_item.most_common(40) if k not in recent]
        details, _ = get("items", itemKey=",".join(ranked[:40]), format="json") if ranked else ([], None)
        with_doi = {i["key"] for i in details if has_doi(i)}
        annotated = [k for k in ranked if k in with_doi][:N_ANNOTATED]
        refs = bib(recent + annotated)
    except Exception as e:  # keep the site building whatever Zotero does
        print(f"Zotero not reachable ({e}); keeping the existing reading list.", file=sys.stderr)
        return
    lines = ["```{=html}", '<ul class="se-zotero">']
    for k in recent + annotated:
        if k in refs:
            lines.append(f"<li>{refs[k].strip()}</li>")
    lines += ["</ul>", "```", ""]
    open(OUT, "w", encoding="utf-8").write("\n".join(lines))
    print(f"Wrote {len(recent)} recent and {len(annotated)} annotated references.")


if __name__ == "__main__":
    main()
