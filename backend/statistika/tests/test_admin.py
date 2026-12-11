import datetime
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from statistika.models import Event, Game, Player

from .utils import create_game

EMA_GAME = (32400, 31100, 29000, 27500)


class AdminTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = get_user_model().objects.create_superuser(
            'admin', 'admin@example.com', 'geslo'
        )
        cls.players = [
            Player.objects.create(name=name) for name in ('Ana', 'Bojan', 'Cene', 'Darja', 'Eva')
        ]
        cls.outsider = Player.objects.create(name='Zunanji')
        cls.event = Event.objects.create(name='Turnir', date=datetime.date(2025, 5, 3))
        cls.event.players.set(cls.players)

    def setUp(self):
        self.client.force_login(self.superuser)

    def assert_saved(self, response):
        if response.status_code != 302:
            errors = list(response.context['errors']) if response.context else []
            self.fail(f'Shranjevanje ni uspelo ({response.status_code}): {errors}')


class GameAdminTests(AdminTestCase):
    add_url = reverse('admin:statistika_game_add')

    def game_data(self, players, points=EMA_GAME, penalties=(0,) * 4, deposit=0):
        data = {
            'event': self.event.pk,
            'played_at_0': '2025-05-03',
            'played_at_1': '14:30:00',
            'deposit': deposit,
            'results-TOTAL_FORMS': len(players),
            'results-INITIAL_FORMS': 0,
            'results-MIN_NUM_FORMS': 4,
            'results-MAX_NUM_FORMS': 4,
        }
        for index, (player, player_points, penalty) in enumerate(zip(players, points, penalties)):
            data[f'results-{index}-player'] = player.pk if player else ''
            data[f'results-{index}-points'] = player_points
            data[f'results-{index}-penalty'] = penalty
        return data

    def assert_rejected(self, response, message):
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, message)
        self.assertFalse(Game.objects.exists())

    def test_valid_game_is_saved_and_scored(self):
        response = self.client.post(self.add_url, self.game_data(self.players[:4]))
        self.assert_saved(response)
        game = Game.objects.get()
        self.assertEqual(
            sorted((result.player.name, result.points) for result in game.results.all()),
            [('Ana', 32400), ('Bojan', 31100), ('Cene', 29000), ('Darja', 27500)],
        )
        response = self.client.get(reverse('admin:statistika_game_change', args=[game.pk]))
        for score in ('+ 17,4', '+ 6,1', '▲ 6,0', '▲ 17,5'):
            self.assertContains(response, score)

    def test_player_not_registered_on_event_is_rejected(self):
        players = [*self.players[:3], self.outsider]
        response = self.client.post(self.add_url, self.game_data(players))
        self.assert_rejected(response, 'Izbrani igralec ni prijavljen na ta dogodek.')

    def test_duplicate_player_is_rejected(self):
        players = [self.players[0], self.players[0], *self.players[1:3]]
        response = self.client.post(self.add_url, self.game_data(players))
        self.assert_rejected(response, 'Vsak igralec je lahko v igri le enkrat (podvojeni: Ana).')

    def test_wrong_points_sum_is_rejected(self):
        data = self.game_data(self.players[:4], points=(32400, 31100, 29000, 27400))
        response = self.client.post(self.add_url, data)
        self.assert_rejected(
            response,
            'Vsota končnih točk (119.900) in pologa (0) je 119.900, morala pa bi biti 120.000',
        )

    def test_deposit_counts_towards_points_sum(self):
        response = self.client.post(self.add_url, self.game_data(self.players[:4], deposit=1000))
        self.assert_rejected(
            response,
            'Vsota končnih točk (120.000) in pologa (1.000) je 121.000, morala pa bi biti 120.000',
        )

        data = self.game_data(self.players[:4], points=(32400, 31100, 29000, 26500), deposit=1000)
        self.assert_saved(self.client.post(self.add_url, data))
        self.assertEqual(Game.objects.get().deposit, 1000)

    def test_penalties_are_saved(self):
        data = self.game_data(self.players[:4], penalties=(20000, 0, 0, 0))
        self.assert_saved(self.client.post(self.add_url, data))
        self.assertEqual(
            sorted(Game.objects.get().results.values_list('player__name', 'penalty')),
            [('Ana', 20000), ('Bojan', 0), ('Cene', 0), ('Darja', 0)],
        )

    def test_points_sum_check_can_be_disabled(self):
        Event.objects.filter(pk=self.event.pk).update(check_points_sum=False)
        data = self.game_data(self.players[:4], points=(32400, 31100, 29000, 27400))
        self.assert_saved(self.client.post(self.add_url, data))

    def test_existing_game_can_be_edited(self):
        game = create_game(self.event, dict(zip(self.players[:4], EMA_GAME)))
        data = self.game_data(self.players[:4], points=(40000, 30000, 25000, 25000))
        data['results-INITIAL_FORMS'] = 4
        for index, player in enumerate(self.players[:4]):
            data[f'results-{index}-id'] = game.results.get(player=player).pk
            data[f'results-{index}-game'] = game.pk
        response = self.client.post(
            reverse('admin:statistika_game_change', args=[game.pk]), data
        )
        self.assert_saved(response)
        self.assertEqual(
            sorted(game.results.values_list('player__name', 'points')),
            [('Ana', 40000), ('Bojan', 30000), ('Cene', 25000), ('Darja', 25000)],
        )

    def test_game_needs_four_players(self):
        response = self.client.post(self.add_url, self.game_data([*self.players[:3], None]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Game.objects.exists())

        response = self.client.post(self.add_url, self.game_data(self.players[:3]))
        self.assert_rejected(response, 'Igra mora imeti natanko 4 igralce.')

    def test_add_form_offers_only_players_of_preselected_event(self):
        changelist_filters = urlencode({'event__id__exact': self.event.pk})
        for query in (
            urlencode({'event': self.event.pk}),
            urlencode({'_changelist_filters': changelist_filters}),
        ):
            with self.subTest(query=query):
                response = self.client.get(f'{self.add_url}?{query}')
                self.assertContains(response, f'<option value="{self.event.pk}" selected>')
                self.assertContains(response, 'Eva')
                self.assertNotContains(response, 'Zunanji')


class EventAdminTests(AdminTestCase):
    def event_data(self, players):
        return {
            'name': self.event.name,
            'date': '2025-05-03',
            'location': '',
            'visible': 'on',
            'players': [player.pk for player in players],
            'starting_points': 30000,
            'return_points': 30000,
            'uma_1': 15000,
            'uma_2': 5000,
            'uma_3': -5000,
            'uma_4': -15000,
            'check_points_sum': 'on',
        }

    def test_player_with_games_cannot_be_removed_from_event(self):
        create_game(self.event, dict(zip(self.players[:4], EMA_GAME)))
        url = reverse('admin:statistika_event_change', args=[self.event.pk])

        response = self.client.post(url, self.event_data(self.players[1:]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'Teh igralcev ni mogoče odstraniti, ker že imajo igre na tem dogodku: Ana.',
        )
        self.assertIn(self.players[0], self.event.players.all())

        self.assert_saved(self.client.post(url, self.event_data(self.players[:4])))
        self.assertNotIn(self.players[4], self.event.players.all())

    def test_event_can_be_hidden(self):
        data = self.event_data(self.players)
        del data['visible']
        url = reverse('admin:statistika_event_change', args=[self.event.pk])
        self.assert_saved(self.client.post(url, data))
        self.event.refresh_from_db()
        self.assertFalse(self.event.visible)

    def test_invalid_scoring_rules_are_rejected(self):
        cases = [
            ({'return_points': 25000}, 'return_points'),
            ({'uma_4': 15000}, '__all__'),
        ]
        for changes, error_key in cases:
            with self.subTest(changes=changes):
                event = Event(name='Turnir', date=datetime.date(2025, 5, 3), **changes)
                with self.assertRaises(ValidationError) as caught:
                    event.full_clean()
                self.assertIn(error_key, caught.exception.message_dict)
