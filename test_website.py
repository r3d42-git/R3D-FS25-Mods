import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import catalog
from test_catalog import repo, release
import website


def entry(name="FS25_Neu", title="Neuer Traktor", **overrides):
    data = dict(name=name, title=title, description="Neue Mod", image=None, branch="main",
                topics=[], repo="https://github.com/r3d42-git/" + name, files={}, count=42)
    data.update(overrides)
    return data


class WebsiteTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "_site"

    def generate(self, entries):
        website.build(entries, self.out)
        self.html = (self.out / "index.html").read_text()
        self.digest = (self.out / "build.txt").read_text()
        return json.loads(re.search(r'id="mods">(.*?)</script>', self.html).group(1))

    @patch("catalog.api")
    def test_sixth_mod_then_new_version(self, api):
        existing = [entry(name=name) for name in website.FEATURES]
        candidate = release()
        candidate["published_at"] = "2026-12-30T12:00:00Z"
        api.side_effect = [candidate, None, [[candidate]]] * 2
        with patch("website.web_image", return_value=None):
            new = catalog.collect({"FS25_Neu": repo()})
            products = self.generate([*existing, *new])
            self.assertEqual(len(products), 6)
            self.assertEqual(products[-1]["size"], "1,2 MB")
            self.assertIn("Handbuch%202.pdf", products[-1]["pdf"])
            self.assertEqual(products[-1]["date"], "30.12.2026")
            old = self.digest
            candidate.update(tag_name="v2.1")
            candidate["assets"] = [dict(candidate["assets"][0], size=2300000)]
            updated = catalog.collect({"FS25_Neu": repo()})
            last = self.generate([*existing, *updated])[-1]
        self.assertNotEqual(old, self.digest)
        self.assertTrue(last["zip"].endswith("/v2.1/FS25_Neu.zip"))
        self.assertEqual(last["size"], "2,3 MB")
        self.assertNotIn("pdf", last)
        self.assertNotIn("v2.0", self.html)

    def test_counts_only_in_readme(self):
        entries = [entry()]
        self.generate(entries)
        old = self.digest
        entries[0]["count"] = 111
        self.generate(entries)
        self.assertEqual(old, self.digest)
        self.assertNotIn("Downloads", self.html)
        self.assertNotIn('"count"', self.html)
        self.assertIn("111&nbsp;Downloads", catalog.render(entries))

    def test_unreleased_and_missing_photo(self):
        mod = self.generate([entry()])[0]
        self.assertNotIn("zip", mod)
        self.assertIn("In Entwicklung", self.html)
        self.assertEqual(mod["img"], "triquetta.svg")
        self.assertTrue((self.out / mod["img"]).exists())

    def test_metadata_as_plain_text(self):
        name = '</script><img src=x onerror="bad()">'
        mod = self.generate([entry(title=name, description=name)])[0]
        self.assertNotIn(name, self.html)
        self.assertEqual(name, mod["title"])
        self.assertIn("&lt;/script&gt;", self.html)

    def test_filters_and_overrides(self):
        self.assertEqual(website.category(entry()), "Fahrzeuge")
        self.assertEqual(website.category(entry(title="Anhänger")), "Anhänger")
        self.assertEqual(website.category(entry(title="Hof")), "Weitere")
        self.assertEqual(website.category(entry(topics=["fs25-trailer"])), "Anhänger")

    def test_failed_build_preserves_previous_site(self):
        self.generate([entry()])
        with patch("website.web_image", side_effect=RuntimeError("unavailable")):
            with self.assertRaises(RuntimeError):
                self.generate([entry(title="Änderung")])
        self.assertEqual((self.out / "build.txt").read_text(), self.digest)
