import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.main import IntegratedAnalysisRequest, integrated_analysis


MARKETS = [
    {
        "market_id": "M1", "latitude": 13.08, "longitude": 80.27,
        "supply_tonnes": 1200, "demand_tonnes": 900, "price_usd_tonne": 410,
    },
    {
        "market_id": "M2", "latitude": 12.97, "longitude": 77.59,
        "supply_tonnes": 700, "demand_tonnes": 1000, "price_usd_tonne": 395,
    },
]


class IntegratedWorkflowTests(unittest.TestCase):
    @patch("app.main.shortest_route")
    @patch("app.main.cluster_markets")
    def test_runs_cluster_supply_route_and_profitability(self, cluster, route):
        cluster.return_value = [{"market_id": "M1", "cluster": 0}]
        route.return_value = {
            "path": ["Chennai", "Bengaluru"], "distance_km": 350,
            "estimated_hours": 6, "status": "Illustrative network only",
        }
        request = IntegratedAnalysisRequest(
            markets=MARKETS, source="Chennai", target="Bengaluru",
            quantity_tonnes=100, selling_price_per_tonne=500,
            production_cost_per_tonne=300, logistics_cost_total=5000,
        )
        result = integrated_analysis(request)

        self.assertEqual(result["clusters"][0]["cluster"], 0)
        self.assertEqual(result["surplus_markets"][0]["market_id"], "M1")
        self.assertEqual(result["shortage_markets"][0]["market_id"], "M2")
        self.assertEqual(result["route"]["path"], ["Chennai", "Bengaluru"])
        self.assertEqual(result["profitability"]["estimated_profit"], 15000)
        self.assertIn("illustrative", result["quality"].lower())

    def test_rejects_missing_market_fields(self):
        bad = [{"market_id": "M1", "latitude": 13.08}]
        request = IntegratedAnalysisRequest(
            markets=bad + [MARKETS[1]], source="Chennai", target="Bengaluru"
        )
        with self.assertRaises(HTTPException) as caught:
            integrated_analysis(request)
        self.assertEqual(caught.exception.status_code, 422)

    def test_rejects_out_of_range_coordinates(self):
        bad = [dict(MARKETS[0], latitude=120), MARKETS[1]]
        request = IntegratedAnalysisRequest(
            markets=bad, source="Chennai", target="Bengaluru"
        )
        with self.assertRaises(HTTPException) as caught:
            integrated_analysis(request)
        self.assertEqual(caught.exception.status_code, 422)

    def test_rejects_non_finite_market_values(self):
        bad = [dict(MARKETS[0], supply_tonnes=float("nan")), MARKETS[1]]
        request = IntegratedAnalysisRequest(
            markets=bad, source="Chennai", target="Bengaluru"
        )
        with self.assertRaises(HTTPException) as caught:
            integrated_analysis(request)
        self.assertEqual(caught.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
