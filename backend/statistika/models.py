from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from .scoring import EMA_RETURN_POINTS, EMA_STARTING_POINTS, EMA_UMA, ScoringRules
from .translations import translate, translate_lazy as T


class Player(models.Model):
    name = models.CharField(T('models.player.player_name'), max_length=100)
    country = models.CharField(T('models.player.country'), max_length=100)
    ema_number = models.CharField(T('models.player.ema_number'), max_length=8, blank=True, null=True)

    class Meta:
        ordering = ['id']
        verbose_name = T('models.player.name')
        verbose_name_plural = T('models.player.name_plural')

    def __str__(self):
        ret_str = f"{self.name} (#{self.id})"
        return ret_str


class Event(models.Model):
    name = models.CharField(T('models.event.event_name'), max_length=200)
    date = models.DateField(T('models.event.date'))
    location = models.CharField(T('models.event.location'), max_length=200, blank=True)
    visible = models.BooleanField(
        T('models.event.visible'),
        default=True,
        help_text=T('models.event.visible_help'),
    )
    players = models.ManyToManyField(
        Player, related_name='events', blank=True, verbose_name=T('models.event.players')
    )
    starting_points = models.PositiveIntegerField(
        T('models.event.starting_points'),
        default=EMA_STARTING_POINTS,
        help_text=T('models.event.starting_points_help'),
    )
    return_points = models.PositiveIntegerField(
        T('models.event.return_points'),
        default=EMA_RETURN_POINTS,
        help_text=T('models.event.return_points_help'),
    )
    uma_1 = models.IntegerField(T('models.event.uma_1'), default=EMA_UMA[0])
    uma_2 = models.IntegerField(T('models.event.uma_2'), default=EMA_UMA[1])
    uma_3 = models.IntegerField(T('models.event.uma_3'), default=EMA_UMA[2])
    uma_4 = models.IntegerField(T('models.event.uma_4'), default=EMA_UMA[3])
    check_points_sum = models.BooleanField(
        T('models.event.check_points_sum'),
        default=True,
        help_text=T('models.event.check_points_sum_help'),
    )
    seating_overview = models.TextField(
        T('models.event.seating_overview'),
        blank=True,
        help_text=T('models.event.seating_overview_help'),
    )

    class Meta:
        ordering = ['-date', 'name']
        verbose_name = T('models.event.name')
        verbose_name_plural = T('models.event.name_plural')

    def __str__(self):
        return f"{self.name}"

    def get_absolute_url(self):
        return reverse('statistika:event_detail', args=[self.id])

    @property
    def uma(self):
        return (self.uma_1, self.uma_2, self.uma_3, self.uma_4)

    @property
    def scoring_rules(self):
        return ScoringRules(self.starting_points, self.return_points, self.uma)

    def clean(self):
        errors = {}
        if (
            self.starting_points is not None
            and self.return_points is not None
            and self.return_points < self.starting_points
        ):
            errors['return_points'] = translate('errors.return_points')
        if None not in self.uma and sum(self.uma) != 0:
            errors[NON_FIELD_ERRORS] = translate('errors.uma_sum')
        if errors:
            raise ValidationError(errors)


class Game(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name='games', verbose_name=T('models.game.event')
    )
    played_at = models.DateTimeField(T('models.game.played_at'), default=timezone.now)
    deposit = models.PositiveIntegerField(
        T('models.game.deposit'),
        default=0,
        help_text=T('models.game.deposit_help'),
    )

    class Meta:
        ordering = ['pk']
        verbose_name = T('models.game.name')
        verbose_name_plural = T('models.game.name_plural')

    def __str__(self):
        if self.id is None:
            return translate('admin.new_game')
        played_at = date_format(timezone.localtime(self.played_at), 'SHORT_DATETIME_FORMAT')
        return translate('admin.game_label', {'pk': self.id, 'played_at': played_at})


class GameResult(models.Model):
    game = models.ForeignKey(
        Game, on_delete=models.CASCADE, related_name='results', verbose_name=T('models.result.game')
    )
    player = models.ForeignKey(
        Player,
        on_delete=models.PROTECT,
        related_name='game_results',
        verbose_name=T('models.result.player'),
    )
    points = models.IntegerField(
        T('models.result.points'), help_text=T('models.result.points_help')
    )
    penalty = models.PositiveIntegerField(
        T('models.result.penalty'),
        default=0,
        help_text=T('models.result.penalty_help'),
    )

    class Meta:
        ordering = ['-points', 'pk']
        verbose_name = T('models.result.name')
        verbose_name_plural = T('models.result.name_plural')
        constraints = [
            models.UniqueConstraint(
                fields=['game', 'player'],
                name='unique_player_per_game',
                violation_error_message=T('models.result.unique_player'),
            ),
        ]

    def __str__(self):
        player = self.player if self.player.id is not None else '?'
        return f"{player} - {self.points}"
