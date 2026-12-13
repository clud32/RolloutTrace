"""Local negative tests. No compiler or GPU required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from prepare import CARD, SOURCE, check_root, prepare


class Scope(unittest.TestCase):
    def test_roots(self):
        expected = CARD / "007-d/20261214-000000/gpu"
        for p in (SOURCE, CARD / "007-d/20261214-000001/gpu"):
            with self.assertRaises(ValueError):
                check_root(p, expected, False)
        with self.assertRaises(ValueError):
            prepare("../old")

    def test_concurrent_or_repeat(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            check_root(root, root, False)
            with self.assertRaises(ValueError):
                check_root(root, root, True)
            (root / "run.lock").touch()
            with self.assertRaises(ValueError):
                check_root(root, root, False)

    def test_link(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root = base / "scope"
            root.mkdir()
            path = root / "escape"
            try:
                path.symlink_to(base, target_is_directory=True)
            except OSError:
                path.touch()
                with patch.object(Path, "is_symlink", return_value=True), self.assertRaises(ValueError):
                    check_root(root, root, False)
                return
            with self.assertRaises(ValueError):
                check_root(root, root, False)


if __name__ == "__main__":
    unittest.main()
