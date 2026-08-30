"""Unit tests for the Week 2 competitor relevance scorer."""

import unittest

from competitor_scoring import rank_competitors, score_competitor


BUSINESS = {
    "industry": "Skincare",
    "products_services": ["face wash", "moisturizer", "sunscreen"],
    "location": "India",
    "price_range": "₹300-700",
    "target_audience": "college students",
}


class CompetitorScoringTests(unittest.TestCase):
    def test_exact_and_partial_matches_have_a_clear_breakdown(self) -> None:
        result = score_competitor(
            BUSINESS,
            {
                "name": "Campus Glow",
                "industry": "Skincare brand",
                "products_services": ["face wash", "sunscreen"],
                "location": "India",
                "price_range": "₹350-650",
                "target_audience": "college students",
            },
        )

        self.assertEqual(result["relevance_score"], 100)
        self.assertEqual(result["score_breakdown"]["industry"]["points"], 30)
        self.assertEqual(result["score_breakdown"]["price"]["points"], 15)

    def test_partial_price_overlap_receives_half_weight(self) -> None:
        result = score_competitor(
            BUSINESS,
            {
                "name": "Budget Adjacent",
                "industry": "Skincare",
                "products_services": ["moisturizer"],
                "location": "India",
                "price_range": "₹600-900",
                "target_audience": "college students",
            },
        )

        self.assertEqual(result["score_breakdown"]["price"]["match"], "partial_match")
        self.assertEqual(result["score_breakdown"]["price"]["points"], 8)

    def test_ranked_results_are_descending(self) -> None:
        competitors = [
            {"name": "Low Match", "industry": "Haircare"},
            {"name": "High Match", **BUSINESS},
        ]

        ranked = rank_competitors(BUSINESS, competitors)

        self.assertEqual([item["competitor"] for item in ranked], ["High Match", "Low Match"])
        self.assertEqual(ranked[1]["relevance_score"], 0)

    def test_missing_attributes_are_reported_not_guessed(self) -> None:
        result = score_competitor(BUSINESS, {"name": "Unknown Brand", "industry": "Skincare"})

        self.assertEqual(result["score_breakdown"]["product"]["match"], "missing_data")
        self.assertEqual(result["score_breakdown"]["product"]["points"], 0)


if __name__ == "__main__":
    unittest.main()
