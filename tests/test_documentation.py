import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from documentation import DocumentationParser, documentation_url, render_vega_documentation


class DocumentationTests(unittest.TestCase):
    def test_only_fixed_documentation_pages_allowed(self):
        for path in ["https://example.com/", "../", "//example.com/", "x.js", "index.html?q=x", "%2e%2e/"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                documentation_url(path)
        self.assertTrue(documentation_url("language.html#loops").endswith("language.html#loops"))

    def test_navigation_and_active_content_are_restricted(self):
        parser = DocumentationParser(documentation_url(""))
        parser.feed('<script>alert(1)</script><a href="language.html#loops" target="_top" onclick="bad()">Language</a><a href="https://example.com">External</a><iframe src="x"></iframe><p>Text</p>')
        output = "".join(parser.output)
        self.assertIn('href="/documentation/language.html#loops"', output)
        for unsafe in ["script", "alert", "onclick", "target", "example.com", "iframe"]:
            self.assertNotIn(unsafe, output)
        self.assertIn("<p>Text</p>", output)

    def test_parser_preserves_sphinx_code_and_table_markup(self):
        parser = DocumentationParser(documentation_url("language_reference.html"))
        parser.feed(
            '<div class="highlight-knitscript notranslate"><div class="highlight"><pre>'
            '<span class="k">if</span> <span class="n">condition</span>'
            '</pre></div></div>'
            '<table class="docutils align-default"><caption><span class="caption-text">Quick reference</span></caption>'
            '<colgroup><col style="width: 30.0%"><col style="width: 70.0%"></colgroup>'
            '<tbody><tr><td><p>Construct</p></td><td><code>syntax</code></td></tr></tbody></table>'
        )
        output = "".join(parser.output)

        self.assertIn('class="highlight-knitscript notranslate"', output)
        self.assertIn('class="k"', output)
        self.assertIn('<caption><span class="caption-text">Quick reference</span></caption>', output)
        self.assertIn('<colgroup><col><col></colgroup>', output)

    def test_parser_preserves_upstream_documentation_navigation(self):
        parser = DocumentationParser(documentation_url(""))
        parser.feed(
            '<nav class="wy-nav-side"><div class="wy-menu wy-menu-vertical">'
            '<p class="caption"><span class="caption-text">Getting Started</span></p>'
            '<ul><li class="toctree-l1"><a href="quickstart.html">Quick Start</a></li></ul>'
            '</div></nav>'
        )
        output = "".join(parser.output)

        self.assertIn('class="wy-nav-side"', output)
        self.assertIn('class="wy-menu wy-menu-vertical"', output)
        self.assertIn('href="/documentation/quickstart.html"', output)

    def test_vega_reference_is_local_and_topics_are_searchable(self):
        with patch("documentation.urlopen") as fetch:
            home = render_vega_documentation("docs/").decode()
            fetch.assert_not_called()
        index = Path(__file__).resolve().parents[1] / "static/vega-search.json"
        pages = {file for file, title, terms in json.loads(index.read_text()) if title and terms}
        links = re.findall(r'href="/documentation/vega-lite/docs/([^"]+)"', home)
        self.assertIn("selection.html", links)
        self.assertIn("aggregate.html", links)
        self.assertTrue(set(links).issubset(pages))

    def test_vega_article_keeps_local_links_and_skips_the_site_menu(self):
        self.addCleanup(render_vega_documentation.cache_clear)
        with patch("documentation.urlopen") as fetch:
            response = fetch.return_value.__enter__.return_value
            response.url = "https://vega.github.io/vega-lite/docs/selection.html"
            response.read.return_value = (
                b'<nav>Repeated site menu</nav><section class="page-content">'
                b'<h1>Selection</h1><script>alert(1)</script>'
                b'<a href="bind.html#input">Sliders</a></section>'
            )
            page = render_vega_documentation("docs/selection.html").decode()
        self.assertNotIn("Repeated site menu", page)
        self.assertNotIn("alert(1)", page)
        self.assertIn("<h1>Selection</h1>", page)
        self.assertIn('href="/documentation/vega-lite/docs/bind.html#input"', page)
