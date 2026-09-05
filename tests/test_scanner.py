"""Tests for the symlink scanner and the two renderers."""

import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from linkaudit.cli import main, to_json, to_text
from linkaudit.scanner import BROKEN, ESCAPE, FINE, scan, summarise


class TreeTest(unittest.TestCase):
    """Builds a small tree with one link of each interesting kind."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "reports").mkdir()
        (self.root / "reports" / "last.txt").write_text("ok\n")
        os.symlink("reports/last.txt", self.root / "good")
        os.symlink("reports/missing.txt", self.root / "dead")
        os.symlink(str(self.root / "reports" / "last.txt"), self.root / "pinned")

    def kinds(self):
        return {record.path: record.kind for record in scan(self.root)}

    def test_finds_every_link(self):
        self.assertEqual(set(self.kinds()), {"good", "dead", "pinned"})

    def test_broken_link_is_classified(self):
        kinds = self.kinds()
        self.assertEqual(kinds["dead"], BROKEN)
        self.assertEqual(kinds["good"], FINE)

    def test_absolute_link_is_classified(self):
        self.assertEqual(self.kinds()["pinned"], "absolute")

    def test_relative_link_outside_root(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        payload = Path(outside.name) / "payload.txt"
        payload.write_text("data\n")
        os.symlink(f"../{payload.parent.name}/payload.txt", self.root / "sneaky")
        self.assertEqual(self.kinds()["sneaky"], ESCAPE)

    def test_summarise_counts_every_kind(self):
        counts = summarise(scan(self.root))
        self.assertEqual(counts[BROKEN], 1)
        self.assertEqual(counts[FINE], 1)
        self.assertEqual(set(counts), {"broken", "escape", "absolute", "fine"})

    def test_max_depth_stops_the_walk(self):
        deep = self.root / "reports" / "deep"
        deep.mkdir()
        os.symlink("../../reports/last.txt", deep / "far")
        shallow = {record.path for record in scan(self.root, max_depth=1)}
        self.assertNotIn("reports/deep/far", shallow)

    def test_json_payload_has_counts(self):
        payload = json.loads(to_json(scan(self.root), self.root))
        self.assertEqual(payload["total"], 3)
        self.assertEqual(payload["counts"][BROKEN], 1)

    def test_text_lists_broken_first(self):
        text = to_text(scan(self.root), self.root)
        self.assertLess(text.index("dead"), text.index("good"))

    def test_cli_json_exit_code(self):
        buffer = StringIO()
        with redirect_stdout(buffer):
            code = main([str(self.root), "--json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(buffer.getvalue())["total"], 3)

    def test_cli_quiet_prints_nothing(self):
        buffer = StringIO()
        with redirect_stdout(buffer):
            main([str(self.root), "--quiet"])
        self.assertEqual(buffer.getvalue(), "")
