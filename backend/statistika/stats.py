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


@dataclass
class Standing:
    player: Player
    rank: int | None = None
    games: int = 0
    total: Fraction = Fraction(0)
    placement_counts: list[int] = field(default_factory=lambda: [0] * PLAYERS_PER_GAME)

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
    score: Fraction
    running_total: Fraction
    opponents: list[ScoredResult]


def score_game(game, rules):
    """Return the game's results sorted by placement, or ``[]`` if the game is incomplete."""
    results = list(game.results.all())
    if len(results) != PLAYERS_PER_GAME:
        return []
    calculated = calculate_game([result.points for result in results], rules)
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


def event_standings(event):
    """Return the event's standings; players without games are listed last and have no rank."""
    standings = {player.pk: Standing(player) for player in event_players(event)}
    for _game, results in scored_games(event):
        for scored_result in results:
            standing = standings[scored_result.player.pk]
            standing.games += 1
            standing.total += scored_result.score
            standing.placement_counts[scored_result.placement - 1] += 1

    def by_name(standing):
        return (standing.player.name.casefold(), standing.player.pk)

    played = sorted(
        (standing for standing in standings.values() if standing.games),
        key=lambda standing: (-standing.total, standing.average_placement, by_name(standing)),
    )
    for index, standing in enumerate(played):
        if index and standing.total == played[index - 1].total:
            standing.rank = played[index - 1].rank
        else:
            standing.rank = index + 1
    not_played = sorted(
        (standing for standing in standings.values() if not standing.games), key=by_name
    )
    return played + not_played


def player_event_games(event, player):
    """Return the player's games on the event in chronological order."""
    player_games = []
    running_total = Fraction(0)
    for game, results in scored_games(event, player=player):
        own = next(result for result in results if result.player.pk == player.pk)
        running_total += own.score
        player_games.append(
            PlayerGame(
                game=game,
                placement=own.placement,
                points=own.points,
                score=own.score,
                running_total=running_total,
                opponents=[result for result in results if result is not own],
            )
        )
    return player_games
