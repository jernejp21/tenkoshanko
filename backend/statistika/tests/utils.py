from statistika.models import Game, GameResult


def create_game(event, points_by_player, **game_fields):
    game = Game.objects.create(event=event, **game_fields)
    GameResult.objects.bulk_create(
        GameResult(game=game, player=player, points=points)
        for player, points in points_by_player.items()
    )
    return game
