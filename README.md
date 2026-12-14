# Mahjong Statistics

A Django application for tracking statistics for riichi mahjong games played at events (tournaments).

- **Administration** (`/admin/`, login required): players, events, and games.
  - Each player has an automatically assigned ID, a name, a country, and an optional EMA number. Players are shared and can participate in multiple events.
  - Each event has a name, date, location, a “visible” flag, registered players, scoring rules, and any number of games.
    An event that is not visible is omitted from the event list, but its pages remain accessible via a direct
    link (for example, using the “View on site” button in the administration).
  - Each game has a date and time, a riichi pot, and exactly 4 distinct players from the event, with their final scores and penalties.
- **Public pages** (no login required):

  | URL | Content |
  |---|---|
  | `/` | list of visible events |
  | `/dogodek/<id>/` | event standings: total score, number of games, average placement, number of 1st/2nd/3rd/4th places, best score, avoidance of 4th place |
  | `/dogodek/<id>/igralec/<id>/` | player in an event: summary and all their games (placement, points, penalties, score, running total, opponents) |

  Public pages are available in Slovenian and English. The English version uses the same URLs with an `/en/` prefix
  (for example, `/en/dogodek/<id>/`). Switch languages using the SL | EN links in the page header (see [Translations](#translations)).

Statistics are tracked separately for each event.

## Scoring

Only players' final scores and penalties, and the game riichi pot, need to be entered. Placements and scores are always calculated
automatically from the points, penalties, and event rules (they are not stored), so changing the rules immediately affects all games in the event.

- Score = (final points − return points − penalties) / 1000 + uma (+ oka for 1st place).
- **Penalties** (in points) are deducted from a player's score for the game and do not affect placement.
- The default is the **EMA** rules: starting points 30000, return points 30000 (no oka), uma +15 / +5 / −5 / −15.
  All rules can be configured per event (for example, 25000 / 30000 with 20000 oka for 1st place).
- **Ties:** tied players share the higher placement and evenly split the uma (and oka) for the places they occupy.
  Example: 35000 / 35000 / 25000 / 25000 → placements 1, 1, 3, 3 and scores +15.0 / +15.0 / −15.0 / −15.0.
- **Point total validation:** the riichi pot (points left at the end of the game) + the sum of final points in the game must equal
  4 × the starting points. Validation is enabled by default and can be disabled per event.
- Standings are sorted by total score, then by average placement. Players with no games are listed at the bottom.

## Installation and running (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
cd backend
..\.venv\Scripts\python.exe manage.py makemigrations
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py runserver --settings=tenkoshanko.settings_devel
```

Public pages are available at <http://127.0.0.1:8000/> (English version at <http://127.0.0.1:8000/en/>), and the administration
at <http://127.0.0.1:8000/admin/> (English version at <http://127.0.0.1:8000/en/admin/>).

## Entering data

1. **Players → Add**: enter players. You can also add a player using the “+” button next to the player selector on an event.
2. **Events → Add**: enter a name and date, select players, and adjust the “Scoring” section if needed.
   Save the event.
3. On the event page, click **“Add game”** in the “Games” section. The event is already selected, and the player choices are
   limited to players registered for that event. Enter the date and time, riichi pot, and 4 players with their final points and any penalties.
   The “Save and add another” button keeps the event selected so you can quickly enter multiple games in a row.
4. When you open a saved game (or save it using “Save and continue editing”), each player's calculated placement and score are shown.
   Open the public standings using the “View on site” button on the event page.

A player who already has games in an event cannot be removed from that event. A player with recorded games cannot be deleted either.
If you swapped two players' points in a game, correct the points, not the players.

## Translations

Public-page and administration text is stored in JSON files at `backend/statistika/templates/i18n/<language code>.json` (`sl.json`,
`en.json`). All files must have the same keys (this is checked by the tests).

- Text is grouped into nested sections. Templates reference text using a key whose levels are separated by a period,
  for example `{% t "event_list.empty" %}`.
- Text is plain text (no HTML). `{name}` in a string is replaced with the value provided by the template, for example
  `"rank_of": "{rank} of {count}"` and `{% t "player_detail.rank_of" rank=standing.rank count=ranked_count %}`.
- The `format` section defines date formats (`date`, `datetime`, using the format of Django's `date` filter) and ordinal
  numbers (`ordinal`). Decimal and thousands separators are adjusted automatically for the language.
- If text is missing in the selected language, the Slovenian text is used; if it is missing there too, the key is displayed.
- The development server picks up changes to JSON files without a restart; the production server must be restarted.
- **Adding a language:** add a `<code>.json` file containing all keys and add the language to `LANGUAGES` in `settings.py` and
  `settings_devel.py`. Pages in the new language will be available under `/<code>/`.
- Administration text (model and field names, help text, validation errors) is in the `admin`, `models`, and `errors` sections
  of the same JSON files. Django translates its own text (buttons, messages).
- The administration is in Slovenian at `/admin/` and in English at `/en/admin/`. Switch languages using the `SL` / `EN`
  button in the administration header. Entered data (event names, locations, player countries) is not translated.

## Tests

```powershell
cd backend
..\.venv\Scripts\python.exe manage.py test statistika
```

## Structure

- `backend/tenkoshanko/`: Django project settings (`LANGUAGE_CODE='sl'`, `LANGUAGES`, `TIME_ZONE='Europe/Ljubljana'`).
- `backend/statistika/`: application.
  - `models.py`: models.
  - `scoring.py`: scoring.
  - `stats.py`: standings and player statistics.
  - `admin.py` and `forms.py`: administration and input validation.
  - `views.py`, `templates/`, and `static/`: public pages.
  - `translations.py`, `templatetags/statistika_i18n.py`, and `templates/i18n/`: public-page translations.
  - `tests/`: tests.

## Notes

- Staff members who are not superusers need permissions for all models in the `statistika` application, including
  “player results,” which are edited within a game.
- Some administration text (for example, “- Select an option -” and the post-save message) may appear in English
  because it is not included in Django's official Slovenian translation.
- The settings (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`) are for development. They must be adjusted before deploying to a server.
