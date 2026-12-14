# Mahjong statistika

Django aplikacija za vodenje statistike odigranih iger riichi mahjonga na dogodkih (turnirjih).

- **Administracija** (`/admin/`, prijava potrebna): igralci, dogodki in igre.
  - Igralec ima ID (samodejno), ime, državo in EMA št.(poljubno). Igralci so skupni in lahko nastopajo na več dogodkih.
  - Dogodek ima ime, datum, kraj, oznako »viden«, prijavljene igralce, pravila točkovanja in poljubno število iger.
    Dogodek, ki ni viden, ni prikazan v seznamu dogodkov, njegove strani pa so še vedno dostopne prek neposredne
    povezave (npr. z gumbom »Poglej na strani« v administraciji).
  - Igra ima datum in čas, polog ter natanko 4 različne igralce dogodka z njihovimi končnimi točkami in kaznimi.
- **Javne strani** (brez prijave):

  | URL | Vsebina |
  |---|---|
  | `/` | seznam vidnih dogodkov |
  | `/dogodek/<id>/` | lestvica dogodka: skupni rezultat, število iger, povprečna uvrstitev, število 1./2./3./4. mest, najboljši rezultat, izmik 4. mestu |
  | `/dogodek/<id>/igralec/<id>/` | igralec na dogodku: povzetek in vse njegove igre (uvrstitev, točke, kazni, rezultat, sprotni seštevek, soigralci) |

  Javne strani so v slovenščini in angleščini. Angleška različica je na istih URL-jih s predpono `/en/`
  (npr. `/en/dogodek/<id>/`). Med jezikoma se preklopi s povezavama SL | EN v glavi strani (glej [Prevodi](#prevodi)).

Statistika se vodi ločeno za vsak dogodek posebej.

## Točkovanje

Vnesejo se le končne točke in kazni igralcev ter polog igre. Uvrstitev in rezultat se vedno izračunata samodejno
iz točk, kazni in pravil dogodka (ne shranjujeta se), zato sprememba pravil takoj velja za vse igre dogodka.

- Rezultat = (končne točke − vračilo − kazni) / 1000 + uma (+ oka za 1. mesto).
- **Kazni** (v točkah) se odštejejo od rezultata igralca v igri in ne vplivajo na uvrstitev.
- Privzeta so pravila **EMA**: začetne točke 30000, vračilo 30000 (brez oke), uma +15 / +5 / −5 / −15.
  Vsa pravila so nastavljiva za vsak dogodek (npr. 25000 / 30000 z oko 20000 za 1. mesto).
- **Izenačenje:** izenačeni igralci si delijo boljšo uvrstitev in enakomerno razdelijo umo (in oko) mest, ki jih
  zasedajo. Primer: 35000 / 35000 / 25000 / 25000 → uvrstitve 1, 1, 3, 3 in rezultati +15,0 / +15,0 / −15,0 / −15,0.
- **Preverjanje vsote točk:** polog (ostanek točk ob koncu igre) + vsota končnih točk v igri mora biti
  4 × začetne točke. Preverjanje je privzeto vklopljeno in ga je mogoče za dogodek izklopiti.
- Lestvica je razvrščena po skupnem rezultatu, nato po povprečni uvrstitvi. Igralci brez odigranih iger so na dnu.

## Namestitev in zagon (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
cd backend
..\.venv\Scripts\python.exe manage.py makemigrations
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py runserver --settings=tenkoshanko.settings_devel
```

Javne strani so na <http://127.0.0.1:8000/> (angleška različica na <http://127.0.0.1:8000/en/>), administracija pa
na <http://127.0.0.1:8000/admin/> (angleška različica na <http://127.0.0.1:8000/en/admin/>).

## Vnos podatkov

1. **Igralci → Dodaj**: vnesite igralce. Novega igralca lahko dodate tudi z gumbom »+« ob izbiri igralcev na dogodku.
2. **Dogodki → Dodaj**: vnesite ime in datum, izberite igralce in po potrebi prilagodite sklop »Točkovanje«.
   Shranite dogodek.
3. Na strani dogodka v sklopu »Igre« kliknite **»Dodaj igro«**. Dogodek je že izbran, izbira igralcev pa je
   omejena na igralce dogodka. Vnesite datum in čas, polog ter 4 igralce s končnimi točkami in morebitnimi kaznimi.
   Gumb »Shrani in dodaj še eno« ohrani izbrani dogodek za hiter vnos več iger zapored.
4. Ko shranjeno igro odprete (ali jo shranite z »Shrani in nadaljuj z urejanjem«), je pri vsakem igralcu prikazana
   izračunana uvrstitev in rezultat. Javno lestvico odprete z gumbom »Poglej na strani« na strani dogodka.

Igralca, ki že ima igre na dogodku, ni mogoče odstraniti z dogodka. Igralca z odigranimi igrami tudi ni mogoče
izbrisati. Če ste igralcema v igri zamenjali točke, popravite točke, ne igralcev.

## Prevodi

Besedila javnih strani in administracije so v datotekah JSON `backend/statistika/templates/i18n/<koda jezika>.json` (`sl.json`,
`en.json`). Vse datoteke morajo imeti enake ključe (to preverjajo testi).

- Besedila so združena v gnezdene sklope. Predloga se na besedilo sklicuje s ključem, v katerem so ravni ločene s
  piko, npr. `{% t "event_list.empty" %}`.
- Besedila so navaden tekst (brez HTML). `{ime}` v besedilu se nadomesti z vrednostjo, podano v predlogi, npr.
  `"rank_of": "{rank} of {count}"` in `{% t "player_detail.rank_of" rank=standing.rank count=ranked_count %}`.
- Sklop `format` določa obliko datuma (`date`, `datetime`, zapis kot pri Djangovem filtru `date`) in vrstilnega
  števila (`ordinal`). Decimalno ločilo in ločilo tisočic se jeziku prilagodita samodejno.
- Če besedila v izbranem jeziku ni, se uporabi slovensko, če ga ni niti tam, pa se izpiše ključ.
- Razvojni strežnik spremembe datotek JSON upošteva brez ponovnega zagona, produkcijskega pa je treba ponovno zagnati.
- **Nov jezik:** dodajte datoteko `<koda>.json` z vsemi ključi in jezik dodajte v `LANGUAGES` v `settings.py` in
  `settings_devel.py`. Strani v novem jeziku bodo pod `/<koda>/`.
- Besedila administracije (imena modelov in polj, pomoč, napake pri vnosu) so v sklopih `admin`, `models` in `errors`
  istih datotek JSON. Django sam prevaja svoja besedila (gumbi, sporočila).
- Administracija je v slovenščini na `/admin/` in v angleščini na `/en/admin/`. Jezik se zamenja z gumbom `SL` / `EN`
  v glavi administracije. Vneseni podatki (imena dogodkov, kraji, države igralcev) se ne prevajajo.

## Testi

```powershell
cd backend
..\.venv\Scripts\python.exe manage.py test statistika
```

## Struktura

- `backend/tenkoshanko/`: nastavitve Django projekta (`LANGUAGE_CODE='sl'`, `LANGUAGES`, `TIME_ZONE='Europe/Ljubljana'`).
- `backend/statistika/`: aplikacija.
  - `models.py`: modeli.
  - `scoring.py`: točkovanje.
  - `stats.py`: lestvica in statistika igralca.
  - `admin.py` in `forms.py`: administracija in preverjanje vnosa.
  - `views.py`, `templates/` in `static/`: javne strani.
  - `translations.py`, `templatetags/statistika_i18n.py` in `templates/i18n/`: prevodi javnih strani.
  - `tests/`: testi.

## Opombe

- Osebje, ki ni superuser, potrebuje dovoljenja za vse modele aplikacije `statistika`, tudi za
  »rezultate igralcev«, ki se urejajo znotraj igre.
- Nekatera besedila administracije (npr. »- Select an option -« in sporočilo po shranjevanju) so v slovenščini
  lahko v angleščini, ker jih uradni slovenski prevod Djanga ne vsebuje.
- Nastavitve (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`) so razvojne. Pred objavo na strežniku jih je treba prilagoditi.
