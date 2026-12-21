"""Offline checks for the release image pipeline."""
import hashlib
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

module = runpy.run_path(str(Path(__file__).with_name("refresh-projects.py")))
project = module["project"]
preview = module["preview"]
PNG = b"\x89PNG\r\n\x1a\n" + b"test" + b"IEND\xaeB\x60\x82"


class ReleaseTests(unittest.TestCase):
    def test_digest_cache_and_failed_download(self):
        with tempfile.TemporaryDirectory() as folder:
            download = Mock(return_value=PNG)
            root = Path(folder)
            with patch.dict(preview.__globals__, README=root / "README.md", public_file=download):
                digest = "sha256:" + hashlib.sha256(PNG).hexdigest()
                first = preview("omega", "url", "v1", digest)
                self.assertIn("v=v1-", first)
                self.assertEqual(preview("omega", "url", "v1", digest), first)
                download.assert_called_once_with("url")
                with self.assertRaises(ValueError):
                    preview("omega", "url", "v2", "sha256:incorrect")
                download.return_value = b"<html>not a screenshot</html>"
                with self.assertRaises(ValueError):
                    preview("omega", "url", "v2")
                self.assertEqual((root / "assets/releases/omega.png").read_bytes(), PNG)

    def test_missing_capture_never_uses_an_old_repository_image(self):
        release = dict(tag_name="v2", published_at="2026-01-01", assets=[])
        with patch.dict(project.__globals__, api=lambda _: release, preview=Mock(side_effect=AssertionError)):
            card = "".join(project("omega"))
            self.assertNotIn("<img", card)
            self.assertIn("Awaiting", card)

    def test_only_finalized_capture_is_used(self):
        release = dict(tag_name="v2", published_at="2026-01-01", assets=[
            dict(name="profile.png", state="starter"),
            dict(name="profile.png", state="uploaded", size=1024, browser_download_url="published"),
        ])
        render = Mock(return_value="image")
        with patch.dict(project.__globals__, api=lambda _: release, preview=render):
            card = "".join(project("omega"))
            self.assertIn('src="image"', card)
            self.assertIn('clear="both"', card)
            self.assertNotIn("<td", card)
            render.assert_called_once_with("omega", "published", "v2", None)


    def test_same_change_links_each_project_once(self):
        def commit(repo, sha):
            return dict(repository=dict(name=repo, private=False, owner=dict(login="lcajigasm")),
                        author=dict(login="lcajigasm"), parents=[{}], sha=sha,
                        commit=dict(message="Update release", committer=dict(date="2026-12-21")))

        activity = module["activity"]
        result = dict(items=[commit("lux", "new"), commit("lux", "old"), commit("omega", "other")])
        with patch.dict(activity.__globals__, api=lambda _: result):
            text = "\n".join(activity())
            self.assertEqual(text.count("Update release"), 1)
            self.assertIn("lux/commit/new", text)
            self.assertIn("omega/commit/other", text)
            self.assertNotIn("/commit/old", text)


if __name__ == "__main__":
    unittest.main()
