import unittest
from datetime import date, timedelta
from app.data_sources import DATA_SOURCES, world_bank_indicator, historical_weather


class PublicDataAdapterTests(unittest.TestCase):
    def test_catalog_has_global_no_key_sources(self):
        ids = {item["id"] for item in DATA_SOURCES}
        self.assertIn("world_bank", ids)
        self.assertIn("open_meteo_archive", ids)
        self.assertTrue(all(item.get("url") and item.get("licence") for item in DATA_SOURCES))

    def test_world_bank_rejects_invalid_indicator(self):
        with self.assertRaises(ValueError):
            world_bank_indicator("bad indicator", start_year=2000, end_year=2020)

    def test_world_bank_rejects_too_wide_year_range(self):
        with self.assertRaises(ValueError):
            world_bank_indicator("SP.POP.TOTL", start_year=1960, end_year=date.today().year)

    def test_weather_rejects_invalid_coordinates(self):
        with self.assertRaises(ValueError):
            historical_weather(95, 0, "2020-01-01", "2020-01-02")

    def test_weather_rejects_future_dates(self):
        future = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError):
            historical_weather(0, 0, future, future)


if __name__ == "__main__":
    unittest.main()
