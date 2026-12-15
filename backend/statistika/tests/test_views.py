import datetime
from fractions import Fraction

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import translation

from statistika.models import Event, Player
from statistika.stats import event_stats
from statistika.views import ordered_standings

from .utils import create_game


class StatisticsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.event = Event.objects.create(
            name='Turnir', date=datetime.date(2025, 5, 3), location='Ljubljana'
        )
        cls.ana, cls.bojan, cls.cene, cls.darja, cls.eva = players = [
            Player.objects.create(name=name) for name in ('Ana', 'Bojan', 'Cene', 'Darja', 'Eva')
        ]
        cls.event.players.set(players)
        cls.outsider = Player.objects.create(name='Zunanji')
        # +17,4 / +6,1 / -6,0 / -17,5
        create_game(cls.event, {cls.ana: 32400, cls.bojan: 31100, cls.cene: 29000, cls.darja: 27500})
        # Bojan and Cene tied for 1st (+15,0 each), Ana and Darja tied for 3rd (-15,0 each).
        create_game(cls.event, {cls.ana: 25000, cls.bojan: 35000, cls.cene: 35000, cls.darja: 25000})


class EventStandingsTests(StatisticsTestCase):
    def test_standings(self):
        ordered_stats = ordered_standings(self.event, 'standings')
        self.assertEqual(
            [
                (s.player.name, s.rank, s.games, s.total, s.placement_counts, s.average_placement)
                for s in ordered_stats
            ],
            [
                ('Bojan', 1, 2, Fraction(21100, 1000), [1, 1, 0, 0], Fraction(3, 2)),
                ('Cene', 2, 2, Fraction(9.0), [1, 0, 1, 0], 2),
                ('Ana', 3, 2, Fraction(2400, 1000), [1, 0, 1, 0], 2),
                ('Darja', 4, 2, Fraction(-32500, 1000), [0, 0, 1, 1], Fraction(7, 2)),
                ('Eva', None, 0, 0, [0, 0, 0, 0], None),
            ],
        )

    def test_equal_totals_share_rank(self):
        event = Event.objects.create(name='Drugi turnir', date=datetime.date(2025, 6, 1))
        event.players.set([self.ana, self.bojan, self.cene, self.darja])
        create_game(event, {self.ana: 35000, self.bojan: 35000, self.cene: 25000, self.darja: 25000})
        ordered_stats = ordered_standings(event, 'standings')
        self.assertEqual(
            [(s.player.name, s.rank) for s in ordered_stats],
            [('Ana', 1), ('Bojan', 1), ('Cene', 3), ('Darja', 3)],
        )


class PublicViewsTests(StatisticsTestCase):
    def test_event_list(self):
        response = self.client.get(reverse('statistika:event_list'))
        self.assertContains(response, self.event.get_absolute_url())
        self.assertContains(response, 'Ljubljana')

    def test_hidden_event_is_not_listed(self):
        Event.objects.create(name='Skriti turnir', date=datetime.date(2025, 6, 1), visible=False)
        response = self.client.get(reverse('statistika:event_list'))
        self.assertEqual(list(response.context['events']), [self.event])

    def test_event_detail(self):
        response = self.client.get(self.event.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        for text in ('+ 21,1', '+ 9,0', '+ 2,4', '▲ 32,5', '1,50', 'Eva'):
            self.assertContains(response, text)

    def test_seating_overview_groups_tables_by_game_and_preserves_order(self):
        self.event.seating_overview = (
            f'{self.ana.pk}-{self.bojan.pk}\n'
            f'{self.cene.pk}-{self.darja.pk}\n\n'
            f'{self.eva.pk}'
        )
        self.event.save(update_fields=['seating_overview'])

        response = self.client.get(reverse('statistika:seating_overview', args=[self.event.pk]))

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertEqual(content.count('<div class="seating-game">'), 2)
        self.assertEqual(content.count('Miza 1'), 2)
        self.assertEqual(content.count('Miza 2'), 1)
        self.assertEqual('<td><span class="ton">東</span> Ana</td>' in content, True)
        self.assertEqual('<td><span class="nan">南</span> Bojan</td>' in content, True)
        self.assertEqual('<td><span class="nan">北</span> Cene</td>' in content, False)
        self.assertIn('Igra 1', content)
        self.assertIn('Igra 2', content)

    def test_player_detail(self):
        url = reverse('statistika:player_detail', args=[self.event.pk, self.ana.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['standing'].rank, 3)
        self.assertEqual(
            [(game.placement, game.score, game.running_total) for game in response.context['games']],
            [(1, Fraction(17400, 1000), Fraction(17400, 1000)), (3, Fraction(-15.0), Fraction(2400, 1000))],
        )
        for text in ('+ 17,4', '▲ 15,0', '+ 2,4', 'Bojan'):
            self.assertContains(response, text)

    def test_player_not_on_event_returns_404(self):
        url = reverse('statistika:player_detail', args=[self.event.pk, self.outsider.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_penalty_is_subtracted_from_result_but_keeps_placement(self):
        event = Event.objects.create(name='Turnir s kaznijo', date=datetime.date(2025, 6, 1))
        event.players.set([self.ana, self.bojan, self.cene, self.darja])
        create_game(
            event,
            {self.ana: 32400, self.bojan: 31100, self.cene: 29000, self.darja: 27500},
            penalties={self.ana: 20},
        )

        response = self.client.get(event.get_absolute_url())
        self.assertEqual(
            [(s.player.name, s.total, s.placement_counts) for s in response.context['standings']],
            [
                ('Bojan', Fraction(6100, 1000), [0, 1, 0, 0]),
                ('Ana', Fraction(-2600, 1000), [1, 0, 0, 0]),
                ('Cene', Fraction(-6.0), [0, 0, 1, 0]),
                ('Darja', Fraction(-17500, 1000), [0, 0, 0, 1]),
            ],
        )

        url = reverse('statistika:player_detail', args=[event.pk, self.ana.pk])
        response = self.client.get(url)
        self.assertEqual(
            [(game.placement, game.penalty, game.score) for game in response.context['games']],
            [(1, 20, Fraction(-2600, 1000))],
        )
        self.assertContains(response, '20')


class LanguageTests(StatisticsTestCase):
    def setUp(self):
        # A request to an English page leaves English active in this thread.
        self.addCleanup(translation.deactivate)

    def test_language_menu_preserves_page_and_query(self):
        response = self.client.get(f'{self.event.get_absolute_url()}?sort=standings')
        self.assertContains(response, '<div class="language-menu">')
        self.assertContains(response, '>SL &#9662;</button>', html=False)
        self.assertContains(response, 'lang="sl" aria-current="true"')
        self.assertContains(response, f'href="/en/dogodek/{self.event.pk}/?sort=standings" lang="en"')

        response = self.client.get(f'/en/dogodek/{self.event.pk}/?sort=standings')
        self.assertContains(response, '>EN &#9662;</button>', html=False)
        self.assertContains(response, 'lang="en" aria-current="true"')
        self.assertContains(response, f'href="/dogodek/{self.event.pk}/?sort=standings" lang="sl"')

    def test_slovenian_is_default_regardless_of_browser_language(self):
        headers = {'accept-language': 'en'}
        response = self.client.get(self.event.get_absolute_url(), headers=headers)
        self.assertContains(response, '<html lang="sl">')
        self.assertContains(response, 'Lestvica')
        self.assertContains(response, f'<a href="/en/dogodek/{self.event.pk}/" lang="en"')

        response = self.client.get(reverse('admin:login'), headers=headers)
        self.assertContains(response, '<html lang="sl"')

    def test_admin_in_english(self):
        user = get_user_model().objects.create_superuser('admin', 'admin@example.com', 'geslo')
        self.client.force_login(user)
        with translation.override('en'):
            url = reverse('admin:statistika_event_change', args=[self.event.pk])
        self.assertEqual(url, f'/en/admin/statistika/event/{self.event.pk}/change/')
        response = self.client.get(url)
        self.assertContains(response, '<html lang="en"')
        for text in ('Mahjong Statistics', 'Scoring', 'starting points', 'Add game', 'Event games'):
            self.assertContains(response, text)
        self.assertContains(response, f'<a href="/admin/statistika/event/{self.event.pk}/change/" lang="sl"')

        response = self.client.post(url, {'name': 'Turnir', 'date': '2025-05-03', 'starting_points': 30000,
                                          'return_points': 25000, 'uma_1': 0, 'uma_2': 0, 'uma_3': 0,
                                          'uma_4': 0})
        self.assertContains(response, 'Return points must not be lower than starting points.')

    def test_pages_in_english(self):
        with translation.override('en'):
            event_url = self.event.get_absolute_url()
            player_url = reverse('statistika:player_detail', args=[self.event.pk, self.ana.pk])
            pages = {
                reverse('statistika:event_list'): ['Location', '2025-05-03', event_url],
                event_url: ['Standings', '+ 21.1', '▲ 32.5', '1.50', 'Starting points: 30,000', player_url],
                player_url: ['3 of 4', 'Date and time', '+ 17.4', '32,400'],
            }
        for url, texts in pages.items():
            with self.subTest(url=url):
                self.assertTrue(url.startswith('/en/'))
                response = self.client.get(url)
                self.assertContains(response, '<html lang="en">')
                for text in texts:
                    self.assertContains(response, text)
                # Link to the same page in Slovenian.
                self.assertContains(response, f'<a href="{url.removeprefix("/en")}" lang="sl"')
