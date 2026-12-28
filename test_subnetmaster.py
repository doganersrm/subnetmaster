import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import subnetmaster as sm


def plan(text, count):
    return sm.make_plan(sm.parse_network(text), count)


def run(*args, answers=None):
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(out), patch("builtins.input", side_effect=answers or [EOFError]):
        code = sm.main(list(args))
    return code, out.getvalue()


class SubnetTest(unittest.TestCase):
    def test_split(self):
        p = plan("192.168.1.0/24", 4)
        self.assertEqual([str(s) for s in p.subnets()],
                         ["192.168.1.0/26", "192.168.1.64/26", "192.168.1.128/26", "192.168.1.192/26"])
        self.assertEqual((p.hosts, sm.usable_range(next(p.subnets()))), (62, ("192.168.1.1", "192.168.1.62")))

    def test_rounds_up(self):
        for count, prefix in ((1, 24), (2, 25), (3, 26), (5, 27), (8, 27), (9, 28), (256, 32)):
            self.assertEqual(plan("10.0.0.0/24", count).prefix, prefix)
        self.assertEqual(plan("10.0.0.0/24", 5).available, 8)

    def test_input_forms(self):
        for text in ("192.168.1.77/24", "192.168.1.0/255.255.255.0", " 192.168.1.0  24 ", "192.168.1.0 / 24"):
            self.assertEqual(str(sm.parse_network(text)), "192.168.1.0/24")
        for text in ("", "192.168.1.0", "192.168.1.300/24", "10.0.0.0/33", "a/b", "10.0.0.0/8/9"):
            with self.assertRaises(sm.SubnetError):
                sm.parse_network(text)

    def test_limits(self):
        for count in (0, -3, 257):
            with self.assertRaises(sm.SubnetError):
                plan("10.0.0.0/24", count)

    def test_small_networks(self):
        self.assertEqual((sm.usable_hosts(30), sm.usable_hosts(31), sm.usable_hosts(32)), (2, 2, 1))
        self.assertEqual(sm.usable_range(sm.parse_network("10.0.0.0/31")), ("10.0.0.0", "10.0.0.1"))
        self.assertEqual(sm.broadcast(sm.parse_network("10.0.0.0/31")), "–")

    def test_huge_split_is_instant(self):
        code, out = run("0.0.0.0/0", str(2 ** 32), "-d", str(2 ** 32))
        self.assertEqual(code, 0)
        self.assertIn("255.255.255.255/32", out)

    def test_save(self):
        with tempfile.TemporaryDirectory() as d:
            p = plan("192.168.1.0/24", 3)
            sm.save(p, Path(d, "a.csv"))
            with open(Path(d, "a.csv"), encoding="utf-8-sig") as f:
                rows = list(csv.reader(f, delimiter=";"))
            self.assertEqual(rows[2][:6], ["2", "192.168.1.64/26", "255.255.255.192", "192.168.1.65",
                                           "192.168.1.126", "192.168.1.127"])
            sm.save(p, Path(d, "a.txt"))
            self.assertIn("11000000.10101000.00000001.01000000", Path(d, "a.txt").read_text(encoding="utf-8"))
            with self.assertRaises(sm.SubnetError):
                sm.save(p, Path(d, "yok", "a.txt"))

    def test_interactive(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "x.txt")
            code, out = run(answers=["bozuk", "10.0.0.0/24", "x", "999", "2", "detay 2", "detay 9", f"kaydet {path}",
                                     f"save {path}", "h", "olmayan", "yeni", "10.1.0.0/16", "4", "çıkış"])
            self.assertEqual(code, 0)
            self.assertTrue(path.exists())
        for text in ("Maske eksik", "tam sayı", "en çok 256", "Alt ağ 2  10.0.0.128/25", "2 alt ağ kaydedildi",
                     "“olmayan” komutu yok", "10.1.64.0/18"):
            self.assertIn(text, out)

    def test_errors_exit_cleanly(self):
        self.assertEqual(run("10.0.0.0/24", "999")[0], 1)
        self.assertEqual(run()[0], 0)  # Ctrl+D


if __name__ == "__main__":
    unittest.main()
