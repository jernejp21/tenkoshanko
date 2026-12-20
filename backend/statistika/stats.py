"""Per-event statistics, computed from final points and the event's scoring rules."""

from dataclasses import dataclass, field
from fractions import Fraction

from django.db.models import Prefetch, Q

from .models import GameResult, Player
from .scoring import PLAYERS_PER_GAME, calculate_game


@dataclass(frozen=True)
class ScoredResult:
    result: GameResult
    placement: int
    score: Fraction

    @property
    def player(self):
        return self.result.player

    @property
    def points(self):
        return self.result.points

    @property
    def penalty(self):
        return self.result.penalty


@dataclass
class Standing:
    player: Player
    rank: int | None = None
    games: int = 0
    total: Fraction = Fraction(0)
    placement_counts: list[int] = field(default_factory=lambda: [0] * PLAYERS_PER_GAME)
    max_score: int = None
    last_place_evasion: Fraction = Fraction(0)

    @property
    def average_placement(self):
        if not self.games:
            return None
        placements = sum(
            placement * count for placement, count in enumerate(self.placement_counts, start=1)
        )
        return Fraction(placements, self.games)


@dataclass(frozen=True)
class PlayerGame:
    game: object
    placement: int
    points: int
    penalty: int
    score: Fraction
    running_total: Fraction
    opponents: list[ScoredResult]


def score_game(game, rules):
    """Return the game's results sorted by placement, or ``[]`` if the game is incomplete."""
    results = list(game.results.all())
    if len(results) != PLAYERS_PER_GAME:
        return []
    calculated = calculate_game(
        [result.points for result in results],
        rules,
        penalties=[result.penalty for result in results],
    )
    scored = [
        ScoredResult(result, placement, score)
        for result, (placement, score) in zip(results, calculated)
    ]
    return sorted(scored, key=lambda scored_result: scored_result.placement)


def scored_games(event, player=None):
    """Return ``(game, scored_results)`` for the event's complete games in chronological order."""
    games = event.games.prefetch_related(
        Prefetch('results', queryset=GameResult.objects.select_related('player'))
    )
    if player is not None:
        games = games.filter(results__player=player)
    rules = event.scoring_rules
    scored = ((game, score_game(game, rules)) for game in games)
    return [(game, results) for game, results in scored if results]


def event_players(event):
    """Players registered on the event plus anyone who has played a game in it."""
    return Player.objects.filter(Q(events=event) | Q(game_results__game__event=event)).distinct()

def event_player_by_id(event, player_id):
    """Return the player with the given ID registered for the event."""
    if not Player.objects.filter(Q(events=event), pk=player_id).exists():
        raise ValueError(f"Player with ID {player_id} not found in event {event.id}")
    ret_val = Player.objects.filter(Q(events=event), pk=player_id)[0] # The list should have exactly one element!
    return ret_val


def event_stats(event) -> list[Standing]:
    """Return the event's stats"""
    stats_dict ={player.id: Standing(player) for player in event_players(event)}
    for _game, results in scored_games(event):
        for scored_result in results:
            standing = stats_dict[scored_result.player.id ]
            standing.games += 1
            standing.total += scored_result.score
            if standing.max_score is None:
                standing.max_score = scored_result.points
            else:
                standing.max_score = max(scored_result.points, standing.max_score)
            standing.placement_counts[scored_result.placement - 1] += 1

    for _key, standing in stats_dict.items():
        if standing.games:
            standing.last_place_evasion = 1 - (standing.placement_counts[-1] / standing.games)
        else:
            standing.games = 0

    stats_list = list(stats_dict.values())

    return stats_list


def player_event_games(event, player):
    """Return the player's games on the event in chronological order."""
    player_games = []
    running_total = Fraction(0)
    for game, results in scored_games(event, player=player):
        own = next(result for result in results if result.player.id == player.id)
        running_total += own.score
        player_games.append(
            PlayerGame(
                game=game,
                placement=own.placement,
                points=own.points,
                penalty=own.penalty,
                score=own.score,
                running_total=running_total,
                opponents=[result for result in results if result is not own],
            )
        )
    return player_games
