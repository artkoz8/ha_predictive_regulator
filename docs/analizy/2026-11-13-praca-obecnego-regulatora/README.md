# Analiza pracy obecnego regulatora (listopad 2026)

**Data:** 2026-11-13.
**Zakres:** strefa dzienna i gabinet, zawory dolnego rozdzielacza.
**Status:** wynik analizy po zimnej recenzji (akceptacja z uwagami, uwagi wprowadzone).

## Cel

Sprawdzić na danych z Home Assistant, jak obecny regulator (termostaty i automatyzacje zaworów w HA) utrzymuje temperaturę w dwóch strefach. Analiza obejmuje statystyki temperatur, cykle zaworów, bezwładność, reakcję na pogodę i słońce, kominek, wpływy bytowe i ochronę masy podłogi.

Wynik jest wkładem do projektu regulatora docelowego, także w wariancie z głosem AI opartym o LLM. Nie jest oceną ani propozycją naprawy starych automatyzacji (`PD-11`: starych automatyzacji nie naprawiamy).

## Okres i źródła danych

- **Historia stanów** z WebSocket API HA, pobrana w przeglądarce zalogowanej przez właściciela, tylko odczyt. 26 536 rekordów. Stany sięgają retencji recordera (od 2026-11-03), statystyki godzinowe od 2026-10-01. Odczyt bazy recordera na hoście był zablokowany, więc użyto API.
- **Konfiguracja regulatora:** wyciąg 7 automatyzacji ogrzewania, opcje termostatów i pochodnych.
- **Słownik encji:** 61 encji z rejestru HA, z rolą i źródłem ustalenia.
- **Pogoda modelowa Open-Meteo** dla współrzędnych miejscowości zaokrąglonych do 2 miejsc, bez adresu: reanaliza („archive”) i prognoza z danymi wstecz („forecast”), godzinowo, UTC.
- **Okresy** (czas lokalny):
  - **BEFORE**: 06.11 10:00 → 10.11 07:50, zawory stale włączone (stara konfiguracja), 93,8 h. Czujniki temperatury działają poprawnie od wymiany baterii 06.11.
  - **FULL**: 10.11 08:45 → 13.11 14:11, obecny łańcuch sterowania, 77,4 h (3,23 doby).
  - **Okno kominka** wyłączane z części statystyk: 11.11 17:00 → 12.11 13:00.

Opis plików, sposobu pobrania i znanych braków: [`dane/FORMAT.md`](dane/FORMAT.md). Liczby w tym dokumencie pochodzą ze skryptów w `tools/thermal_analysis/`; nazwa skryptu w nawiasie wskazuje raport w `wyniki/` (np. `a1_statistics` → `wyniki/a1_statistics.txt`).

Czas lokalny to Europe/Warsaw, w listopadzie UTC+1.

## Obecny regulator: jak otwiera się zawór

Każda strefa ma termostat HA (`generic_thermostat`) i fizyczny zawór na rozdzielaczu (`switch.elektrozawory_rozdzielnica_dol_l1` gabinet, `_l2` strefa dzienna). Stan `on` przełącznika oznacza otwarty zawór. Potwierdził to właściciel 2026-11-13, bez pomiaru przepływu.

„Główny kontroler stanu” strefy ustawia zawór jako LUB czterech flag. Wyzwalają go zmiany flag, zmiana stanu zaworu, start HA i zegar co 15 min.

| Mechanizm (flaga) | Kiedy otwiera | Na jak długo |
|---|---|---|
| Żądanie z termostatu | Temperatura ≤ nastawa − 0,1 °C (nastawa 23,5 °C, więc próg 23,4 °C). Cykl i przerwa min. 30 min | do osiągnięcia nastawy + 0,1 °C |
| Ochrona masy przed wychłodzeniem | Pochodna z 3 h < −30 m°C/h i z 15 min < −50 m°C/h, temperatura powyżej nastawy, zawór zamknięty od 45 min (gabinet) albo 3 h (strefa dzienna). W strefie dziennej dodatkowo temperatura ≤ nastawa + 1,5 °C | 15 min (gabinet), 30 min (strefa dzienna) |
| Okresowe otwarcie po postoju | Zawór zamknięty od 3,5 h (gabinet) albo 1,5 h (strefa dzienna). W strefie dziennej dodatkowo temperatura ≤ 25,0 °C. Wyzwalacz reaguje tylko na zmianę z fałszu na prawdę | 13-14 min (gabinet), 30 min (strefa dzienna) |
| Ręczne „Otwórz zawór” | Włączenie przez człowieka | do wyłączenia |

Ochrona przed przegrzaniem istnieje w konfiguracji, ale jest wyłączona. Termostaty pracują z nastawą 23,5 °C w zakresie 23-24 °C. Konfiguracja: `dane/konfiguracja-regulatora.yaml`.

## Najważniejsze ustalenia

- **Termostat w ogóle nie grzał.** Flaga żądania z termostatu ani razu się nie włączyła, stan termostatów to zawsze `idle`. Temperatura obu stref nigdy nie spadła do progu 23,4 °C. Cały czas otwarcia zaworów, 9,7 h w gabinecie i 14,5 h w strefie dziennej, dały reguły okresowe, ochrona masy i ręczne otwarcie podczas testu przepływów (`a1_statistics`, `a2_valve_cycles`). [fakt]
- **Strefy są często za ciepłe.** W okresie FULL temperatura była poza pasmem ±0,5 °C przez 53% czasu w gabinecie i 89% w strefie dziennej (bez kominka 40% i 85%). Zawsze w górę. W gabinecie bez kominka to mniej niż połowa czasu (`a1_statistics`). [fakt]
- **Najsilniejsze zaburzenia to słońce i kominek.** W słoneczny dzień strefa dzienna rośnie o ok. 0,9-1,6 °C. Kominek 11.11 podniósł ją o 5,7 °C, do 29,9 °C (`a4_weather`, `a5_fireplace`). [fakt]
- **Pulsy zaworu nie dają mierzalnej reakcji powietrza.** Po pulsie 15 min w gabinecie i 30 min w strefie dziennej powietrze w nocy stygnie dalej w tym samym tempie, ok. −0,05 do −0,08 °C/h, przez całe 150 min (`a3_derivatives_inertia`). Specyfikacja (§2) zakłada zauważalne oddawanie ciepła 15-30 min po otwarciu przepływu. [fakt dla braku reakcji powietrza; sprzeczność z §2 to hipoteza z kilkoma niewykluczonymi wyjaśnieniami]
- **Ochrona masy w gabinecie działa jak cogodzinny puls nocny.** Jej progi mieszczą się w zwykłym nocnym stygnięciu. W 55% minut otwarcia w gabinecie i 86% w strefie dziennej temperatura była już powyżej nastawy + 0,5 °C. Ile ciepła to dodało, dane nie pokazują (`a3_derivatives_inertia`, `a8_mass_protection`). [fakt dla otwarć]
- **Kominek: jedno palenie, wyraźne w obu strefach.** Strefa dzienna +5,7 °C, do 3,6 °C/h. Gabinet +1,25 °C, z opóźnieniem zależnym od definicji: 0-20 min do końca spadku, 40-45 min do wzrostu o 0,05-0,2 °C. Zawór strefy dziennej był zamknięty 18,2 h. W gabinecie zawór otwierał się w tym czasie 9 razy, przy temperaturze 0,7-1,2 °C ponad nastawą (`a2_valve_cycles`, `a5_fireplace`, `a10_review_checks`). [fakt]
- **Poranne skoki w strefie dziennej to prawdopodobnie słońce na czujniku.** We wszystkie 4 pogodne poranki o 07:40-07:44 temperatura rosła o 0,6-1,1 °C, do 2,1 °C/h. W 3 pochmurne poranki skoku nie było. Słońce stoi wtedy 7-8° nad horyzontem, od południowego wschodu. Wszystkie 4 pogodne poranki przypadły jednak na okres stale otwartych zaworów (`a4_weather`). [hipoteza, prawdopodobna; do potwierdzenia na miejscu]
- **Ślady obecności w gabinecie są słabe, ale widoczne.** W dwa pochmurne poranki gabinet ogrzewał się o +0,14 do +0,17 °C/h przez ok. 45 min, a wilgotność bezwzględna rosła w nim bardziej niż w strefie dziennej. Ciepła człowieka i komputera nie da się rozdzielić (`a6_occupancy`). [hipoteza]
- **Wietrzenie (5 zdarzeń) jest czytelne.** Wietrzenie 11.11 ok. 09:13 obniżyło gabinet do 23,42 °C, czyli 0,02 °C od progu włączenia termostatu. To minimum całego okresu (`a1_statistics`, `a6_occupancy`). [fakt]

## Metoda

- Zmiany wartości czujników są zapisane co ok. 5 min (mediana 300 s, maks. 70 min), z rozdzielczością 0,01 °C i 0,1% RH. HA zapisuje tylko zmiany wartości, więc to odstępy między zmianami, nie między raportami. 70 min może oznaczać stałą wartość, a nie brak danych. Po 06.11 nie ma w danych stanów `unavailable` (`a9_sensors`).
- Szeregi rozpisano na siatkę 1 min z interpolacją liniową; przerwy powyżej 60 min zostają puste.
- Pochodna dT/dt to nachylenie metodą najmniejszych kwadratów w centrowanym oknie ±15 min, w °C/h.
- Promieniowanie Open-Meteo przypisano do godziny, którą uśrednia (średnia z poprzedniej godziny, konwencja dostawcy).
- Tylko biblioteka standardowa Pythona, uruchomienie w Dockerze (sekcja „Jak odtworzyć”).

## Ustalenia szczegółowe

### 1. Statystyki temperatur (`a1_statistics`)

Temperatura powietrza. Podłogi nie da się policzyć, bo w instalacji nie ma jej czujnika. Nastawa przez cały czas 23,5 °C w obu strefach, termostaty zawsze `idle`.

| Strefa / okres | średnia | odch. std | min (kiedy) | max (kiedy) | śr. odchyłka od nastawy | poza ±0,5 °C | wilgotność śr. |
|---|---|---|---|---|---|---|---|
| Gabinet, BEFORE | 24,27 | 0,30 | 23,56 (07.11 06:55) | 24,87 (08.11 15:48) | +0,77 | 80,5% (75,5 h), wszystko powyżej | 47,1% |
| Gabinet, FULL | 24,07 | 0,41 | 23,42 (11.11 09:13) | 24,85 (10.11 11:33) | +0,57 | 53,4% (41,2 h), wszystko powyżej | 48,9% |
| Gabinet, FULL bez kominka | 23,98 | 0,40 | 23,42 | 24,85 | +0,48 | 40,3% | 48,9% |
| Strefa dzienna, BEFORE | 24,69 | 0,59 | 23,76 (07.11 06:49) | 26,07 (08.11 14:04) | +1,19 | 86,9% (81,6 h), wszystko powyżej | 46,5% |
| Strefa dzienna, FULL | 24,93 | 1,24 | 23,70 (11.11 09:13) | 29,92 (11.11 20:43) | +1,43 | 88,7% (68,7 h), wszystko powyżej | 46,5% |
| Strefa dzienna, FULL bez kominka | 24,41 | 0,38 | 23,70 | 25,40 (10.11 12:03) | +0,91 | 84,7% | 47,8% |

- Czas z temperaturą na progu włączenia termostatu (≤ 23,4 °C): 0 minut w obu strefach i obu okresach. [fakt]
- Kontrola: średnia i ekstrema ze statystyk godzinowych recordera w okresie FULL zgadzają się z siatką 1-min (gabinet 24,07 / 23,42 / 24,85, strefa dzienna 24,94 / 23,70 / 29,92).
- Kwantyle 5/50/95% w okresie FULL: gabinet 23,53 / 24,10 / 24,73, strefa dzienna 23,79 / 24,51 / 28,13.

### 2. Cykle zaworów, tempo zmian i bezwładność

**Cykle zaworów w okresie FULL** (`a2_valve_cycles`):

| | Gabinet | Strefa dzienna |
|---|---|---|
| Otwarcia | 42, czyli 13,0 na dobę | 29, czyli 9,0 na dobę |
| Udział czasu otwarcia | 12,6% (9,7 h) | 18,7% (14,5 h) |
| Długość otwarcia, mediana (5-95%) | 15 min (13-15) | 30 min (30-31) |
| Długość zamknięcia, mediana (5-95%) | 65 min (50-211) | 91 min (90-209) |
| Najdłuższe zamknięcie | 3,5 h (kilka razy) | 18,2 h (11.11 16:19 → 12.11 10:32, kominek) |
| Przyczyna otwarcia | ochrona masy 29, okresowe 9, ręczne 1, bez flagi 3 (krótkie artefakty synchronizacji) | okresowe 26, ochrona masy 2, bez flagi 1 |

Ręczne otwarcie zaworów 11.11 11:49-12:16 to test przepływów podłogówki na prośbę właściciela (zapis w projekcie nadrzędnym HA: `README.md` i `audit/50_decyzje.md`). Na ten czas wyłączono 6 automatyzacji zaworów, więc ochrona masy i reguły okresowe nie działały. 46-minutowe otwarcie strefy dziennej (10:30-11:16) to skutek testu, a nie zdarzenie bytowe.

**Tempo zmian** (`a3_derivatives_inertia`):

- Rozkład dT/dt w okresie FULL bez kominka (kwantyle 5/50/95%):
  - gabinet: −0,16 / −0,04 / +0,14 °C/h, skrajne +0,30 i −0,49;
  - strefa dzienna: −0,18 / −0,04 / +0,22 °C/h, skrajne +0,50 i −0,47.
- Nocne stygnięcie (00-06):

  | Okres | Gabinet | Strefa dzienna |
  |---|---|---|
  | BEFORE, zawór otwarty 100% czasu | od +0,01 do −0,07 °C/h | od −0,05 do −0,10 °C/h |
  | FULL, zawór otwarty ok. 20% czasu | od −0,04 do −0,06 °C/h | ok. −0,05 °C/h |

  Pokoje stygły w nocy także przy stale otwartym zaworze. [fakt; nocnego obniżenia temperatury w kotle nie wykluczono, bo brak danych o kotle]
- Noc, okres FULL, bez kominka, średnie dT/dt przy zaworze otwartym i zamkniętym są prawie takie same:
  - gabinet: −0,066 otwarty, −0,063 zamknięty, −0,061 zamknięty co najmniej 45 min;
  - strefa dzienna: −0,060 otwarty, −0,049 zamknięty, −0,039 zamknięty co najmniej 45 min.
- Czujniki pochodnej w HA (okno 15 min), okres FULL, kwantyle 5/50/95%: gabinet −220 / −20 / +296 m°C/h, strefa dzienna −772 / −40 / +1516 m°C/h.

**Bezwładność: uśrednienie wokół otwarcia zaworu** (`a3_derivatives_inertia`). Średni przebieg temperatury i pochodnej od 30 min przed otwarciem do 150 min po nim, dla otwarć nocnych (17-07) poza kominkiem.

- **Gabinet (16 otwarć):** pochodna przez cały czas od −0,05 do −0,09 °C/h, błąd standardowy ok. 0,01. Temperatura spada średnio o 0,14 °C w ciągu 150 min. W badanym oknie nie widać żadnego wzrostu. [fakt]
- **Strefa dzienna (11 otwarć):** pochodna najniższa 20-30 min po otwarciu (−0,082 °C/h), najwyższa po 100 min (−0,014 °C/h, błąd standardowy 0,025). Ta słaba modulacja, ok. 2,5 błędu standardowego, może oznaczać skutek pulsu po ok. 70-100 min. W temperaturze daje tylko 0,01-0,02 °C. Cykl jest ściśle okresowy (30 min otwarcia, 90 min zamknięcia), więc nie da się odróżnić opóźnienia L od L − 120 min. [hipoteza, słaba]
- **Wniosek:** przy obecnym wzorze krótkich pulsów opóźnienia ani wzmocnienia (ile °C daje godzina przepływu) nie da się zmierzyć. Regresja godzinowa daje to samo: współczynnik zaworu od −0,03 do +0,01 °C/h na godzinę otwarcia, praktycznie zero (`a4_weather`, część 5). Reakcji podłogi nie zmierzono. [fakt / niesprawdzone]
- **Rozbieżność ze specyfikacją §2 to obserwacja, nie rozstrzygnięcie.** Faktem jest tylko brak wykrywalnej reakcji powietrza na pulsy 15-30 min. Że to przeczy §2 („15-30 minut od otwarcia przepływu do zauważalnego oddawania ciepła”), jest interpretacją. Niewykluczone wyjaśnienia:
  - temperatura czynnika jest nieznana (kocioł niskotemperaturowy z krzywą), a przy niskiej temperaturze 15-30 min przepływu daje mało ciepła;
  - specyfikacja zakłada 5 min reakcji siłownika, więc w pulsie 15 min zostaje ok. 10 min przepływu;
  - próg wykrywalności: modulacja rzędu 0,01-0,02 °C leży na poziomie rozdzielczości czujnika, a szum pochodnej z 10 min (odch. std 0,05-0,07 °C/h) jest rzędu samego nocnego trendu;
  - podłoga może się nagrzewać bez widocznej zmiany powietrza; podłogi nie mierzono. [hipoteza]
- **Zanik po kominku:** stała czasowa powietrza w strefie dziennej 5,4-7,5 h zależnie od progu, z dopasowania ok. 6 h (`a5_fireplace`, `a10_review_checks`). Zanik nie jest jednowykładniczy. Stała obejmuje ciepło zgromadzone w masie przez ogień, więc nie jest stałą samej podłogi. [fakt dla tego zdarzenia]

### 3. Reakcja na pogodę (`a4_weather`, `a7_long_term_stats`)

- **Źródła pogody.** Encja pogody w HA (met.no) zgadza się z reanalizą: temperatura r = 0,991 (met.no średnio o 0,91 °C cieplejsze), zachmurzenie r = 0,98 (średnia różnica 0,9 pp). Zestaw forecast odbiega bardziej: zachmurzenie r = 0,70, a 07-08.11 pokazywał 100% chmur przy promieniowaniu bliskim pogodnemu. Atrybut zachmurzenia jest w bieżącym stanie encji; czy jest też w prognozie godzinowej, nie sprawdzano. [fakt]
- **Nasłonecznienie, skala doby.** Dzienny przyrost temperatury (maksimum 09:00-16:00 minus wartość o 08:30) mocno zależy od dziennej sumy promieniowania (archive), n = 7 dób:
  - strefa dzienna: r = 0,93, ok. +0,74 °C na kWh/m²;
  - gabinet: r = 0,94, ok. +0,42 °C na kWh/m².

  W pogodne dni strefa dzienna rosła o +0,87 do +1,57 °C. W pochmurne 12-13.11 o −0,03 i +0,09 °C, a 11.11 o +0,59 °C (tego dnia trwał test przepływów z otwartymi zaworami). Zastrzeżenie: dni pogodne 07-09.11 to zarazem dni ze stale otwartym zaworem. Za słońcem przemawia 10.11: duże słońce przy zaworze otwartym tylko w 18% dało +0,87 °C. [fakt z zastrzeżeniem]
- **Nasłonecznienie, skala godziny.** Regresja godzinowa dT/dt, n = 146 h, R² = 0,59 (strefa dzienna) i 0,48 (gabinet):
  - promieniowanie w bieżącej godzinie: strefa dzienna +0,31, gabinet +0,14 °C/h na 100 W/m²;
  - promieniowanie godzinę wcześniej: strefa dzienna −0,24, gabinet −0,10.

  Temperatura idzie za nasłonecznieniem z opóźnieniem krótszym niż godzina. Największe tempo przy promieniowaniu ≥ 100 W/m² to 0,65 °C/h (strefa dzienna). Wyraz z różnicą temperatur wewnątrz i na zewnątrz wyszedł ≈ 0, więc strat ciepła nie udało się zidentyfikować. [fakt / ograniczenie]
- **Poranne skoki w strefie dziennej:**

  | Dzień | Niebo rano (promieniowanie bezpośrednie 07-08, archive) | Wzrost | Szczyt | Max dT/dt |
  |---|---|---|---|---|
  | 07.11 | pogodnie (374-420 W/m²) | +1,08 °C | 07:40 | 2,09 °C/h |
  | 08.11 | pogodnie | +0,65 °C | 07:44 | 1,38 °C/h |
  | 09.11 | pogodnie | +0,78 °C | 07:44 | 1,26 °C/h |
  | 10.11 | pogodnie | +0,57 °C | 07:44 | 0,95 °C/h |
  | 11-13.11 | 100% chmur | 0,00 / 0,00 / +0,04 °C | — | — |

  - Wilgotność przy tych skokach nie rośnie, a po szczycie temperatura szybko spada (do −0,54 °C/h).
  - W szczycie słońce stoi 7,3-7,8° nad horyzontem, azymut 129-130° (południowy wschód).
  - Rano 08.11 czujniki schodów milczały od 06:25 do 07:59, ale czujnik obecności w sieni pokazywał `on` od 06:30 do 08:31 (`a10_review_checks`). Aktywności domowników nie można wykluczyć.
  - Najbardziej prawdopodobna przyczyna to niskie słońce padające przez okno na czujnik albo na powierzchnię tuż przy nim. Za tym przemawiają kształt przebiegu (30 min wzrostu, potem spadek), stała godzina szczytu i podział pogodne/pochmurne. Podłogówka nie daje 2 °C/h. Przeciw pewności: wszystkie pogodne poranki przypadły na okres stale otwartych zaworów. [hipoteza, prawdopodobna]
- **Temperatura zewnętrzna i wiatr.** W 6 nocach korelacje są słabe i mają niespójne znaki (|r| ≤ 0,46). Są pomieszane ze zmianą trybu zaworów: zimne noce przypadły na okres BEFORE, ciepłe na FULL. Zależności nie da się rozstrzygnąć. [niesprawdzone]
- **Udział czasu otwarcia a pogoda.** Nie ma czego badać: o udziale decydują stałe reguły czasowe, nie zapotrzebowanie. Wyszło 10-25% na dobę przy temperaturze zewnętrznej od +1,4 do +4,3 °C. [fakt]
- **Statystyki długoterminowe (od 01.10).** Do 05.11 odczyty są nieświeże (wiele godzin bez żadnej zmiany), więc nie nadają się do analizy pogody (`a7_long_term_stats`). [fakt]

### 4. Ochrona masy podłogi (`a2_valve_cycles`, `a8_mass_protection`, konfiguracja)

- **Konfiguracja:** mechanizmy opisane w sekcji „Obecny regulator”. Wyzwalacz reguły okresowej to szablon, który odpala tylko przy zmianie z fałszu na prawdę. Gdy w chwili odpalenia temperatura strefy dziennej przekracza 25,0 °C, reguła nie ponawia próby, dopóki zawór nie zmieni stanu. Oba zamknięcia strefy dziennej dłuższe niż 1,5 h zakończyła ochrona masy (10.11 13:18 i 12.11 10:32), a nie reguła okresowa.
- **Działanie w okresie FULL:**

  | | Gabinet | Strefa dzienna |
  |---|---|---|
  | Ochrona masy | 29 włączeń w 3,23 doby, po 15 min, mediana odstępu 62 min; łącznie 7,25 h (9,4% czasu); głównie w nocy (18-07) | 2 włączenia po 30 min, bo warunek 3 h postoju prawie nie zachodzi: wcześniej otwiera reguła okresowa |
  | Okresowe otwarcie | 9 razy po 13-14 min | 26 razy po 30 min, czyli 17,4% czasu |
  | Temperatura przy włączeniu ochrony | od +0,03 do +1,17 °C ponad nastawą, mediana +0,67 | — |
  | Pochodna przy włączeniu ochrony (mediana) | −90 m°C/h (15 min), −63 m°C/h (3 h) | — |

  Progi ochrony mieszczą się w zwykłym stygnięciu: 38% odczytów pochodnej z 15 min jest poniżej −50, a 42% odczytów z 3 h poniżej −30 m°C/h. [fakt]
- **Otwieranie zaworu w za ciepłej strefie.** W 55% minut otwarcia w gabinecie i 86% w strefie dziennej temperatura przekraczała nastawę + 0,5 °C. Ani jedna minuta otwarcia nie przypadła poniżej nastawy − 0,5 °C. [fakt] Ile ciepła te otwarcia dostarczyły, dane nie pokazują, bo reakcji powietrza na pulsy nie widać (sekcja 2).
- **Temperatura podłogi:** niesprawdzone, brak czujnika.
- **Obserwacja właściciela:** nie czuje dyskomfortu na podłodze mimo „wyłączenia obiegu na dole w strefie dziennej przez termostat”.
  - W danych termostat niczego nie wyłączał, bo w ogóle nie włączał grzania. Zawór jest domyślnie zamknięty, a otwierają go tylko reguły ochrony.
  - Jedyne długie zamknięcie w strefie dziennej trwało 18,2 h, po kominku, przy powietrzu 25-29,9 °C. Wynikało z warunku temperatury ≤ 25,0 °C w obu regułach i z wyzwalacza reguły okresowej, który nie ponawia próby. Zakończyła je ochrona masy. Poza tym zamknięcia w strefie dziennej trwały najwyżej 1,5 h, w gabinecie 3,5 h.
  - Dane ani nie potwierdzają, ani nie przeczą obserwacji: nie ma pomiaru podłogi ani zapisów uwag domowników. Można przypuszczać, że po kominku podłogę grzało promieniowanie od ognia i ciepłe powietrze, a powietrze nie spadło poniżej 24,17 °C. [hipoteza]
- **Względem analizy zasady regulatora (`PM-025`).** Podawała ona parametry starych automatyzacji jako luźną sugestię, niezweryfikowaną w działaniu. Teraz wiadomo, że w działaniu otwierają zawór głównie przy powietrzu 0,5-1 °C ponad nastawą. Czy to one utrzymują ten poziom, dane nie rozstrzygają, a wpływu na podłogę nie da się z nich ocenić.

### 5. Kominek (`a5_fireplace`, `a10_review_checks`)

- **Identyfikacja.** W wiarygodnych danych (od 06.11 10:00) jest jedno zdarzenie: 11.11 (środa, święto).
  - Pierwszy wzrost w surowych odczytach o 17:12 (24,20 → 24,28 °C), ostry od ok. 17:30. Pochodna z centrowanym oknem ±15 min przekracza 0,3 °C/h już o 17:10.
  - Dwie fazy z dT/dt > 1 °C/h przy promieniowaniu < 20 W/m²: 17:28-18:52 i 19:50-20:34. Druga to prawdopodobnie dołożenie drewna. [hipoteza]
  - W całych danych nie ma innego okresu z dT/dt > 1 °C/h bez słońca.
  - Statystyki godzinowe z 1-3.10 mają 4 godziny ze skokiem ≥ 1 °C, ale bez danych pogodowych i przy nieświeżych odczytach. Są poza okresem pracy i nierozstrzygnięte (`a7_long_term_stats`).
- **Strefa dzienna.** Od 24,23 do 29,92 °C (+5,7 °C), szczyt o 20:43, 3,5 h od startu. Największe tempo 3,57 °C/h o 17:54. Przy słońcu ≥ 100 W/m² tempo nie przekraczało 0,65 °C/h.
- **Wilgotność.** Względna spadła z 52,9 do 42,3% (−10,6 pp), bezwzględna wzrosła z 11,66 do 12,78 g/m³. Spadek wilgotności względnej to skutek wzrostu temperatury, a nie suchsze powietrze. [fakt]
- **Gabinet.** Temperatura wzrosła z 23,53 do 24,78 °C (+1,25 °C), szczyt o 22:02, 1,3 h po szczycie strefy dziennej. Opóźnienie względem strefy dziennej zależy od definicji:
  - koniec spadku: minimum 23,47 °C o 17:32:39, czyli 0-20 min po początku wzrostu w strefie dziennej;
  - wzrost o 0,05 / 0,10 / 0,20 °C ponad minimum: 40 / 45 / 45 min;
  - przekroczenie progu nachylenia 0,2-0,5 °C/h w obu strefach przy oknach ±5, ±10, ±15 min: 29-61 min.

  Amplituda była 4,5 razy większa w strefie dziennej, w której stoi kominek. W gabinecie to jednak najwyraźniejsze ogrzanie bez słońca w całym okresie: jedyne minuty z dT/dt > 0,5 °C/h bez słońca to 18:11-18:35 tego wieczoru.
- **Zanik w strefie dziennej.** Stała czasowa 5,4-7,5 h zależnie od progu (dopasowanie wykładnicze 6,0 h przy przyjętej bazie 24,37 °C). Temperatura spadła poniżej 26 °C po 6,5 h od szczytu, poniżej 25 °C po 13,8 h, poniżej 24,5 °C po 28 h. Odbicia w dół nie było: minimum po szczycie 24,17 °C, ponad nastawą.
- **Wpływ na regulator:**
  - Strefa dzienna: zawór zamknięty od 16:19, jeszcze przed ogniem, do 10:32 następnego dnia (18,2 h). Reguły okresowa i ochrony mają warunek ≤ 25,0 °C, a okresowa nie ponawia próby. Zamknięcie zakończyła ochrona masy, gdy temperatura spadła do 25,0 °C. Przypadkiem dało to zachowanie, którego specyfikacja (§5) oczekuje od reakcji na kominek.
  - Gabinet: okresowe otwarcia o 19:32 i 23:16 (reguła 3,5 h nie ma warunku temperatury) oraz ochrona masy co 65-80 min od 00:32 do 07:37, przy temperaturze 0,7-1,2 °C ponad nastawą. [fakt dla otwarć] Ile ciepła to dodało, dane nie pokazują.
  - Termostaty przez cały czas `idle`.
- **Udział okna kominka w czasie poza pasmem:** strefa dzienna 20,0 h, czyli 26 pp okresu FULL i 29% całego czasu poza pasmem; gabinet 18,1 h, czyli 23 pp okresu i 44% czasu poza pasmem.

### 6. Wpływy bytowe (`a6_occupancy`)

Bezpośrednich sygnałów nie ma: światło gabinetu ma przez cały okres stan `off` albo `unavailable`, czujnik obecności w gabinecie nie ma ani jednego wiersza (odłączony), a jedyne gniazdo z pomiarem mocy (rekuperator) pokazuje 0 W. Poniżej tylko sygnatury pośrednie.

- **Poranne ogrzanie gabinetu przy pochmurnym niebie.** Kryteria: dT/dt > 0,08 °C/h przez co najmniej 30 min, promieniowanie < 30 W/m², poza kominkiem. Spełniły je dwa poranki:

  | Poranek | Czas | Średnie tempo, przyrost | Strefa dzienna w tym czasie | Wilgotność bezwzględna: gabinet / strefa dzienna |
  |---|---|---|---|---|
  | 11.11 (święto) | 07:26-07:59 | +0,14 °C/h, +0,08 °C | −0,04 °C/h | +0,33 / +0,06 g/m³ |
  | 13.11 (piątek) | 07:14-07:59 | +0,17 °C/h, +0,13 °C | +0,06 °C/h | +0,28 / +0,15 g/m³ |

  Wzrost wilgotności głównie w gabinecie pasuje do wejścia człowieka i włączenia komputera. [hipoteza; człowieka i komputera nie da się rozdzielić] Alternatywy: oba epizody zaczęły się ok. 110 min po ostatnim nocnym pulsie ochrony masy w gabinecie (05:22 i 05:32), więc mogą być opóźnionym skutkiem pulsu albo końcem nocnego obniżenia temperatury w kotle (brak danych o kotle). Trzeci epizod, 09.11 21:41, przypadł na okres stale otwartego zaworu i spadek wilgotności, więc nie ma związku z obecnością.
- **Dobowy profil różnicy wilgotności bezwzględnej** (gabinet minus strefa dzienna): noc 00-07 od −0,10 do −0,14 g/m³, skok o 08:00 do +0,01, 13-15 od +0,08 do +0,12, wieczór 19-23 od −0,22 do −0,25. Pasuje to do pracy w gabinecie w dzień i przebywania w strefie dziennej wieczorem. [hipoteza; potwierdziłby to czujnik obecności]
- **Wietrzenie** (wilgotność względna spada o co najmniej 2 pp w 15 min, temperatura z tempem poniżej −0,2 °C/h):
  - gabinet, 4 zdarzenia: 06.11 13:37, 07.11 13:37, 08.11 09:18, 11.11 08:48;
  - strefa dzienna, 1 zdarzenie: 06.11 13:44;
  - spadki wilgotności od 2,8 do 11,5 pp w 15 min, tempo temperatury od −0,36 do −0,86 °C/h.

  Wietrzenie 11.11 dało minimum temperatury w okresie w obu strefach (09:13). Tempo jest wielokrotnie mniejsze niż próg ok. 3 °C/h stosowany do wykrywania otwartego okna, cytowany w analizie zasady regulatora (`PM-025`) przy Versatile Thermostat. [fakt]
- **Odróżnienie od słońca i kominka.** Od kominka tak: tempo wzrostu ponad 20 razy mniejsze, wilgotność względna nie spada. Od słońca tylko przy pochmurnym niebie: w pogodny dzień słońce daje w gabinecie +0,14 °C/h na 100 W/m², więc zakrywa efekt bytowy rzędu 0,1-0,2 °C/h. [fakt / ograniczenie]
- **Aktywność domu według czujników ruchu** (schody, sień): od 06:00 do 22:00, szczyty ok. 16:00 i 19-20.
- **Sygnały, które mogłyby to potwierdzić:** ponowne podłączenie czujnika obecności i światła w gabinecie, gniazdo z pomiarem mocy pod komputerem, czujniki otwarcia okien, czujnik obecności w strefie dziennej (dziś jest tylko encja jakości łącza).

## Wnioski dla regulatora docelowego

Status: **F** = fakt z danych, **H** = hipoteza, **D** = do potwierdzenia dłuższą obserwacją. Opcje opisują skutki, a nie zalecenia.

| # | Zjawisko i co pokazują dane | Status | Opcje i skutki | Powiązanie |
|---|---|---|---|---|
| 1 | Słońce to główne zaburzenie dzienne: +0,31 °C/h na 100 W/m² w strefie dziennej, do +1,6 °C w ciągu dnia; gabinet ok. połowę tego | F (D dla współczynników) | Podstawa sama słońca nie przewidzi; rozpozna je dopiero po wzroście temperatury i pochodnej. Dla głosu AI i modelu sensowne cechy to promieniowanie i jego prognoza, zachmurzenie z met.no oraz położenie słońca (kąt, azymut). Zamknięcie zaworu przed zyskiem słonecznym ma sens tylko przy bezwładności dłuższej niż czas narastania zysku, a tej nie zmierzono (wiersz 5) | Reakcje na zaburzenia z uczenia, nie z reguł (`PD-16`); wyuczona reakcja na zyski słoneczne (`PM-013`); nasłonecznienie jako wejście z podmienialnym źródłem (`PD-21`) |
| 2 | Poranne skoki o 0,6-1,1 °C w strefie dziennej w pogodne poranki, prawdopodobnie słońce na czujniku | H | Jeśli to artefakt, blokada oparta tylko na wartościach zmierzonych może zadziałać na fałszywym szczycie. Ostrożność oparta na pochodnej i wykrywanie kominka też mogą się pomylić: słońce dało tu 2,1 °C/h, kominek 3,6 °C/h. Opcje: przenieść czujnik, dodać drugi czujnik w strefie, obniżać jakość wejścia przy niskim słońcu z kierunku okna. Wymaga oględzin na miejscu | Blokada tylko na wartościach zmierzonych (`PD-18`); pochodna w podstawie tylko jako ogólna ostrożność (`PD-19`); jakość wejścia (`PD-21`) |
| 3 | Kominek: jedno zdarzenie, do 3,6 °C/h w strefie dziennej bez słońca, +1,25 °C w gabinecie z opóźnieniem od 0-20 min (koniec spadku) do 40-45 min (wyraźny wzrost), zanik ze stałą 5,4-7,5 h, bez odbicia w dół | F (jedno zdarzenie); H dla potrzeb podłogi | Ogólna ostrożność oparta na pochodnej zobaczy go bez nazywania zjawiska. Wpływ na sąsiednią strefę pojawia się z opóźnieniem kilkudziesięciu minut, więc temperatura i pochodna strefy dziennej to użyteczna cecha dla gabinetu. Po wygaśnięciu ognia przez 14 h strefa dzienna jest powyżej 25 °C, więc ochrona masy i pulsy prawdopodobnie nie są w tym czasie potrzebne (bez pomiaru podłogi to hipoteza) | Reakcje uczone (`PD-16`); wyjątek dla pochodnej (`PD-19`); wyuczona reakcja na kominek i nagłe wychłodzenia (`PM-014`); sąsiedztwo stref jako konfiguracja (`PD-9`) |
| 4 | Stare reguły otwierały zawór w strefie przegrzanej przez kominek (gabinet +0,7…+1,2 °C, otwarcia co 65-80 min) | F dla otwarć | Zasada regulatora stawia blokadę, w tym górną granicę tolerancji, ponad ochroną masy, a ochrona masy podlega wetu AI. Dane pokazują, że bez tego zawór otwiera się przy przekroczeniu. Ile ciepła to dodaje, nie zmierzono, ale otwieranie zaworu w przegrzanej strefie jest sprzeczne z celem niezależnie od wielkości efektu. Przy tej zasadzie blokada by to zatrzymała | Blokada ponad wszystkim, podstawa zawsze działa (`PD-17`); podstawa i warstwa wykonawcza z blokadą i pulsami (`PM-027`) |
| 5 | Krótkie pulsy (15-30 min co 1-2 h) nie dają mierzalnej reakcji powietrza w ciągu 150 min; bezwładności i wzmocnienia zaworu nie da się zidentyfikować | F | Model i głos AI nie nauczą się działania zaworu z danych wyglądających jak dzisiejsze. Tryb uczenia z zaplanowanymi zmianami dałby dane, gdyby zmiany były dłuższe (np. bloki wielogodzinne w paśmie tolerancji). Długość i rytm tych zmian to temat architektury. Czujniki podłogi i czynnika skróciłyby identyfikację | Regulator rusza zaworami już w trakcie uczenia (`PD-11`); ruchy uczące to otwarta sprawa architektury (`PM-019`); tryb uczenia (`PM-022`); czujniki podłogi i czynnika (`PM-032`, `PM-033`) |
| 6 | Specyfikacja §2 zakłada zauważalne oddawanie ciepła 15-30 min po otwarciu i 30-90 min oddawania po zamknięciu; dla powietrza i pulsów 15-30 min dane tego nie potwierdzają | F dla braku reakcji powietrza / H dla sprzeczności z §2 (wyjaśnienia alternatywne w sekcji 2) | Domyślne zakresy czasu nagrzewania i stygnięcia są parametrami hybrydowymi z twardym zakresem. Jeśli prawdziwe wartości są dłuższe, wyuczona wartość dojdzie do limitu, a regulator zgłosi to operatorowi | Parametry z rolami i zgłaszanie dojścia do limitu (`PD-15`); do zgłoszenia operatorowi, analiza nie rozstrzyga |
| 7 | Podstawa (termostat) w ogóle nie działała: temperatura nigdy ≤ 23,4 °C; całe grzanie dawały pulsy ochrony; 40-89% czasu powyżej pasma | F | W testach A/B kryterium ±0,5 °C trzeba liczyć osobno dla przekroczeń w górę i w dół. Zawór może tylko nie grzać, nie chłodzi, a strefy są za ciepłe także przy zamkniętym zaworze (słońce, kominek, pętle bez sterowania). Wariant odniesienia „sama podstawa” z ochroną masy oznacza w tym domu głównie pulsy | Wariant odniesienia A/B to sama podstawa (`PD-17`); AI stopniowo dostaje uprawnienia, kryterium ±0,5 °C (`PM-012`); pętle bez sterowania jako zaburzenie (stan instalacji w pamięci projektu) |
| 8 | Wietrzenie: 5 zdarzeń, spadek wilgotności względnej o 3-11 pp w 15 min i temperatury do −0,9 °C/h; dało minimum okresu | F | Ostrożność oparta na pochodnej („szybki spadek, reaguj wcześniej”) otworzy zawór w trakcie wietrzenia. Cecha „gwałtowny spadek wilgotności” odróżnia wietrzenie od wychłodzenia. Czujnik otwarcia okna byłby pewniejszy | Pochodna w podstawie jako ogólna ostrożność, wektor z pochodnymi wilgotności (`PD-19`); nagłe wychłodzenia (`PM-014`) |
| 9 | Ślady obecności i komputera w gabinecie: +0,1…+0,2 °C/h rano przy pochmurnym niebie, dobowy profil różnicy wilgotności bezwzględnej | H | Przy tak małym efekcie podstawa nie ma czego obsługiwać. Dla modelu lub LLM to cecha pora dnia × dzień tygodnia plus różnica wilgotności bezwzględnej między strefami. Bez czujnika obecności i pomiaru mocy etykiety będą niepewne | Uwagi domowników (`PM-016`); LLM jako źródło głosu AI (`PD-23`, `PM-035`) |
| 10 | Pogoda z HA (met.no) zgadza się z reanalizą: temperatura r = 0,991 (przesunięcie +0,9 °C), zachmurzenie r = 0,98 | F (7,5 doby) | met.no wystarcza na start jako źródło temperatury zewnętrznej i zachmurzenia. Stałe przesunięcie trafi do wektora razem z rodzajem źródła. Prognozy zachmurzenia nie sprawdzano | Podmienialne źródła wejść (`PD-21`); otwarta kwestia „czy prognoza podaje zachmurzenie” w pamięci projektu |
| 11 | Krok czujników: 0,01 °C, zmiany zapisane co ok. 5 min, maks. odstęp między zmianami 70 min | F | Obawa z analizy zasady regulatora (`PM-025`: krok 0,3-0,7 °C psujący pochodną z 10 min) tu nie zachodzi: rozdzielczość pochodnej z 10 min to ok. 0,06 °C/h. Jej szum w nocy (odch. std 0,05-0,07 °C/h) jest jednak rzędu nocnego trendu (ok. −0,05 °C/h), więc nadaje się do kominka i słońca, ale nie do oceny nocnego stygnięcia. Świeżość trzeba liczyć z czasu raportu, a historia HA zapisuje tylko zmiany wartości | Otwarta kwestia „krok raportów czujników” w pamięci projektu; pochodna jako ogólna ostrożność (`PD-19`); świeżość wejść ([ADR 0001](../../adr/0001-podmienialne-zrodla-wejsc.md)) |
| 12 | Doradca i LLM: tabela godzinowa za 7,5 doby to 13 kB (`wyniki/a0_hourly_overview.tsv`), a zdarzenia (kominek, wietrzenie, słońce na czujniku, test przepływów) mają dokładny czas | F (rozmiar) / H (wartość) | Dane mogą posłużyć jako pierwszy prawdziwy przykład do sprawdzenia, czy przegląd poza HA rozpozna zdarzenia, w miejsce scenariuszy syntetycznych ze spike'a doradcy. Mogą też służyć jako etykiety do archiwum odstępstw. Skuteczności LLM tu nie badano | Doradca na żądanie, zmiany zatwierdza człowiek (`PD-20`); LLM jako źródło głosu AI (`PD-23`); spike lokalnego LLM (`PM-035`); spike doradcy i archiwum odstępstw (`PM-026`) |
| 13 | Brakujące czujniki i encje: temperatura podłogi, temperatura czynnika, nasłonecznienie lub natężenie światła w strefie dziennej, obecność w gabinecie i strefie dziennej, moc komputera, kontaktrony okien; fizycznego czujnika temperatury zewnętrznej brak, ale met.no wystarcza jako przybliżenie | F | Bez czujnika podłogi pytania o ochronę masy i temperaturę odczuwalną pozostają otwarte | Temperatura odczuwalna i czujniki fizyczne lub wirtualne (`PD-18`); research czujników podłogi i czynnika (`PM-032`, `PM-033`); podmienialne źródła wejść (`PM-029`) |
| 14 | Reguła okresowa w strefie dziennej jest wyzwalana zboczem: gdy w chwili odpalenia warunek temperatury nie jest spełniony, nie ponawia próby. Długie zamknięcia kończyła dopiero ochrona masy | F (konfiguracja i dane) | Reguły czasowe oceniane w każdym cyklu, a nie tylko przy zmianie warunku, nie mają tej pułapki. Ten sam mechanizm zostawił zaległą flagę podczas testu przepływów (audyt HA) | Podstawa i warstwa wykonawcza: pulsy, ochrona masy (`PM-027`) |

## Ograniczenia

- **Znaczenie `on` = zawór otwarty** potwierdził właściciel słowami 2026-11-13, bez pomiaru przepływu. Wnioski o zaworach nie są z tego powodu warunkowe. Zostają inne zastrzeżenia: nieznana temperatura czynnika, czas reakcji siłownika i próg wykrywalności (sekcja 2).
- **Test przepływów 11.11 11:49-12:16:** 6 automatyzacji zaworów było wyłączonych, flagi „Otwórz zawór” włączone. 46-minutowe otwarcie strefy dziennej to skutek testu. Ten fragment nie opisuje normalnej pracy reguł.
- **Krótka próba.** Okres FULL to 3,23 doby, BEFORE 3,9 doby w innej konfiguracji. W próbie jest jeden kominek, 4 pogodne i 3 pochmurne poranki, 6 nocy do analizy pogody.
- **Zmienne pomieszane ze sobą.** Pogodne dni i mroźne noce przypadły na okres ze stale otwartym zaworem, a pochmurne i cieplejsze na obecny regulator. Wpływów pogody i zaworu nie da się w pełni rozdzielić.
- **Pogoda modelowa.** To wartości dla punktu siatki, a nie pomiar na posesji. Zestaw forecast i reanaliza różnią się w zachmurzeniu (r = 0,70).
- **Brak pomiarów** podłogi, czynnika, obecności, mocy i okien. Wszystko o wpływach bytowych to sygnatury pośrednie.
- **Nieznane miejsce czujników**, więc nie da się ocenić, czy pada na nie słońce. To główna niepewność dla porannych skoków (wiersz 2 tabeli).
- **Arbitralne granice okna kominka** (17:00 → 13:00 następnego dnia). Ogon zaniku do 24,5 °C trwa jeszcze ok. 12 h po oknie. Stała czasowa zaniku zależy od przyjętej bazy i progu (5,4-7,5 h).
- **Dzień kominka w korelacji dziennej ze słońcem.** `a4_weather` (część 2) oznacza dzień 11.11, ale go nie wyłącza z korelacji przyrostu temperatury z dzienną sumą promieniowania (n = 7). Tak liczyła wersja pierwotna i tak zostało dla zgodności liczb. Wniosek z metody, nie ze źródeł: przyrost tego dnia liczony jest w oknie do 16:00, czyli przed rozpaleniem (17:12); tego dnia trwał też test przepływów.
- **Czasy początku zdarzeń** liczone z pochodnej w centrowanym oknie ±15 min są przesunięte wcześniej; opóźnienia między strefami zależą od progu i okna.
- **Szum pochodnej z 10 min** jest rzędu nocnego trendu; w analizie używano pochodnej z okna 30 min.
- **Statystyki godzinowe sprzed 06.11** są nieświeże.
- **Strefa czasowa.** Skrypty liczą czas lokalny w strefie Europe/Warsaw. Pierwsza wersja analizy przyjmowała stałe UTC+1. W listopadzie to to samo; w październiku (czas letni, UTC+2) `a7_long_term_stats` pokazuje cztery godziny z 1 i 3.10 o 1 h później niż wersja pierwotna. Pozostałe liczby się nie zmieniły.
- **Uśrednienie wokół otwarcia zaworu w strefie dziennej** nie rozróżnia opóźnień różniących się o 120 min, bo cykl zaworu jest okresowy.
- **Wykresów nie przygotowano.** Przebiegi są w tabeli godzinowej `wyniki/a0_hourly_overview.tsv` i w przebiegu co 30 min w `wyniki/a5_fireplace.txt`.

## Niesprawdzone

- Temperatura podłogi: brak czujnika.
- Opóźnienie reakcji powietrza i podłogi na zawór: pulsy za krótkie.
- Zależność od temperatury zewnętrznej i wiatru: 6 nocy, pomieszane ze zmianą trybu zaworów.
- Obecność człowieka i praca komputera: brak sygnałów bezpośrednich.
- Przyczyna porannych skoków w strefie dziennej.
- Konwencja Open-Meteo dla promieniowania (średnia z poprzedniej godziny): przyjęta z dokumentacji dostawcy.
- Wynik testu przepływów z 11.11 (czy przy `on` płynie woda) nie jest zapisany w znalezionych źródłach; znaczenie `on` potwierdzono słowami właściciela.
- Recenzja przeliczyła niezależnie czas poza pasmem, brak włączeń termostatu, aktywacje ochrony masy, zamknięcie po kominku i szczyty kominka. Dla `a0_hourly_overview`, `a3_derivatives_inertia`, `a4_weather`, `a6_occupancy`, `a7_long_term_stats` i wzoru położenia słońca sprawdzono tylko odtwarzalność wyniku.
- Narzędzia: `export_history.js` nie był uruchomiony na HA (odtworzony z formatu pliku); `fetch_weather.py` sprawdzono na zapisanych odpowiedziach i z `--dry-run`, bez pobierania przez sieć.

## Recenzja

Zimny recenzent: **akceptacja z uwagami**. Pierwotne skrypty analizy (a0-a9, sprzed przeniesienia do repozytorium) odtworzone bajt w bajt. Obecne narzędzia z `tools/thermal_analysis/` dają te same liczby co pierwotne skrypty (porównanie liczb linia po linii przez developera; różnią się tylko opisy i godziny października w `a7_long_term_stats`), a druga zimna recenzja odtworzyła je ponownie w Dockerze: 218 wskaźników, 0 zmian. Niezależne przeliczenie, bez kodu analizy i z podtrzymaniem ostatniej wartości zamiast interpolacji, potwierdza kluczowe liczby, np. czas poza pasmem (gabinet 80,7 / 53,4 / 40,5%, strefa dzienna 87,3 / 88,8 / 84,9%), 29 aktywacji ochrony masy w gabinecie (7,25 h), 18,23 h zamknięcia zaworu strefy dziennej po kominku i szczyty kominka.

Uwagi recenzji wprowadzono przed zapisem. Najważniejsze: znaczenie `on` (dziś potwierdzone przez właściciela), sprzeczność z §2 oznaczona jako hipoteza, „pulsy dokładały ciepła” zastąpione przez „zawór otwierał się przy przekroczeniu”, opóźnienie gabinetu przy kominku podane jako zakres zależny od definicji, poprawione zdanie o czujnikach ruchu 08.11, opisany test przepływów i wyzwalacz reguły okresowej.

## Sprawy otwarte

1. **Czy czujnik strefy dziennej stoi tam, gdzie rano pada słońce?** Oględziny miejsca rozstrzygną hipotezę porannych skoków. Ma to znaczenie dla blokady i wykrywania kominka (`PD-18`, `PD-19`).
2. **Czy zgłosić rozbieżność ze specyfikacją §2 jako temat architektury?** W danych brak reakcji powietrza na pulsy 15-30 min, przy kilku niewykluczonych wyjaśnieniach. Opcje: temat architektury regulatora i parametrów czasu nagrzewania (`PM-019`) albo odłożenie do danych z dłuższych otwarć.
3. **Czy przed uruchomieniem regulatora zaplanować w HA dłuższe otwarcia zaworu?** Bez nich bezwładności nie da się zmierzyć. Opcje: kilka bloków wielogodzinnych w paśmie tolerancji (zmiana automatyzacji w HA, możliwy chwilowy dyskomfort) albo czekanie na tryb uczenia (`PM-022`).
4. **Czy kupić czujnik podłogi?** Bez niego skuteczność ochrony masy pozostaje nierozstrzygnięta (research czujników podłogi, `PM-032`).

## Jak odtworzyć

Narzędzia: [`tools/thermal_analysis/`](../../../tools/thermal_analysis/README.md). Dane wejściowe: [`dane/`](dane/FORMAT.md), w tym konfiguracja analizy `dane/analysis_config.json`. Wyniki: `wyniki/` (raporty `*.txt`, tabela `a0_hourly_overview.tsv` i wskaźniki `*.metrics.json` dla `compare.py`).

Skrypty uruchamia się w Dockerze, nie na hoście. Z katalogu głównego repozytorium:

```
WORKDIR_HOST=$PWD docker compose -f docker-compose.yaml run --rm ha-env \
  python3 tools/thermal_analysis/run_all.py \
  --data-dir docs/analizy/2026-11-13-praca-obecnego-regulatora/dane \
  --out-dir docs/analizy/2026-11-13-praca-obecnego-regulatora/wyniki
```

| Skrypt | Sekcja dokumentu |
|---|---|
| `a0_hourly_overview.py` | tabela godzinowa (wiersz 12 wniosków) |
| `a1_statistics.py` | 1 |
| `a2_valve_cycles.py` | 2, 4 |
| `a3_derivatives_inertia.py` | 2 |
| `a4_weather.py` | 3 |
| `a5_fireplace.py` | 5 |
| `a6_occupancy.py` | 6 |
| `a7_long_term_stats.py` | 3, 5 |
| `a8_mass_protection.py` | 4 |
| `a9_sensors.py` | metoda |
| `a10_review_checks.py` | poprawki po recenzji (kominek, czujniki ruchu 08.11, szum pochodnej, zanik, przyczyny otwarć) |

Ponowna analiza na nowych danych i porównanie z tą: [`../PROMPT-ponowna-analiza.md`](../PROMPT-ponowna-analiza.md).
