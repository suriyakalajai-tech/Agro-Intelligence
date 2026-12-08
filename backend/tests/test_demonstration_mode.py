import unittest

from app.main import demo_forecast, demo_population_data, demo_production_data
from app.reporting import build_market_report, validate_market_records


class DemonstrationModeTests(unittest.TestCase):
    def test_xgboost_demo_forecast_is_reproducible_and_labelled(self):
        result = demo_forecast(crop="Rice", model="xgboost", horizon=4)
        self.assertEqual(result["model"], "XGBoost")
        self.assertEqual(len(result["history"]), 25)
        self.assertEqual(len(result["forecast"]), 4)
        self.assertIn("DEMO", result["quality"])
        self.assertEqual(result["forecast"][0]["year"], 2025)

    def test_lstm_demo_forecast_runs_without_external_provider(self):
        result = demo_forecast(crop="Wheat", model="lstm", horizon=3)
        self.assertEqual(result["model"], "LSTM (NumPy)")
        self.assertEqual(len(result["forecast"]), 3)
        self.assertIn("DEMO", result["quality"])

    def test_demo_catalogue_data_is_explicitly_labelled(self):
        population = demo_population_data()
        production = demo_production_data("Rice")
        self.assertEqual(population["count"], 60)
        self.assertEqual(production["count"], 25)
        self.assertIn("NOT WORLD BANK", population["quality"])
        self.assertIn("NOT FAOSTAT", production["quality"])

    def test_report_filters_apply_to_kpis_and_detail_rows(self):
        records = [
            {"market_id":"A","country":"India","region":"Asia","city":"Chennai","crop":"Rice","latitude":13.0,"longitude":80.0,"supply_tonnes":100,"demand_tonnes":80,"price_usd_tonne":400},
            {"market_id":"B","country":"France","region":"Europe","city":"Paris","crop":"Wheat","latitude":48.0,"longitude":2.0,"supply_tonnes":90,"demand_tonnes":110,"price_usd_tonne":300},
        ]
        report = build_market_report(records, filters={"country":"India"})
        self.assertEqual(len(report["detail_table"]), 1)
        self.assertEqual(report["detail_table"][0]["market_id"], "A")
        self.assertEqual(report["kpis"][0]["value"], 1)

    def test_market_validation_rejects_negative_supply_or_price(self):
        bad = [{"market_id":"A","country":"India","region":"Asia","city":"Chennai","crop":"Rice","latitude":13,"longitude":80,"supply_tonnes":-1,"demand_tonnes":80,"price_usd_tonne":400}]
        result = validate_market_records(bad)
        self.assertTrue(result["errors"])


if __name__ == "__main__":
    unittest.main()
