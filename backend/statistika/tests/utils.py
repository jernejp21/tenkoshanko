from statistika.models import Game, GameResult


def create_game(event, points_by_player, penalties=None, **game_fields):
    penalties = penalties or {}
    game = Game.objects.create(event=event, **game_fields)
    GameResult.objects.bulk_create(
        GameResult(game=game, player=player, points=points, penalty=penalties.get(player, 0))
        for player, points in points_by_player.items()
    )
    return game
