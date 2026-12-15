from urllib.parse import urlencode

from django.contrib import admin
from django.db.models import Count, Prefetch
from django.http import QueryDict
from django.urls import reverse
from django.utils.html import format_html
from django.utils import timezone

from .forms import EventAdminForm, GameResultFormSet
from .models import Event, Game, GameResult, Player
from .scoring import PLAYERS_PER_GAME
from .stats import score_game
from .templatetags.statistika_format import format_points, format_score
from .translations import translate, translate_lazy as T

admin.site.site_header = T('admin.site_header')
admin.site.site_title = T('admin.site_header')
admin.site.index_title = T('admin.index_title')


def requested_event_id(request):
    """Event preselected by the URL (``?event=<id>`` or a changelist filter by event)."""
    value = request.GET.get('event')
    if not value:
        changelist_filters = QueryDict(request.GET.get('_changelist_filters', ''))
        value = changelist_filters.get('event__id__exact')
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', "country", "ema_number")
    list_display_links = ('id', 'name', "country", "ema_number")
    search_fields = ('name',)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    form = EventAdminForm
    list_display = ('name', 'date', 'location', 'player_count', 'visible')
    search_fields = ('name', 'location')
    filter_horizontal = ('players',)
    readonly_fields = ('games_overview',)
    fieldsets = (
        (None, {'fields': ('name', 'date', 'location', 'visible', 'players')}),
        (
            T('admin.scoring'),
            {
                'fields': (
                    'starting_points',
                    'return_points',
                    ('uma_1', 'uma_2', 'uma_3', 'uma_4'),
                    'check_points_sum',
                ),
                'description': T('admin.scoring_description'),
            },
        ),
        (T('admin.seating'), {'fields': ('seating_overview',)}),
        (T('admin.games'), {'fields': ('games_overview',)}),
    )
    
    def get_form(self, request, obj=None, change=False, **kwargs):
        form = super(EventAdmin, self).get_form(request, obj, **kwargs)
        form.base_fields['players'].widget.can_add_related = False
        return form

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                player_count=Count('players', distinct=True),
            )
        )

    @admin.display(description=T('admin.event_player_count'), ordering='player_count')
    def player_count(self, obj):
        return obj.player_count

    @admin.display(description=T('admin.event_games'))
    def games_overview(self, obj):
        if obj is None or obj.id is None:
            return translate('admin.event_games_unsaved')
        changelist_filter = f'event__id__exact={obj.id}'
        changelist_url = f'{reverse("admin:statistika_game_changelist")}?{changelist_filter}'
        add_url = '{}?{}'.format(
            reverse('admin:statistika_game_add'),
            urlencode({'event': obj.id, '_changelist_filters': changelist_filter}),
        )
        return format_html(
            '<a href="{}">{}</a> &nbsp;|&nbsp; <a href="{}">{}</a>',
            changelist_url,
            translate('admin.event_game_list', {'count': obj.games.count()}),
            add_url,
            translate('admin.event_add_game'),
        )


class GameResultInline(admin.TabularInline):
    model = GameResult
    formset = GameResultFormSet
    fields = ('player', 'points', 'penalty', 'placement', 'score')
    readonly_fields = ('placement', 'score')
    min_num = PLAYERS_PER_GAME
    max_num = PLAYERS_PER_GAME
    extra = 0
    can_delete = False

    def __init__(self, parent_model, admin_site):
        super().__init__(parent_model, admin_site)
        self._scored_results = {}

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        if request.method == 'POST':
            event_id = request.POST.get('event')
        elif obj is not None and obj.event_id is not None:
            event_id = obj.event_id
        else:
            event_id = requested_event_id(request)
        try:
            formset.event_id = int(event_id)
        except (TypeError, ValueError):
            formset.event_id = None
        return formset
    
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == 'player':
            formfield.widget.can_add_related = False
            formfield.widget.can_change_related = False
            formfield.widget.can_view_related = False
            formfield.widget.can_delete_related = False
        return formfield

    def _scored_result(self, obj):
        if obj is None or obj.id is None:
            return None
        if obj.game_id not in self._scored_results:
            game = Game.objects.select_related('event').get(pk=obj.game_id)
            self._scored_results[obj.game_id] = {
                scored.result.id: scored for scored in score_game(game, game.event.scoring_rules)
            }
        return self._scored_results[obj.game_id].get(obj.id)

    @admin.display(description=T('admin.result_placement'))
    def placement(self, obj):
        scored = self._scored_result(obj)
        return f'{scored.placement}.' if scored else '–'

    @admin.display(description=T('admin.result_score'))
    def score(self, obj):
        scored = self._scored_result(obj)
        return format_score(scored.score) if scored else '–'


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    inlines = (GameResultInline,)
    fields = ('event', 'played_at', 'deposit')
    list_display = ('id', 'date_time_string', 'event', 'results_summary', 'deposit')
    list_display_links = ('id', 'date_time_string', 'event')
    list_filter = ('event',)
    list_select_related = ('event',)
    ordering = ('-pk',)

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .prefetch_related(
                Prefetch('results', queryset=GameResult.objects.select_related('player'))
            )
        )
        
    def get_form(self, request, obj=None, change=False, **kwargs):
        form = super(GameAdmin, self).get_form(request, obj, **kwargs)
        form.base_fields['event'].widget.can_add_related = False
        form.base_fields['event'].widget.can_change_related = False
        form.base_fields['event'].widget.can_view_related = False
        return form

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        event_id = requested_event_id(request)
        if event_id is not None:
            initial['event'] = event_id
        return initial

    @admin.display(description=T('admin.game_results_summary'))
    def results_summary(self, obj):
        return ', '.join(
            f'{result.player.name} ({format_points(result.points)})' for result in obj.results.all()
        )
        
    @admin.display(description=T('admin.game_date_time'))
    def date_time_string(self, obj):
        str_format = timezone.localtime(obj.played_at).strftime("%Y-%m-%d %H:%M")
        return str_format
