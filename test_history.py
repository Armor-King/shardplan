import tempfile
import unittest
from pathlib import Path

from history import assign, estimates


class HistoryTests(unittest.TestCase):
    def test_window_and_cold_start(self):
        with tempfile.TemporaryDirectory() as temp:
            files = []
            for i in range(1, 7):
                path = Path(temp) / str(i)
                path.write_text(
                    f'<testsuite><testcase name="cpu" time="{i}"/><testcase name="io" time="2"/><testcase name="error" time="99"><failure/></testcase></testsuite>'
                )
                files.append(path)
            self.assertEqual(
                estimates(files, ["cpu", "new", "error"]),
                [("cpu", 4000), ("new", 3000), ("error", 3000)],
            )
            self.assertEqual(assign(files, ["cpu", "io"], 2), [["cpu"], ["io"]])

    def test_ambiguous(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "report"
            path.write_text(
                "<testsuite>" + 2 * '<testcase name="a" time="1"/>' + "</testsuite>"
            )
            with self.assertRaises(ValueError):
                estimates([path], ["a"])
