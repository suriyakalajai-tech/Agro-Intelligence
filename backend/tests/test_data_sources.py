import unittest
from datetime import date, timedelta
from app.data_sources import DATA_SOURCES, world_bank_indicator, historical_weather, nasa_power_daily, faostat_crop_production
from unittest.mock import patch


class PublicDataAdapterTests(unittest.TestCase):
    def test_catalog_has_global_no_key_sources(self):
        ids = {item["id"] for item in DATA_SOURCES}
        self.assertIn("world_bank", ids)
        self.assertIn("open_meteo_archive", ids)
        self.assertTrue(all(item.get("url") and item.get("licence") for item in DATA_SOURCES))

    def test_world_bank_rejects_invalid_indicator(self):
        with self.assertRaises(ValueError):
            world_bank_indicator("bad indicator", start_year=2000, end_year=2020)

    def test_world_bank_rejects_reversed_year_range(self):
        with self.assertRaises(ValueError):
            world_bank_indicator("SP.POP.TOTL", start_year=2020, end_year=2000)

    def test_weather_rejects_invalid_coordinates(self):
        with self.assertRaises(ValueError):
            historical_weather(95, 0, "2020-01-01", "2020-01-02")

    def test_weather_rejects_future_dates(self):
        future = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError):
            historical_weather(0, 0, future, future)


    @patch("app.data_sources._get_json")
    def test_nasa_power_normalizes_daily_series(self, mocked):
        mocked.return_value = {"properties": {"parameter": {
            "T2M": {"20200101": 24.5}, "PRECTOTCORR": {"20200101": 2.1}
        }}}
        result = nasa_power_daily(13.08, 80.27, "2020-01-01", "2020-01-02")
        self.assertEqual(result["items"][0]["T2M"], 24.5)
        self.assertEqual(result["items"][0]["PRECTOTCORR"], 2.1)
        self.assertIn("NASA POWER", result["source"])

    def test_nasa_power_rejects_unsupported_parameter(self):
        with self.assertRaises(ValueError):
            nasa_power_daily(0, 0, "2020-01-01", "2020-01-02", "UNKNOWN")

    @patch("app.data_sources._get_json")
    def test_faostat_production_normalizes_records(self, mocked):
        mocked.return_value = {"data": [{
            "Area Code (M49)": "356", "Area": "India", "Item Code": "27",
            "Item": "Rice", "Element Code": "5510", "Element": "Production",
            "Year": "2020", "Value": 120000, "Unit": "t", "Flag": "A"
        }]}
        result = faostat_crop_production("356", "27", start_year=2018, end_year=2022)
        self.assertEqual(result["items"][0]["area"], "India")
        self.assertEqual(result["items"][0]["value"], 120000)
        self.assertIn("year=2018%2C2019%2C2020%2C2021%2C2022", mocked.call_args.args[0])

    def test_faostat_rejects_non_numeric_codes(self):
        with self.assertRaises(ValueError):
            faostat_crop_production("India", "rice")

if __name__ == "__main__":
    unittest.main()
