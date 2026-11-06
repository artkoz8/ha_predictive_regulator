# Specyfikacja: Inteligentny Regulator Temperatury AI

Oto kompletna, zunifikowana specyfikacja funkcjonalna i architektoniczna inteligentnego regulatora temperatury, uwzględniająca wszystkie wymagania i fizykę budynku.

## 1. Architektura i Stos Technologiczny

*   **Środowisko:** Home Assistant (dystrybucja jako niestandardowy komponent HACS).
*   **Technologia:** Skrypt w języku Python obsługujący logikę sterowania, wykorzystujący biblioteki uczenia maszynowego (do zbudowania algorytmu Model Predictive Control - MPC).
*   **Przechowywanie danych:** Baza szeregów czasowych (wbudowany Recorder/InfluxDB) do zasilania procesu uczenia na danych historycznych.
*   **Aktorzy:** Elektrozawory poszczególnych pętli grzewczych (podłogówka/grzejniki).

## 2. Ograniczenia Fizyczne i Bezwładność (Stałe Systemu)

Algorytm predykcyjny bazuje na ścisłych ograniczeniach fizycznych układu:

*   **Opóźnienie zaworu:** 5 minut na reakcję mechaniczną elektrozaworu do momentu rozpoczęcia/zakończenia przepływu czynnika.
*   **Czas nagrzewania (Cold start):** 15–30 minut od otwarcia przepływu do zauważalnego oddawania ciepła do pomieszczenia.
*   **Czas stygnięcia (Zapas ciepła):** 30–90 minut oddawania energii z wylewki po fizycznym zamknięciu zaworu.
*   **Tolerancja odczuwalna:** System ma za zadanie utrzymać temperaturę bez oscylacji przekraczających ±0,5°C.

## 3. Logika Przestrzenna: Dom jako Połączony Organizm

Zamiast izolowanego sterowania każdym pokojem, system traktuje budynek jako termiczne naczynia połączone.

*   **Master Setpoint i Lokalne Offsety:** Użytkownik definiuje główną temperaturę zadaną dla domu (np. 23.5°C). Poszczególne pokoje posiadają jedynie wąski zakres odchyleń (Offset, np. od -1.0°C do +1.0°C). Zapobiega to niemożliwym do spełnienia żądaniom, gdy powietrze stale się miesza.
*   **Migracja pozioma (Parter):** Skok temperatury w jednym pomieszczeniu (np. salonie) wpływa na przewidywania dla stref sąsiadujących (kuchnia, korytarz).
*   **Migracja pionowa (Komin termiczny):** Ciepło naturalnie unosi się do góry przez otwartą klatkę schodową. Model sterujący piętrem otrzymuje na wejściu dane z parteru. Gdy na dole zacznie gwałtownie rosnąć temperatura (np. od kominka), system na piętrze prewencyjnie przymknie zawory, spodziewając się uderzenia gorącego powietrza z dołu.

## 4. Wektor Danych Treningowych i Decyzyjnych (Inżynieria Cech)

Algorytm co kilka minut pobiera pakiet danych i symuluje przyszłość (60-90 minut do przodu).

*   **Mikroklimat strefy:** Aktualna temperatura, docelowa temperatura, wilgotność oraz ich pochodne (`temp_delta_10m`, `humidity_delta_10m`).
*   **Kontekst zewnętrzny:** Aktualna pogoda, prognoza (na 2h), aktualne lumeny wewnątrz, trend zmiany lumenów (`lumens_delta_10m`).
*   **Pamięć cieplna i czas:** Suma nasłonecznienia z 4 godzin (`lumens_sum_4h`), czas od ostatniego zamknięcia elektrozaworu (`time_since_valve_closed`), oraz czas zakodowany trygonometrycznie (sin/cos) definiujący kąt padania słońca i cykl dobowy.
*   **Zasilanie grzewcze:** Obliczona temperatura czynnika wchodzącego na podłogę.
*   **Kontekst globalny (Kondygnacje):** Średnia temperatura parteru i piętra oraz ich gwałtowne trendy (pochodne).

## 5. Algorytmy Reakcji na Skrajne Zaburzenia

*   **Kominek (15 kW):** System identyfikuje uruchomienie kominka przez ekstremalny, lawinowy wzrost temperatury (wysokie `temp_delta_10m`) połączony ze spadkiem wilgotności względnej i brakiem silnego nasłonecznienia. Powoduje to natychmiastowe odcięcie zaworów na parterze i przygotowanie piętra na napływ ciepła.
*   **Zyski słoneczne (Akumulacja w podłodze):** Dzięki całce nasłonecznienia (`lumens_sum_4h`) system "wie", że beton w salonie został naładowany energią słońca. Nawet gdy zajdzie słońce, elektrozawory pozostaną zamknięte, a system pozwoli podłodze naturalnie oddawać nagromadzone ciepło.

## 6. Komfort Subiektywny i Uczenie Użytkownika (RLHF)

*   **Obejście temperatury promieniowania:** Gdy powietrze ma odpowiednią temperaturę (23.5°C), ale podłoga jest tak długo wychłodzona, że stopy odczuwają zimno, użytkownik klika przycisk: *"Jest za zimno"*.
*   **Mikro-pulsowanie:** Zgłoszenie to obniża tymczasowo wirtualny odczyt termometru dla AI. System wymusza krótki wtrysk ciepłego czynnika (10-15 min), aby "złamać chłód" wylewki bez przegrzewania powietrza ponad tolerancję 0,5°C.
*   **Długoterminowa korekta:** System loguje ten feedback i w przyszłości nie dopuści do tak długich przerw w cyrkulacji wody, samodzielnie stosując prewencyjne mikro-pulsy.

## 7. Wymóg Konfiguracyjny: Krzywa Grzewcza

*   Ponieważ temperatura czynnika dynamicznie zmienia czas potrzebny na nagrzanie pokoju (i brak jest integracji API z pompą/piecem), panel integracji w Home Assistant zawiera interfejs wprowadzania punktów krzywej pogodowej.
*   Python interpoluje podane punkty z aktualną temperaturą zewnętrzną, stale dostarczając modelowi predykcyjnemu wiedzę o tym, "z jaką siłą" instalacja będzie obecnie grzać.
