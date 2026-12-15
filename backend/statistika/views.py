from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from .models import Event
from .stats import event_players, event_stats, player_event_games, event_player_by_id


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
        return (standing.player.name.casefold(), standing.player.id)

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
        'standing': next(standing for standing in standings if standing.player.id == player.id),
        'ranked_count': sum(standing.rank is not None for standing in standings),
        'games': player_event_games(event, player),
    }
    return render(request, 'statistika/player_detail.html', context)

def parse_seating(event: Event) -> dict[int, list[list[str]]]:
    '''Parse a seating string into a list of rows.

    Each line in the seating string represents a table, with player's id separated by '-'.
    Empty lines represent new game.

    Returns a dictionary where each key is a game number (starting from 1) and the value is
    a list of tables of list of palyers for that game.
    
    ret_val = {1: [[1, 2, 3], [4, 5, 6], [7, 8, 9]...]...}
    '''
    ret_val = {}
    current_game = 1
    ret_val[current_game] = []
    seating_str = event.seating_overview

    for line in seating_str.splitlines():
        line = line.strip().split('-')
        if line[0] != '':
            row = [event_player_by_id(event, int(id)).name for id in line]
        else:
            row = []
        #row = [int(player_id.strip()) for player_id in line.split('-') if player_id.strip()]
        if row:
            ret_val[current_game].append(row)
        else:
            current_game += 1
            ret_val[current_game] = []
    return ret_val


def seating_overview(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    context = {
        'event': event,
        'seating_overview': parse_seating(event),
    }
    return render(request, 'statistika/seating_overview.html', context)
