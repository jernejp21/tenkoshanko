from django import forms
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet

from .models import Event, Player
from .scoring import PLAYERS_PER_GAME
from .templatetags.statistika_format import format_points


class EventAdminForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = '__all__'

    def clean_players(self):
        players = self.cleaned_data['players']
        if self.instance.pk is None:
            return players
        removed_with_games = (
            Player.objects.filter(game_results__game__event=self.instance)
            .exclude(pk__in=players.values('pk'))
            .distinct()
        )
        names = sorted(player.name for player in removed_with_games)
        if names:
            raise ValidationError(
                'Teh igralcev ni mogoče odstraniti, ker že imajo igre na tem dogodku: %(names)s.',
                params={'names': ', '.join(names)},
            )
        return players


class GameResultFormSet(BaseInlineFormSet):
    # Set by the admin inline when the game's event is known; limits the player choices.
    event_id = None

    def add_fields(self, form, index):
        super().add_fields(form, index)
        if self.event_id is not None and 'player' in form.fields:
            player_field = form.fields['player']
            player_field.queryset = player_field.queryset.filter(events=self.event_id)
            player_field.error_messages['invalid_choice'] = (
                'Izbrani igralec ni prijavljen na ta dogodek.'
            )

    def clean(self):
        if any(self.errors):
            super().clean()
            return
        rows = [
            form.cleaned_data
            for form in self.forms
            if form.cleaned_data and not self._should_delete_form(form)
        ]
        if len(rows) != PLAYERS_PER_GAME:
            raise ValidationError(f'Igra mora imeti natanko {PLAYERS_PER_GAME} igralce.')

        errors = []
        players = [row['player'] for row in rows]
        duplicates = sorted({player.name for player in players if players.count(player) > 1})
        if duplicates:
            errors.append(
                'Vsak igralec je lahko v igri le enkrat (podvojeni: '
                + ', '.join(duplicates)
                + ').'
            )
        if self.instance.event_id is not None:
            event = self.instance.event
            registered = set(event.players.values_list('pk', flat=True))
            outsiders = sorted({player.name for player in players if player.pk not in registered})
            if outsiders:
                errors.append(
                    f'Ti igralci niso prijavljeni na dogodek »{event}«: {", ".join(outsiders)}.'
                )
            rules = event.scoring_rules
            points_total = sum(row['points'] for row in rows)
            deposit = self.instance.deposit or 0
            total = points_total + deposit
            if event.check_points_sum and total != rules.expected_points_sum:
                errors.append(
                    f'Vsota končnih točk ({format_points(points_total)}) in pologa '
                    f'({format_points(deposit)}) je {format_points(total)}, morala pa bi biti '
                    f'{format_points(rules.expected_points_sum)} '
                    f'(4 × {format_points(rules.starting_points)} začetnih točk). '
                    'Preverjanje vsote lahko izklopite v nastavitvah dogodka.'
                )
        if errors:
            raise ValidationError(errors)
        super().clean()
