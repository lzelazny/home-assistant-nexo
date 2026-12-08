[![en](https://img.shields.io/badge/lang-en-red.svg)](https://github.com/lzelazny/home-assistant-nexo/blob/main/README.md)
[![pl](https://img.shields.io/badge/lang-pl-yellow.svg)](https://github.com/lzelazny/home-assistant-nexo/blob/main/README.pl.md)

# home-assistant-nexo – Nieoficjalna integracja Nexwell/Nexo dla Home Assistant

**Nieoficjalna integracja umożliwiająca udostępnienie urządzeń zarządzanych przez system Nexwell/Nexo za pośrednictwem Karty Multimedialnej.**

## Obsługiwane zasoby:

- **Oświetlenie i LED** – Włącz / Wyłącz oraz jasność zasobów ściemnianych
- **Ściemniacze i grupy oświetlenia** – Regulacja jasności, także grup LED
- **Przełączniki i grupy wyjść** – Włącz / Wyłącz
- **Czujniki binarne** – Włącz / Wyłącz  
- **Czujniki analogowe**  
- **Rolety** – Otwórz / Zamknij / Zatrzymaj / Ustaw pozycję  
- **Temperatura**  
- **Termostaty**  
- **Bramy**  
- **Strefy alarmowe**  
- **Lokalna stacja pogodowa** – Temperatura, wiatr i pomiary światła
- **Komendy zewnętrzne** – Przyciski uruchamiające automatykę Nexo

### Przyciski komend

Komendy zgłaszane przez mostek są dodawane automatycznie, również po uruchomieniu
integracji. Aby podać nazwy ręcznie, otwórz **Konfiguruj** w integracji Nexo i wpisz
nazwy oddzielone przecinkami w polu **External commands**. Zapis opcji przeładowuje
dany wpis integracji. Przyciski korzystają z aktualnego połączenia swojego mostka.

### Pogoda lokalna

Dane pochodzą z komunikatów `set_weather` Karty Multimedialnej. Encja pogody staje
się dostępna po otrzymaniu pomiarów. Temperatura jest przekazywana w °C, a prędkość
wiatru w m/s; Home Assistant przelicza jednostki zgodnie z ustawieniami.
Zewnętrzna usługa prognozy nie jest wymagana.

## Instalacja

Wymagany **Home Assistant 2026.11.0 lub nowszy** oraz Karta Multimedialna Nexwell dostępna w sieci.

### Marketplace / HACS (zalecane)

Nexo jest dostępne w domyślnym **katalogu Marketplace / HACS**. Nie trzeba dodawać repozytorium niestandardowego. Nadal jest to integracja społecznościowa instalowana przez HACS, a nie integracja wbudowana w Home Assistant Core.

[![Otwórz w HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=lzelazny&repository=home-assistant-nexo&category=integration)

1. Otwórz Marketplace / HACS i wyszukaj **Nexo** lub użyj przycisku powyżej.
2. Pobierz integrację i uruchom ponownie Home Assistant.
3. Otwórz **Ustawienia → Urządzenia i usługi → Dodaj integrację → Nexo** i podaj adres IP oraz port karty (domyślnie **8766**).

### Aktualizacje

Nowe wydania GitHub są udostępniane przez Marketplace / HACS. Przeczytaj opis wydania, zainstaluj aktualizację przez HACS lub jego encję aktualizacji w Home Assistant, a następnie uruchom ponownie Home Assistant. Sama aktualizacja Home Assistant Core nie aktualizuje tej integracji.

**Masz już instalację z custom repository?** Jeśli używałeś `lzelazny/home-assistant-nexo`, pozostaw obecną instalację. Nie trzeba jej reinstalować, konfigurować ponownie ani ręcznie usuwać wpisu repozytorium niestandardowego. Przyjęcie do katalogu nie zmienia konfiguracji, identyfikatorów encji ani automatyzacji. Kolejne aktualizacje nadal pochodzą z tego samego repozytorium; sprawdzaj opis każdego wydania pod kątem zmian wymagających działania.

Jeśli instalowałeś integrację przez ręczne kopiowanie plików, pobierz Nexo przez Marketplace / HACS, aby zarządzał kolejnymi aktualizacjami, i uruchom ponownie Home Assistant. Zachowaj istniejący wpis konfiguracji Nexo.

Dla autorów: scal zmiany, zwiększ `version` w `custom_components/nexo/manifest.json`, sprawdź testy i walidacje, a następnie opublikuj GitHub Release z odpowiadającym wersji tagiem i opisem zmian. Każde wydanie nie wymaga ponownego zgłoszenia do katalogu.

### Instalacja ręczna


Aby zainstalować integrację:

1. **Skopiuj folder `nexo`** do katalogu `custom_components` w Home Assistant.

   ![Struktura folderów](img/folder_structure.jpg)

2. **Zrestartuj Home Assistant.**  
3. Przejdź do **Ustawienia → Dodaj integrację → nexo**.

   ![Dodaj integrację](img/add_integration.jpg)

4. **Wprowadź adres IP** Karty Multimedialnej Nexwell.

   ![Kreator konfiguracji](img/config_wizard.jpg)

5. **Gotowe! Ciesz się integracją.**

   ![Ciesz się](img/enjoy.jpg)

## Licencja

Projekt jest objęty licencją [Apache 2.0 License](https://github.com/lzelazny/home-assistant-nexo/blob/main/LICENSE).

## Lamele rolet (1.6.2)

Rolety z `time_pulse > 0` otrzymują sterowanie lamelami w istniejącej encji cover. Identyfikatory i dotychczasowe sterowanie wysokością pozostają bez zmian. `blind_slope` to bezpośrednio procent 0–100; brak wartości lub 255 oznacza nieznane położenie. Po wysłaniu polecenia integracja czeka na stan z karty. Zwykłe rolety bez dodatniego czasu impulsu nie otrzymują sterowania lamelami.

```yaml
action: cover.set_cover_tilt_position
target:
  entity_id: cover.twoja_roleta
data:
  tilt_position: 50
```

Dla zasobu 10226944 wysyłane jest `{"type":"resource","id":10226944,"cmd":{"blind_op":64,"blind_level":255,"blind_slope":50}}`. Wysokość pozostaje bez zmian. Lamele ustawiaj po zatrzymaniu ruchu wysokości, tak jak w TouchPanel. Procent jest przekazywany bez odwracania; fizyczna orientacja na krańcach zależy od instalacji i nie została sprawdzona na sprzęcie.

## Osobne sensory pogodowe

Oprócz encji pogody plik `nexo_weather_sensors.py` udostępnia siedem sensorów korzystających z tego samego połączenia i modelu danych:

| Pomiar | Źródło | Jednostka |
|---|---|---|
| Temperatura | `air.temperature` | °C |
| Prędkość wiatru | `air.wind` | m/s |
| Oświetlenie ogólne | `light.low` | lx |
| Oświetlenie północ / wschód / południe / zachód | `light.north/east/south/west` | klx |

Jednostki światła potwierdzono na instalacji. `light.intensity` jest wartością wyliczaną i nie służy jako oświetlenie ogólne. Odczyty nie są przeskalowywane. Sensory kierunkowe zachowują klx jako zwykłe sensory liczbowe z ikoną światła, ponieważ klasa `illuminance` w HA dopuszcza tylko lx. Wszystkie siedem sensorów ma klasę stanu `measurement` do statystyk.

Nowe unique ID to `{entry_id}_nexoweather_temperature`, `{entry_id}_nexoweather_wind_speed`, `{entry_id}_nexoweather_light` i `{entry_id}_nexoweather_light_north/east/south/west`. Nazwy zaczynają się od `NexoWeather`; entity ID nadaje HA i można je zmienić. Identyfikatory istniejącej encji pogody oraz pozostałych encji pozostają bez zmian.

Snapshot początkowy i wiadomości na żywo aktualizują sensory. Brak odczytu oznacza stan nieznany, zero jest prawidłowym pomiarem. Po utracie połączenia pogoda i sensory stają się niedostępne. Nowe połączenie czeka na świeże dane, bez przywracania odczytów z poprzedniej sesji. Powstaje jeden zestaw siedmiu sensorów na skonfigurowaną kartę, również gdy stacja nie przesłała jeszcze danych.
