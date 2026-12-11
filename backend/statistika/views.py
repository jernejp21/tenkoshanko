from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from .models import Event
from .stats import event_players, event_stats, player_event_games


def event_list(request):
    events = Event.objects.filter(visible=True).annotate(
        player_count=Count('players', distinct=True)
    )
    return render(request, 'statistika/event_list.html', {'events': events})

def ordered_standings(event, type_str):
    stats = event_stats(event)
    played_sorted_stats = stats
    played = [standing for standing in stats if standing.games]

    def by_name(standing):
        return (standing.player.name.casefold(), standing.player.pk)

    if type_str == 'standings':
        played_sorted_stats = sorted(played,
                                     key=lambda s: (-s.total, s.average_placement, by_name(s)))
    elif type_str == 'top_score':
        played_sorted_stats = sorted(played, key=lambda s: -s.max_score)
    elif type_str == 'last_place_evasion':
        played_sorted_stats = sorted(played, key=lambda s: -s.last_place_evasion)

    for index, standing in enumerate(played_sorted_stats):
        if index and standing.total == played_sorted_stats[index - 1].total:
            standing.rank = played_sorted_stats[index - 1].rank
        else:
            standing.rank = index + 1

    non_played = [standing for standing in stats if not standing.games]
    sorted_non_played = sorted(non_played, key=by_name)

    return played_sorted_stats + sorted_non_played



def event_detail(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    context = {
        'event': event,
        'rules': event.scoring_rules,
        'standings': ordered_standings(event, 'standings'),
        'top_score': ordered_standings(event, 'top_score'),
        'last_place_evasion': ordered_standings(event, 'last_place_evasion')
    }
    return render(request, 'statistika/event_detail.html', context)


def player_detail(request, event_id, player_id):
    event = get_object_or_404(Event, pk=event_id)
    player = get_object_or_404(event_players(event), pk=player_id)
    standings = ordered_standings(event, 'standings')
    context = {
        'event': event,
        'player': player,
        'standing': next(standing for standing in standings if standing.player.pk == player.pk),
        'ranked_count': sum(standing.rank is not None for standing in standings),
        'games': player_event_games(event, player),
    }
    return render(request, 'statistika/player_detail.html', context)
