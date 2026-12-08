from fractions import Fraction

from django.test import SimpleTestCase

from statistika.scoring import ScoringRules, calculate_game
from statistika.templatetags.statistika_format import format_score


class CalculateGameTests(SimpleTestCase):
    def test_ema_game_keeps_input_order(self):
        self.assertEqual(
            calculate_game([29000, 32400, 27500, 31100]),
            [(3, Fraction(-6.0)), (1, Fraction(17400, 1000)), (4, Fraction(-17500, 1000)), (2, Fraction(6100, 1000))],
        )

    def test_tied_players_share_placement_and_split_uma(self):
        self.assertEqual(
            calculate_game([35000, 25000, 35000, 25000]),
            [(1, Fraction(15.0)), (3, Fraction(-15.0)), (1, Fraction(15.0)), (3, Fraction(-15.0))],
        )

    def test_oka_goes_to_first_place(self):
        rules = ScoringRules(starting_points=25000, return_points=30000)
        self.assertEqual(
            calculate_game([40000, 30000, 20000, 10000], rules),
            [(1, Fraction(45.0)), (2, Fraction(5.0)), (3, Fraction(-15.0)), (4, Fraction(-35.0))],
        )

    def test_three_way_tie_with_oka_is_exact(self):
        rules = ScoringRules(starting_points=25000, return_points=30000)
        results = calculate_game([35000, 35000, 35000, -5000], rules)
        self.assertEqual(
            results,
            [(1, Fraction(50, 3))] * 3 + [(4, -50.0)],
        )
        self.assertEqual(sum(score for _placement, score in results), 0)

    def test_all_players_tied(self):
        self.assertEqual(calculate_game([30000] * 4), [(1, 0)] * 4)

    def test_penalty_is_subtracted_from_score_but_keeps_placement(self):
        self.assertEqual(
            calculate_game([32400, 31100, 29000, 27500], penalties=[20, 0, 0, 0]),
            [(1, Fraction(-2600, 1000)), (2, Fraction(6100, 1000)), (3, Fraction(-6.0)), (4, Fraction(-17.5))],
        )


class FormatScoreTests(SimpleTestCase):
    def test_format_score(self):
        cases = [
            (Fraction(17400, 1000), '+ 17,4'),
            (Fraction(-17500, 1000), '▲ 17,5'),
            (Fraction(17450, 1000), '+ 17,5'),
            (Fraction(-17450, 1000), '▲ 17,5'),
            (Fraction(50, 3), '+ 16,7'),
            (Fraction(-0.04), '+ 0,0'),
            (Fraction(0), '+ 0,0'),
            (Fraction(1234.5), '+ 1.234,5'),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(format_score(value), expected)
