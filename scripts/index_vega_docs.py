"""Refresh the local word index of the Vega-Lite reference. Run from the repo root."""

from concurrent.futures import ThreadPoolExecutor
from html import unescape
import json
from pathlib import Path
import re
from urllib.request import urlopen

BASE = 'https://vega.github.io/vega-lite/docs/'


def fetch(page):
    with urlopen(BASE + page, timeout=20) as response:
        if response.url != BASE + page:
            raise ValueError(f"Unexpected redirect from {page}")
        return response.read(2_000_000).decode()


def index_page(page):
    content = fetch(page).split('<section class="page-content">', 1)[1].split('</section>')[0]
    title = re.search(r"<h1[^>]*>(.*?)</h1>", content, re.S).group(1)
    content = re.sub(r'<(script|style|form)\b.*?</\1>', ' ', content, flags=re.S)
    text = unescape(re.sub(r'<[^>]+>', ' ', content)).lower()
    words = set(re.findall(r'\b[a-z][a-z0-9]{1,35}\b', text))
    return [page, unescape(re.sub(r'<[^>]+>', '', title)).strip(), ' '.join(sorted(words))]


if __name__ == "__main__":
    pages = sorted(set(re.findall(r'href="/vega-lite/docs/([\w-]+\.html)', fetch(''))))
    if not pages:
        raise ValueError("No reference pages found")
    with ThreadPoolExecutor(max_workers=4) as workers:
        rows = list(workers.map(index_page, pages))
    target = Path('static/vega-search.json')
    target.write_text('[\n' + ',\n'.join(json.dumps(row) for row in rows) + '\n]\n')
