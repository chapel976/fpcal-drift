"""Unit tests for scripts/fplog.py safety gates, filtering, and unit handling.
Run from the repo root:  python3 -m unittest discover -s tests -v
"""
import contextlib
import io
import os
import statistics
import sys
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import fplog  # noqa: E402

FIXTURE_CLEAN = Path(ROOT) / 'tests' / 'fixtures' / 'sample_log_clean.csv'


def make_row(**kwargs):
    base = {
        'ECT (F)': '188',
        'IAT (F)': '82',
        'RPM': '3000',
        'TPedal': '20',
        'Fuel Status': '2',
        'S.TRIM': '1.0',
        'L.TRIM': '0.5',
        'AF.Corr': '1.00',
        'IGN': '28.0',
        'K.Control': '0.55',
        'K.Count': '0',
        'K.Retard': '0.0',
    }
    base.update({k: str(v) for k, v in kwargs.items()})
    return base


class FPLogTests(unittest.TestCase):
    def test_clean_fixture_passes_with_expected_math(self):
        headers, rows = fplog.load_csv(FIXTURE_CLEAN)
        res = fplog.analyze_rows(headers, rows, target_lambda=0.86, baseline_iat=80.0)
        self.assertEqual(res['verdict'], 'PASS')
        self.assertEqual(res['flags'], [])
        # Closed-loop trims must include only the 4 Fuel Status == 2 rows
        self.assertEqual(len(res['stft_vals']), 4)
        self.assertAlmostEqual(statistics.mean(res['stft_vals']), 1.0, places=4)
        self.assertAlmostEqual(statistics.mean(res['ltft_vals']), 0.5, places=4)
        # WOT bins must contain the 2 RPM bins (4000-4499 and 5000-5499)
        self.assertEqual(sorted(res['bins'].keys()), [4000, 5000])
        self.assertEqual(len(res['bins'][4000]['lam']), 5)
        self.assertAlmostEqual(statistics.mean(res['bins'][4000]['lam']), 0.86, places=4)
        self.assertAlmostEqual(statistics.mean(res['bins'][5000]['lam']), 0.903, places=4)
        # Confirm CLI output includes expected 0.00% and +5.00% fuel deltas
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fplog.main([str(FIXTURE_CLEAN), '--target-lambda', '0.86', '--baseline-iat', '80'])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn('VERDICT:   PASS', out)
        self.assertIn('+0.00%', out)
        self.assertIn('+5.00%', out)

    def test_partial_session_k_control_rolling_window_stops(self):
        # 40 cruise rows at 0.55 + 20 cruise rows pinned at 1.00 -> mean = 0.70 (< 0.95)
        rows = [make_row(**{'K.Control': '0.55'}) for _ in range(40)]
        rows += [make_row(**{'K.Control': '1.00'}) for _ in range(20)]
        headers = list(rows[0].keys())
        res = fplog.analyze_rows(headers, rows)
        self.assertLess(res['k_ctrl_mean'], 0.95)
        self.assertGreaterEqual(res['k_ctrl_roll_max'], 0.95)
        self.assertEqual(res['verdict'], 'STOP')
        self.assertTrue(any('window' in fl.lower() for fl in res['flags']))

    def test_partial_session_k_control_wot_percent_stops(self):
        # 25 cruise rows at 55% + short 5-row WOT pull pinned at 100% (under 20-row window)
        rows = [make_row(**{'K.Control': '55'}) for _ in range(25)]
        rows += [
            make_row(**{'TPedal': '100', 'Fuel Status': '4', 'RPM': '5000', 'AF.Corr': '0.86', 'K.Control': '100'})
            for _ in range(5)
        ]
        headers = list(rows[0].keys())
        res = fplog.analyze_rows(headers, rows)
        self.assertLess(res['k_ctrl_mean'], 0.95)
        self.assertAlmostEqual(res['k_ctrl_wot_mean'], 1.0, places=4)
        self.assertEqual(res['verdict'], 'STOP')
        self.assertTrue(any('WOT' in fl and '[STOP]' in fl for fl in res['flags']))

    def test_k_control_percent_scaling_consistent_with_low_values(self):
        # One row is 0% (<=2.0) and others are 55% (>2.0); whole series must scale by /100
        norm = fplog.normalize_k_control([0.0, 55.0, 60.0])
        self.assertEqual(norm, [0.0, 0.55, 0.60])

    def test_missing_fuel_status_fails_closed(self):
        headers, rows = fplog.load_csv(FIXTURE_CLEAN)
        headers_no_fs = [h for h in headers if h != 'Fuel Status']
        rows_no_fs = [{k: v for k, v in r.items() if k != 'Fuel Status'} for r in rows]

        res = fplog.analyze_rows(headers_no_fs, rows_no_fs)
        self.assertEqual(res['verdict'], 'CAUTION')
        self.assertEqual(res['stft_vals'], [])
        self.assertEqual(res['ltft_vals'], [])
        self.assertIsNotNone(res['closed_loop_skipped_reason'])
        self.assertIsNotNone(res['wot_skipped_reason'])
        self.assertEqual(res['bins'], {})
        self.assertTrue(any('Fuel Status' in fl for fl in res['flags']))

        # Explicit opt-in allows WOT calculation while closed-loop trims stay skipped
        res_override = fplog.analyze_rows(headers_no_fs, rows_no_fs, allow_missing_filters=True)
        self.assertEqual(res_override['stft_vals'], [])
        self.assertIsNone(res_override['wot_skipped_reason'])
        self.assertEqual(sorted(res_override['bins'].keys()), [4000, 5000])

    def test_missing_tpedal_skips_wot_unless_allowed(self):
        headers, rows = fplog.load_csv(FIXTURE_CLEAN)
        headers_no_tp = [h for h in headers if h != 'TPedal']
        rows_no_tp = [{k: v for k, v in r.items() if k != 'TPedal'} for r in rows]

        res = fplog.analyze_rows(headers_no_tp, rows_no_tp)
        self.assertEqual(res['verdict'], 'CAUTION')
        self.assertIsNotNone(res['wot_skipped_reason'])
        self.assertEqual(res['bins'], {})

        res_override = fplog.analyze_rows(headers_no_tp, rows_no_tp, allow_missing_filters=True)
        self.assertIsNone(res_override['wot_skipped_reason'])
        self.assertEqual(sorted(res_override['bins'].keys()), [4000, 5000])

    def test_fuel_status_8_triggers_stop(self):
        rows = [
            make_row(**{'Fuel Status': '2'}),
            make_row(**{'Fuel Status': '8'}),
        ]
        headers = list(rows[0].keys())
        res = fplog.analyze_rows(headers, rows)
        self.assertEqual(res['verdict'], 'STOP')
        self.assertTrue(any('Fuel Status == 8' in fl for fl in res['flags']))

    def test_celsius_ect_and_iat_handling(self):
        def c_row(ect, iat):
            return {
                'ECT (C)': str(ect),
                'IAT (C)': str(iat),
                'RPM': '3000',
                'TPedal': '20',
                'Fuel Status': '2',
                'S.TRIM': '0.5',
                'L.TRIM': '0.5',
                'AF.Corr': '1.00',
                'K.Control': '0.55',
                'K.Count': '0',
                'K.Retard': '0.0',
            }

        # Warm 88 C (> 70 C floor) and IAT delta +5 C (< 8.3 C) -> PASS
        rows_ok = [c_row(88, 30), c_row(90, 30)]
        res_ok = fplog.analyze_rows(list(rows_ok[0].keys()), rows_ok, baseline_iat=25.0)
        self.assertEqual(res_ok['ect_unit'], 'C')
        self.assertEqual(res_ok['iat_unit'], 'C')
        self.assertEqual(res_ok['verdict'], 'PASS')

        # Cold 65 C (< 70 C) -> CAUTION
        rows_cold = [c_row(65, 30), c_row(75, 30)]
        res_cold = fplog.analyze_rows(list(rows_cold[0].keys()), rows_cold, baseline_iat=25.0)
        self.assertEqual(res_cold['verdict'], 'CAUTION')
        self.assertTrue(any('ECT dipped to 65.0 C' in fl for fl in res_cold['flags']))

        # IAT delta +10 C (> 8.3 C) -> CAUTION
        rows_hot_iat = [c_row(88, 35), c_row(90, 35)]
        res_hot = fplog.analyze_rows(list(rows_hot_iat[0].keys()), rows_hot_iat, baseline_iat=25.0)
        self.assertEqual(res_hot['verdict'], 'CAUTION')
        self.assertTrue(any('IAT delta +10.0 C' in fl for fl in res_hot['flags']))

        # Explicit --temp-unit C when headers lack (C)
        rows_generic = [
            {
                'ECT': '88',
                'IAT': '30',
                'RPM': '3000',
                'TPedal': '20',
                'Fuel Status': '2',
                'K.Control': '0.55',
            }
        ]
        res_forced = fplog.analyze_rows(list(rows_generic[0].keys()), rows_generic, temp_unit='C', baseline_iat=25.0)
        self.assertEqual(res_forced['verdict'], 'PASS')
        self.assertEqual(res_forced['ect_unit'], 'C')

    def test_negative_k_retard_detected(self):
        rows = [
            make_row(**{'TPedal': '100', 'Fuel Status': '4', 'RPM': '5000', 'AF.Corr': '0.86', 'K.Retard': '0.0'}),
            make_row(**{'TPedal': '100', 'Fuel Status': '4', 'RPM': '5100', 'AF.Corr': '0.86', 'K.Retard': '-2.5'}),
        ]
        headers = list(rows[0].keys())
        res = fplog.analyze_rows(headers, rows)
        self.assertEqual(res['verdict'], 'CAUTION')
        self.assertIn('min -2.50 deg, max 0.00 deg', res['k_ret_summary'])
        self.assertTrue(any('-2.50 deg' in fl for fl in res['flags']))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            fplog.print_report('neg_retard.csv', res)
        self.assertIn('-2.50°', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
