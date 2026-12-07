import unittest
from app.reporting import DataValidationError, build_market_report, validate_market_records, render_market_pdf

SAMPLE = [
    {"market_id":"M1","country":"India","region":"South Asia","city":"Chennai","crop":"Rice","latitude":"13.08","longitude":"80.27","supply_tonnes":"100","demand_tonnes":"120","price_usd_tonne":"400"},
    {"market_id":"M2","country":"India","region":"South Asia","city":"Chennai","crop":"Rice","latitude":"13.08","longitude":"80.27","supply_tonnes":"100","demand_tonnes":"120","price_usd_tonne":"400"},
]

class ReportingTests(unittest.TestCase):
    def test_deduplicates_by_market_id(self):
        result = validate_market_records(SAMPLE)
        self.assertEqual(result["row_count"], 1)
        self.assertEqual(result["duplicate_count"], 1)

    def test_rejects_non_numeric_required_value(self):
        bad = [dict(SAMPLE[0], supply_tonnes="not-a-number")]
        with self.assertRaises(DataValidationError):
            build_market_report(bad)

    def test_calculations_are_deterministic(self):
        report = build_market_report([SAMPLE[0]])
        self.assertEqual(report["kpis"][2]["value"], 100)
        self.assertEqual(report["kpis"][3]["value"], 120)
        self.assertEqual(report["executive_summary"][0], "Dataset contains 1 unique market records across 1 countries.")

    def test_zero_data_report(self):
        report = build_market_report([])
        self.assertEqual(report["detail_table"], [])
        self.assertIn("No activity recorded", report["executive_summary"][0])

    def test_rejects_inconsistent_date_format(self):
        with self.assertRaises(DataValidationError):
            build_market_report([SAMPLE[0]], start_date="2026-12-07")

    def test_pdf_is_generated(self):
        report = build_market_report([SAMPLE[0]])
        pdf = render_market_pdf(report)
        self.assertTrue(pdf.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
