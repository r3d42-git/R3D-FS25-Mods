import json
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import catalog
from test_catalog import repo, release
import website
from test_handbook import sample_pdf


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
        with patch("website.web_image", return_value=None), patch("website.manual", return_value="handbuch/fs25_neu/"), patch("website.add_reader"):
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

    @patch("website.fetch_pdf")
    def test_beta_manual_separate_from_stable(self, fetch):
        fetch.side_effect = lambda url, path: path.write_bytes(sample_pdf("Montage der Maschine"))
        beta = catalog.release_data("FS25_Neu", dict(release(), tag_name="v2.1beta", prerelease=True))
        stable = catalog.release_data("FS25_Neu", release())
        mod, = self.generate([entry(files=beta)])
        self.assertEqual(mod["channel"], "Beta")
        self.assertIn("Beta<span>·</span>v2.1beta", self.html)
        self.assertEqual(mod["manual"], "handbuch/fs25_neu/")
        mod, = self.generate([entry(files=stable, preview=beta)])
        self.assertIn("Beta verfügbar", self.html)
        self.assertNotEqual(mod["manual"], mod["preview"]["manual"])
        for edition in (mod, mod["preview"]):
            page = (self.out / edition["manual"] / "index.html").read_text()
            self.assertIn(edition["tag"], page)
            self.assertIn(edition["pdf"], page)

    @patch("website.fetch_pdf")
    def test_manual_link_and_update(self, fetch):
        def contents(url, target):
            target.write_bytes(self.content)
            return True

        fetch.side_effect = contents
        self.content = sample_pdf("Montage der ersten Serie")
        file = entry(files={"pdf": "https://github.com/x/test.pdf", "tag": "v1",
                            "digest": "sha256:" + sha256(self.content).hexdigest()})
        mod = self.generate([file])[0]
        self.assertEqual(mod["manual"], "handbuch/fs25_neu/")
        folder = self.out / mod["manual"]
        self.assertEqual((folder / "handbuch.pdf").read_bytes(), self.content)
        page = (folder / "index.html").read_text()
        self.assertEqual((self.out / "triord.svg").read_bytes(), (website.WEB / "triord.svg").read_bytes())
        for html, prefix, href in [(self.html, "", "#oben"), (page, "../../", "../../")]:
            self.assertIn(f'<a class="brand" href="{href}"><img src="{prefix}triord.svg"', html)
            self.assertIn('alt="TRIORD"></a>', html)
        self.assertIn("v1", page)
        self.assertIn("<h2>Montage</h2>", page)
        self.assertIn("Montage der ersten Serie", page)
        self.assertNotIn("<canvas", page)
        self.assertNotIn("pdfjs", page)
        self.assertIn('id="seite-1"', page)
        for asset in ("reader.css", "reader.js"):
            version = sha256((website.WEB / asset).read_bytes()).hexdigest()[:12]
            self.assertIn(f"../../{asset}?v={version}", page)
        old = self.digest
        self.content = sample_pdf("Neue Ausfuehrung mit vier Achsen")
        file["files"].update(tag="v2", digest="sha256:" + sha256(self.content).hexdigest())
        self.assertEqual(self.generate([file])[0]["manual"], mod["manual"])
        self.assertNotEqual(old, self.digest)
        self.assertEqual((folder / "handbuch.pdf").read_bytes(), self.content)
        revised = (folder / "index.html").read_text()
        self.assertIn("v2", revised)
        self.assertIn("Neue Ausfuehrung mit vier Achsen", revised)
        self.assertNotIn("erste Serie", revised)
        self.assertNotIn("manual", self.generate([entry()])[0])
        self.assertFalse(folder.exists())

    @patch("website.add_reader")
    @patch("website.fetch_pdf")
    def test_handbook_mismatch_preserves_site(self, fetch, reader):
        def wrong(url, target):
            target.write_bytes(b"wrong")
            return True

        self.generate([entry()])
        fetch.side_effect = wrong
        with self.assertRaises(RuntimeError):
            self.generate([entry(files={"pdf": "https://github.com/x/test.pdf",
                                       "tag": "v1", "digest": "sha256:wrong"})])
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual((self.out / "build.txt").read_text(), self.digest)

    @patch("website.web_image", return_value="FS25_R3DTruck.webp")
    def test_truck_detail_shows_sk30(self, image):
        truck = self.generate([entry(name="FS25_R3DTruck", title="TRIORD R3D-truck")])[0]
        self.assertEqual(truck["hero"], "FS25_R3DTruck.webp")
        self.assertEqual(truck["detail"], "triord-truck-sk30.webp")
        self.assertIn("SK 30", truck["detailAlt"])
        self.assertEqual((self.out / truck["detail"]).read_bytes(), (website.WEB / truck["detail"]).read_bytes())
        image.assert_called_once()

    def test_brand_story(self):
        self.generate([entry()])
        self.assertIn('<a href="#warum-triord">Warum TRIORD?</a>', self.html)
        self.assertEqual(self.html.count('id="warum-triord"'), 1)
        story = self.html.split('id="warum-triord"')[1].split('</section>')[0]
        self.assertIn("Goibniu", story)
        self.assertIn("Erdenken. Erschaffen. Erproben.", re.sub(r"<[^>]*>", "", story))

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
