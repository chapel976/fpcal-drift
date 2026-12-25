"""Acceptance test: fpdiff must reproduce FlashPro's Compare Calibration counts.
Run from the repo root:  python3 -m unittest discover -s tests -v
"""
import json, os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import fpdiff  # noqa: E402

with open(os.path.join(ROOT, 'tests', 'compare_counts.json'), encoding='utf-8') as _f:
    EXPECTED = json.load(_f)


def load(name):
    return fpdiff.parse(os.path.join(ROOT, 'exports', name + '.full_export.txt'))


def changed(base, new):
    tb, tn = base[0], new[0]
    out = {}
    for k, b in tn.items():
        if k in tb and fpdiff.diff_table(tb[k], b):
            out[k] = len(fpdiff.diff_table(tb[k], b))
    return out


class CompareCounts(unittest.TestCase):
    def check(self, key):
        spec = EXPECTED[key]
        got = changed(load(spec['base']), load(spec['new']))
        names = EXPECTED['name_map']
        want = {names.get(k, k): v for k, v in spec['counts'].items()}
        for k, v in want.items():
            self.assertEqual(got.get(k), v, f"{key}: {k}")
        extra = sorted(set(got) - set(want))
        self.assertEqual(extra, sorted(spec['known_extra']), f"{key}: unexpected changed tables")

    def test_factory_vs_tuned(self):
        self.check('factory_vs_tuned')

    def test_tuned_vs_45tune(self):
        self.check('tuned_vs_45tune')

    def test_exports_complete(self):
        for n in ('factory', 'tuned', '45tune'):
            _, _, trailer, _ = load(n)
            self.assertIn('tables=187', trailer)
            self.assertIn('errors=0', trailer)
            self.assertIn('warnings=0', trailer)


if __name__ == '__main__':
    unittest.main()
