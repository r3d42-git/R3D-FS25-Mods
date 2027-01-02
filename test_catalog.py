import base64
import unittest
from unittest.mock import patch

import catalog as c


def repo(name="FS25_Neu", **kwargs):
    return dict(dict(name=name, visibility="public", private=False, disabled=False,
                     fork=False, archived=False, owner={"login": c.OWNER},
                     default_branch="main", description="A & B"), **kwargs)


def release():
    return dict(tag_name="v2.0", draft=False, prerelease=False, assets=[
        dict(name=name, size=1_200_000, state="uploaded", id=i, download_count=1)
        for i, name in enumerate(("FS25_Neu.zip", "Handbuch 2.pdf", "Source.zip"))])


class CatalogTests(unittest.TestCase):
    @patch("catalog.api")
    def test_discovery_across_pages(self, api):
        api.return_value = [[repo("FS25_Privat", private=True), repo("FS25_Fork", fork=True),
                             repo("FS25_Alt", archived=True), repo("FS25_Aus", disabled=True),
                             repo("FS25_Fremd", owner={"login": "someone"}),
                             repo("R3D-FS25-Mods")], [repo()]]
        self.assertEqual(list(c.discover()), ["FS25_Neu"])
        self.assertTrue(api.call_args.kwargs["pages"])

    @patch("catalog.api", return_value=[[]])
    def test_refuse_empty(self, api):
        with self.assertRaises(RuntimeError):
            c.discover()

    @patch("catalog.api")
    def test_new_mod(self, api):
        source = "# Neuer <Mod>\n![Bild](docs/images/Im Feld.png)"
        api.side_effect = [release(), {"content": base64.b64encode(source.encode())}, [[release()]]]
        page = c.render(c.collect({"FS25_Neu": repo()}))
        for item in ("Neuer &lt;Mod&gt;", "A &amp; B", "/main/docs/images/Im%20Feld.png",
                     "/v2.0/FS25_Neu.zip", "/v2.0/Handbuch%202.pdf", "1,2&nbsp;MB", "1&nbsp;Download</strong>"):
            self.assertIn(item, page)
        self.assertNotIn("Source.zip", page)

    @patch("catalog.api", side_effect=[None, None, [[]]])
    def test_before_release(self, api):
        page = c.render(c.collect({"FS25_Neu": repo()}))
        self.assertIn("<strong>Neu</strong>", page)
        self.assertNotIn("/download/", page)
        self.assertNotIn("<img", page)
        self.assertNotIn("&nbsp;Download", page)

    @patch("catalog.api")
    def test_count_all_pages_without_double_counting_or_changing_latest(self, api):
        latest = release()
        old = release()
        old["tag_name"] = "v1.0"
        old["assets"][0].update(id=42, download_count=1233)
        api.side_effect = [latest, None, [[latest], [latest, old]]]
        page = c.render(c.collect({"FS25_Neu": repo()}))
        api.assert_called_with("repos/r3d42-git/FS25_Neu/releases?per_page=100", pages=True)
        self.assertIn("1.234&nbsp;Downloads", page)
        self.assertIn("/v2.0/FS25_Neu.zip", page)
        self.assertNotIn("/v1.0/", page)

    @patch("catalog.api")
    def test_only_complete_public_non_alpha_mod_zips(self, api):
        excluded = [dict(release(), draft=True), dict(release(), prerelease=True, tag_name="v1alpha")]
        for change in ({"state": "starter"}, {"name": "other.zip"}, {"size": 0}):
            candidate = release()
            candidate["assets"][0].update(change)
            excluded.append(candidate)
        api.return_value = [excluded]
        self.assertIsNone(c.download_count("FS25_Neu", c.releases("FS25_Neu")))

    @patch("catalog.api")
    def test_counter_refresh_and_zero(self, api):
        candidate = release()
        api.side_effect = [candidate, None, [[candidate]]] * 2
        candidate["assets"][0]["download_count"] = 0
        self.assertIn("0&nbsp;Downloads", c.render(c.collect({"FS25_Neu": repo()})))
        candidate["assets"][0]["download_count"] = 7
        self.assertIn("7&nbsp;Downloads", c.render(c.collect({"FS25_Neu": repo()})))

    @patch("catalog.api", side_effect=[release(), None, RuntimeError("API failure")])
    def test_failed_counter_request_aborts_render(self, api):
        with self.assertRaises(RuntimeError):
            c.render(c.collect({"FS25_Neu": repo()}))

    def test_unavailable_assets(self):
        self.assertFalse(c.release_data("FS25_Neu", dict(release(), draft=True)))
        for change in ({"state": "starter"}, {"name": "other.zip"}, {"size": 0}):
            candidate = release()
            candidate["assets"][0].update(change)
            self.assertNotIn("/download/", c.downloads(c.release_data("FS25_Neu", candidate)))

    @patch("catalog.api")
    def test_beta_with_newer_alpha_draft_and_incomplete_upload(self, api):
        beta = dict(release(), tag_name="v0.9.0beta", prerelease=True, published_at="2027-01-02")
        alpha = dict(beta, tag_name="v2.0-ALPHA.2", published_at="2027-01-03")
        draft = dict(beta, draft=True, tag_name="v3-beta", published_at="2027-01-04")
        partial = dict(beta, tag_name="v4-beta", assets=[], published_at="2027-01-05")
        api.side_effect = [None, None, [[alpha, draft], [partial, beta]]]
        page = c.render(c.collect({"FS25_Neu": repo()}))
        for item in ("<strong>Beta</strong>", "/v0.9.0beta/FS25_Neu.zip",
                     "/v0.9.0beta/Handbuch%202.pdf", "1&nbsp;Download"):
            self.assertIn(item, page)
        for tag in (alpha, draft, partial):
            self.assertNotIn(tag["tag_name"], page)

    @patch("catalog.api")
    def test_stable_and_beta_then_stable_update(self, api):
        stable = dict(release(), published_at="2027-01-02")
        beta = dict(release(), tag_name="v2.1", name="Neue Beta", prerelease=True, published_at="2027-01-03")
        beta["assets"][0].update(id=42, download_count=3)
        api.side_effect = [stable, None, [[stable, beta]]] * 2
        row, = c.collect({"FS25_Neu": repo()})
        self.assertEqual(row["files"]["tag"], "v2.0")
        self.assertEqual(row["preview"]["channel"], "Beta")
        self.assertEqual(row["count"], 4)
        self.assertIn("/v2.1/FS25_Neu.zip", c.render([row]))
        stable.update(tag_name="v2.2", published_at="2027-01-04")
        row, = c.collect({"FS25_Neu": repo()})
        self.assertFalse(row["preview"])
        self.assertNotIn("v2.1", c.render([row]))

    @patch("catalog.api")
    def test_alpha_only_not_listed(self, api):
        alpha = dict(release(), prerelease=True, name="Alpha 1")
        api.side_effect = [None, None, [[alpha]]]
        self.assertEqual(c.collect({"FS25_Neu": repo()}), [])
        self.assertFalse(c.release_data("FS25_Neu", alpha))

    @patch("catalog.subprocess.run")
    @patch("catalog.api")
    def test_only_missing_topics_and_immediate_run(self, api, run):
        api.side_effect = [{"login": c.OWNER}, [[]], {"names": ["other", "ls25"]},
                           {"names": [*c.TOPICS, "other"]}, {"state": "disabled_inactivity"}]
        with patch("builtins.print"):
            c.publish({"FS25_Neu": repo()})
        edit, enable, trigger = [call.args[0] for call in run.call_args_list]
        self.assertEqual(set(edit[-1].split(",")), c.TOPICS - {"ls25"})
        self.assertIn("--add-topic", edit)
        self.assertEqual(enable[1:3], ["workflow", "enable"])
        self.assertEqual(trigger[1:3], ["workflow", "run"])

    @patch("catalog.subprocess.run")
    @patch("catalog.api", return_value={"login": "someone"})
    def test_wrong_account(self, api, run):
        with self.assertRaises(RuntimeError):
            c.publish({"FS25_Neu": repo()})
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
