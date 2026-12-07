import unittest
from app.algorithms.forecast import run_forecast_from_records, run_lstm_forecast_from_records


class RealDataForecastTests(unittest.TestCase):
    def test_requires_enough_distinct_annual_observations(self):
        with self.assertRaises(ValueError):
            run_forecast_from_records([{"year": 2020, "value": 100}], 3)

    def test_trains_and_returns_chronological_metrics(self):
        records = [
            {"year": 2010 + i, "value": 1000 + i * 22, "unit": "t"}
            for i in range(12)
        ]
        result = run_forecast_from_records(records, horizon=3)
        self.assertEqual(result["model"], "XGBoost")
        self.assertEqual(len(result["forecast"]), 3)
        self.assertIn("mae", result["metrics"])
        self.assertIn("FAOSTAT", result["quality"])
        self.assertEqual(result["forecast"][0]["year"], 2022)

    def test_lstm_trains_on_real_annual_records(self):
        records = [
            {"year": 2000 + i, "value": 5000 + i * 130 + (i % 3) * 40, "unit": "t"}
            for i in range(20)
        ]
        result = run_lstm_forecast_from_records(records, horizon=2)
        self.assertEqual(result["model"], "LSTM (NumPy)")
        self.assertEqual(len(result["forecast"]), 2)
        self.assertIn("rmse", result["metrics"])
        self.assertIn("FAOSTAT", result["quality"])

    def test_lstm_requires_longer_series(self):
        with self.assertRaises(ValueError):
            run_lstm_forecast_from_records([{"year": 2020+i, "value": i+1} for i in range(8)])

    def test_rejects_invalid_horizon(self):
        with self.assertRaises(ValueError):
            run_forecast_from_records([], 0)


if __name__ == "__main__":
    unittest.main()
