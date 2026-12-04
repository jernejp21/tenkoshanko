from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from .models import Event
from .stats import event_players, event_standings, player_event_games


def event_list(request):
    events = Event.objects.annotate(
        player_count=Count('players', distinct=True),
        game_count=Count('games', distinct=True),
    )
    return render(request, 'statistika/event_list.html', {'events': events})


def event_detail(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    context = {
        'event': event,
        'rules': event.scoring_rules,
        'standings': event_standings(event),
        'game_count': event.games.count(),
    }
    return render(request, 'statistika/event_detail.html', context)


def player_detail(request, event_id, player_id):
    event = get_object_or_404(Event, pk=event_id)
    player = get_object_or_404(event_players(event), pk=player_id)
    standings = event_standings(event)
    context = {
        'event': event,
        'player': player,
        'standing': next(standing for standing in standings if standing.player.pk == player.pk),
        'ranked_count': sum(standing.rank is not None for standing in standings),
        'games': player_event_games(event, player),
    }
    return render(request, 'statistika/player_detail.html', context)
