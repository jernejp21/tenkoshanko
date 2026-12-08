"""Riichi mahjong scoring (EMA rules by default).

Scores are exact (``Fraction``) and expressed in points; templates show them in thousands.
"""

from dataclasses import dataclass
from fractions import Fraction

PLAYERS_PER_GAME = 4

EMA_STARTING_POINTS = 30000
EMA_RETURN_POINTS = 30000
EMA_UMA = (15, 5, -5, -15)


@dataclass(frozen=True)
class ScoringRules:
    starting_points: int = EMA_STARTING_POINTS
    return_points: int = EMA_RETURN_POINTS
    uma: tuple[int, ...] = EMA_UMA

    def __post_init__(self):
        if len(self.uma) != PLAYERS_PER_GAME:
            raise ValueError(f'Uma needs exactly {PLAYERS_PER_GAME} values.')

    @property
    def oka(self):
        return PLAYERS_PER_GAME * (self.return_points - self.starting_points) // 1000

    @property
    def place_bonuses(self):
        return (self.uma[0] + self.oka, *self.uma[1:])

    @property
    def expected_points_sum(self):
        return PLAYERS_PER_GAME * self.starting_points


def calculate_game(points: list[int], rules: ScoringRules = ScoringRules(), penalties: list[int] | None = None):
    """Return ``(placement, score)`` for the final points of each player, in input order.

    Tied players share the better placement and split the bonuses (uma and oka) of the
    places they occupy evenly, e.g. two players tied for 1st both get (uma1 + oka + uma2) / 2.
    Penalties are subtracted from the score and do not affect the placement.
    """
    points = list(points)
    if len(points) != PLAYERS_PER_GAME:
        raise ValueError(f'A game needs exactly {PLAYERS_PER_GAME} players, got {len(points)}.')
    if penalties is None:
        penalties = [0] * PLAYERS_PER_GAME
    bonuses = rules.place_bonuses
    results = []
    for own, penalty in zip(points, penalties, strict=True):
        higher = sum(other > own for other in points)
        tied = sum(other == own for other in points)
        bonus = Fraction(sum(bonuses[higher:higher + tied]), tied)
        results.append((higher + 1, Fraction(own - rules.return_points, 1000) + bonus - penalty))
    return results
