from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from .scoring import EMA_RETURN_POINTS, EMA_STARTING_POINTS, EMA_UMA, ScoringRules


class Player(models.Model):
    name = models.CharField('ime', max_length=100)
    country = models.CharField('država', max_length=100)
    ema_number = models.CharField('EMA številka', max_length=8, blank=True, null=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'igralec'
        verbose_name_plural = 'igralci'

    def __str__(self):
        ret_str = f"ID: {self.pk} | {self.name}"
        return ret_str


class Event(models.Model):
    name = models.CharField('ime', max_length=200)
    date = models.DateField('datum')
    location = models.CharField('kraj', max_length=200, blank=True)
    visible = models.BooleanField(
        'prikaži dogodek',
        default=True,
        help_text='Viden dogodek je prikazan v seznamu dogodkov na javni strani. Skrit dogodek ni '
        'na seznamu, je pa še vedno dostopen prek neposredne povezave.',
    )
    players = models.ManyToManyField(
        Player, related_name='events', blank=True, verbose_name='igralci'
    )
    starting_points = models.PositiveIntegerField(
        'začetne točke',
        default=EMA_STARTING_POINTS,
        help_text='Točke, s katerimi vsak igralec začne igro.',
    )
    return_points = models.PositiveIntegerField(
        'vračilo',
        default=EMA_RETURN_POINTS,
        help_text='Odšteje se od končnih točk. Razlika do začetnih točk (× 4) je oka, '
        'ki pripade 1. mestu.',
    )
    uma_1 = models.IntegerField('uma za 1. mesto', default=EMA_UMA[0])
    uma_2 = models.IntegerField('uma za 2. mesto', default=EMA_UMA[1])
    uma_3 = models.IntegerField('uma za 3. mesto', default=EMA_UMA[2])
    uma_4 = models.IntegerField('uma za 4. mesto', default=EMA_UMA[3])
    check_points_sum = models.BooleanField(
        'preverjaj vsoto točk',
        default=True,
        help_text='Vsota končnih točk in pologa v vsaki igri mora biti enaka 4 × začetne točke.',
    )

    class Meta:
        ordering = ['-date', 'name']
        verbose_name = 'dogodek'
        verbose_name_plural = 'dogodki'

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('statistika:event_detail', args=[self.pk])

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
            errors['return_points'] = 'Vračilo ne sme biti manjše od začetnih točk.'
        if None not in self.uma and sum(self.uma) != 0:
            errors[NON_FIELD_ERRORS] = 'Vsota ume za vsa štiri mesta mora biti 0.'
        if errors:
            raise ValidationError(errors)


class Game(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name='games', verbose_name='dogodek'
    )
    played_at = models.DateTimeField('datum in čas', default=timezone.now)
    deposit = models.PositiveIntegerField(
        'polog',
        default=0,
        help_text='Ostanek točk ob koncu igre, ki ni vštet v končne točke igralcev. Riči palčke.',
    )

    class Meta:
        ordering = ['pk']
        verbose_name = 'igra'
        verbose_name_plural = 'igre'

    def __str__(self):
        if self.pk is None:
            return 'Nova igra'
        played_at = date_format(timezone.localtime(self.played_at), 'SHORT_DATETIME_FORMAT')
        return f'Igra {self.pk} ({played_at})'


class GameResult(models.Model):
    game = models.ForeignKey(
        Game, on_delete=models.CASCADE, related_name='results', verbose_name='igra'
    )
    player = models.ForeignKey(
        Player, on_delete=models.PROTECT, related_name='game_results', verbose_name='igralec'
    )
    points = models.IntegerField('končne točke',
                                 help_text='Končne točke igralca v igri. Vpiši kot 25000, 45700 itd.')
    penalty = models.PositiveIntegerField(
        'kazni',
        default=0,
        help_text='Točke, ki se odštejejo od končnega rezultata igralca. Ne vplivajo na uvrstitev. Vpiši kot 1, 10, 20.',
    )

    class Meta:
        ordering = ['-points', 'pk']
        verbose_name = 'rezultat igralca'
        verbose_name_plural = 'rezultati igralcev'
        constraints = [
            models.UniqueConstraint(
                fields=['game', 'player'],
                name='unique_player_per_game',
                violation_error_message='Ta igralec je v tej igri že vpisan.',
            ),
        ]

    def __str__(self):
        player = self.player if self.player_id is not None else '?'
        return f'{player} ({self.points})'
