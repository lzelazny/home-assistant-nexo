# Bramy i furtki — przykłady sterowania krokowego

Ten dokument opisuje konfigurację dla napędu sterowanego jednym krótkim impulsem oraz czujnika informującego wyłącznie, czy brama jest zamknięta. Przykłady korzystają z obecnej integracji Nexo, bez zmiany jej kodu. Nie są uniwersalną konfiguracją dla każdego napędu.

## Dlaczego w Home Assistant widać kilka encji

Integracja odwzorowuje osobno zasoby zgłaszane przez system Nexo. Nie składa automatycznie fizycznych wyjść i czujników w jedno urządzenie bramy. Określenie „surowe zasoby” oznacza ten podział — wartości są nadal tłumaczone na stany encji HA.

W analizowanej instalacji występują:

| Zasób Nexo | ID | Encja HA | Rola |
|---|---|---|---|
| `gate`, „Brama garaz” | `33554688` | `lock.brama_garaz` | Zasób funkcyjny: stan bramy i wyzwolenie impulsu |
| `sensor`, „Brama garazowa” | `197136` | `binary_sensor.brama_garazowa` | Dolny czujnik zamknięcia |
| `output`, „*Brama garazowa” | `8395776` | `switch.brama_garazowa` | Techniczne wyjście przekaźnikowe |

Panel Nexo ukrywa na liście zasoby, których nazwa systemowa zaczyna się od `*`. Integracja obecnie nie stosuje tego filtra, dlatego wyjście może być widoczne jako switch. Gwiazdka oznacza regułę prezentacji, a nie usunięcie zasobu ani automatyczne przypisanie go do konkretnej bramy.

Nazwy i ID w przykładach pochodzą z jednej instalacji. W swojej instalacji sprawdź **Narzędzia deweloperskie → Stany**. JSON `initial_data` zawiera ID Nexo, ale nie zawiera nadanych przez HA `entity_id`. Podobieństwo nazw nie wystarcza do ustalenia powiązań.

## Jak działa sterowanie krokowe

Zasób funkcyjny wyzwala krótki impuls na przekaźniku. To sterownik napędu, a nie integracja, wybiera działanie:

| Stan napędu | Efekt kolejnego impulsu |
|---|---|
| Zamknięta | Rozpoczęcie otwierania |
| Otwiera się | Zatrzymanie |
| Zatrzymana po otwieraniu | Rozpoczęcie zamykania |
| Całkowicie otwarta | Rozpoczęcie zamykania |
| Zamyka się | Zatrzymanie |
| Zatrzymana po zamykaniu | Rozpoczęcie otwierania |

Ten sam schemat można zastosować do bram wjazdowych i furtek, **jeżeli ich sterowniki rzeczywiście działają w ten sposób**. Przykłady kierunkowego „otwórz/zamknij” nie dotyczą np. samego elektrozaczepu.

W obecnej integracji zarówno `lock.lock`, jak i `lock.unlock` wywołują impuls `operation: 2` na zasobie `gate`. Nie są to dwa różne kierunkowe polecenia. W poniższych przykładach konsekwentnie używamy `lock.unlock`, żeby wyzwolić jeden impuls.

Nie sterujemy bezpośrednio `switch.brama_garazowa`: korzystamy z zasobu funkcyjnego, pozostawiając przypisanie wyjścia i czas impulsu po stronie Nexo. Stan switcha `off` oznacza nieaktywny przekaźnik, a nie zamkniętą bramę.

## Co naprawdę wiadomo o położeniu

W analizowanej instalacji potwierdzono logiem cykl zamknięta → otwieranie → otwarta → zamykanie → zamknięta:

| Odczyt | Znaczenie w tej instalacji |
|---|---|
| `gate.state.value = 2` / lock `locked` | Zamknięta |
| `gate.state.value = 1` / lock `unlocked` | Niezamknięta |
| `sensor.state.value = 101` / binary sensor `off` | Dolny czujnik potwierdza zamknięcie |
| `sensor.state.value = 102` / binary sensor `on` | Brama poza dolnym czujnikiem |

Czujnik nie informuje, czy brama jest na samej górze, czy się porusza, ani w którą stronę jedzie. Brama podczas podnoszenia, postoju poza dołem i opuszczania może cały czas raportować ten sam stan „niezamknięta”. Nie należy z niego wyliczać procentu otwarcia.

Sprawdź polaryzację czujnika w swojej instalacji przed użyciem przykładów. `locked` w tej integracji oznacza interpretację położenia bramy, nie potwierdzenie fizycznego zaryglowania. Ponadto obecne encje zasobów mogą po utracie łącza zachować stary stan; szablon poniżej nie dodaje kontroli świeżości danych ani połączenia.

## Dlaczego nie ma zwykłego sterowalnego cover

Obecna integracja wystawia zasób `gate` jako `lock`, nie jako natywny `cover`. Standardowe rolety są obsługiwane oddzielnie.

Jednego impulsu nie można wiernie przypisać do trzech gwarantowanych operacji cover: otwórz, zamknij i stop. Impuls podczas zamykania zatrzyma bramę, a impuls po zatrzymaniu może ją otworzyć. Brakuje informacji potrzebnej do rozróżnienia tych sytuacji.

Template `cover` w HA wymaga `open_cover` albo `set_cover_position`; wariant tylko ze stanem jest odrzucany przez walidator. Wcześniejszy przykład bez tych akcji był niepoprawny. Nie dodajemy fikcyjnych akcji ani nie nazywamy impulsu gwarantowanym poleceniem kierunkowym.

Poniżej tworzymy **binary sensor z klasą garage_door**, która zapewnia ikonę i opis stanu bramy. Kliknięcie karty wysyła osobny impuls. To prezentacja bramy na dashboardzie, nie encja domeny cover; nie obsługuje usług cover.open_cover/close_cover.

## 1. Szablon czujnika w configuration.yaml

Usuń wcześniejszy przykładowy wpis `cover` i zastąp go poniższym. Jeżeli masz już klucz `template:`, dopisz element `- binary_sensor:` do istniejącej listy, bez tworzenia drugiego klucza. Przy `template: !include templates.yaml` do pliku dołączanego trafia sama lista od `- binary_sensor:`. Nie usuwaj innych własnych szablonów.

```yaml
template:
  - binary_sensor:
      - name: "Nexo brama garażowa"
        unique_id: nexo_gate_33554688_status
        default_entity_id: binary_sensor.nexo_brama_garazowa
        device_class: garage_door
        availability: >
          {{ states('binary_sensor.brama_garazowa') in ['on', 'off'] }}
        state: >
          {{ is_state('binary_sensor.brama_garazowa', 'on') }}
```

Sprawdź konfigurację i przeładuj encje szablonowe lub uruchom ponownie HA. Zweryfikuj utworzone `entity_id`; `default_entity_id` jest propozycją, a istniejący wpis rejestru lub konflikt nazw może dać inną nazwę. Jeśli wcześniej utworzyłeś ten szablon, popraw istniejący zamiast dodawać duplikat.

HA pokazuje `on` jako „otwarta”. W tym przypadku oznacza to **„niezamknięta”**, a nie 100% otwarcia. Dla innej bramy lub furtki zmień nazwę, unikalny identyfikator i encję czujnika; klasa `opening` może być odpowiedniejsza niż `garage_door`.

## 2. Karta dashboardu

Wybierz **Edytuj dashboard → Dodaj kartę → Ręcznie** i wklej:

```yaml
type: button
entity: binary_sensor.nexo_brama_garazowa
name: Brama garażowa — impuls
show_name: true
show_state: true
tap_action:
  action: perform-action
  perform_action: lock.unlock
  target:
    entity_id: lock.brama_garaz
hold_action:
  action: more-info
```

Karta wyświetla ikonę i stan czujnika bramy. Każde kliknięcie wyzwala impuls za pośrednictwem obecnej encji lock. Przytrzymanie otwiera szczegóły czujnika. Nie trzeba instalować dodatkowej karty z HACS.

### Błąd `expected a mapping at 'target'. Got None`

Ten błąd oznacza, że do akcji trafił pusty `target` zamiast mapy wskazującej encję. Sprawdź zapisany YAML karty: `target:` musi znajdować się **wewnątrz `tap_action`**, na tym samym poziomie wcięcia co `perform_action:`, a `entity_id:` o dwa odstępy głębiej. Nie pozostawiaj samego `target:` bez zawartości. Pole `entity:` na początku karty służy do wyświetlania czujnika i nie zastępuje celu akcji.

Powyższy przykład jest kompletną konfiguracją **karty dashboardu**. Jeśli edytujesz tylko akcję kliknięcia, użyj zawartości `tap_action`, bez pozostałych pól karty. Sam komunikat błędu nie wskazuje, w którym miejscu zapisanej konfiguracji zgubiono cel.

Do osobnego sprawdzenia w **Narzędzia deweloperskie → Akcje → tryb YAML** użyj innego, poniższego formatu:

```yaml
action: lock.unlock
target:
  entity_id: lock.brama_garaz
```

Uruchomienie tej akcji wysyła rzeczywisty impuls do bramy: zależnie od jej położenia i ruchu może ją uruchomić albo zatrzymać. W tym edytorze nie wklejaj całej karty ani klucza `tap_action`. Jeżeli błąd nadal występuje, sprawdź zapisany YAML wywołującej go karty, skryptu lub automatyzacji — każdy taki krok musi mieć własny poprawny cel.

## 3. Ręczna automatyzacja „Otwórz”

Utwórz pustą automatyzację i w jej edytorze YAML wklej poniższy blok. Pusta lista `triggers` oznacza brak automatycznego uruchamiania. Użyj przycisku **Uruchom działania**.

```yaml
alias: Brama garażowa — otwórz
description: Impuls otwierający, gdy dolny czujnik potwierdza zamknięcie.
triggers: []
conditions: []
actions:
  - condition: state
    entity_id: binary_sensor.brama_garazowa
    state: "off"

  - condition: state
    entity_id: lock.brama_garaz
    state: "locked"

  - action: lock.unlock
    target:
      entity_id: lock.brama_garaz
mode: single
```

Warunki są wewnątrz `actions`, żeby były sprawdzane także przez ręczne „Uruchom działania”. W razie niezgodności odczytów, stanu nieznanego lub niedostępnego impuls nie zostanie wysłany. Nie chroni to przed nieaktualnymi odczytami, które nadal wyglądają na poprawne.

## 4. Ręczna automatyzacja „Zamknij impulsem”

**Uruchamiaj ją przy całkowicie otwartej i nieruchomej bramie.** Sam dolny czujnik nie pozwala sprawdzić tego warunku. To przykład ręcznego użycia impulsu, nie niezawodna automatyzacja zamykania o określonej godzinie lub po opuszczeniu domu.

```yaml
alias: Brama garażowa — zamknij impulsem
description: >
  Używać przy całkowicie otwartej i nieruchomej bramie.
  Czujnik nie pozwala sprawdzić tego automatycznie.
triggers: []
conditions: []
actions:
  - condition: state
    entity_id: binary_sensor.brama_garazowa
    state: "on"

  - condition: state
    entity_id: lock.brama_garaz
    state: "unlocked"

  - action: lock.unlock
    target:
      entity_id: lock.brama_garaz
mode: single
```

Warunki potwierdzają tylko „niezamknięta”. Jeśli brama jedzie, impuls ją zatrzyma; jeśli zatrzymała się po zamykaniu, impuls rozpocznie otwieranie. Nie dodawaj ponawiania impulsów na podstawie samego braku potwierdzenia zamknięcia.

`mode: single` zapobiega równoczesnemu wykonaniu tej samej automatyzacji, ale nie blokuje kolejnego ręcznego uruchomienia po zakończeniu krótkiej sekwencji ani impulsów z panelu, pilota lub drugiej automatyzacji. Przykłady nie śledzą kierunku ruchu i nie zastępują zabezpieczeń sterownika napędu.

Jeśli wpisujesz automatyzacje bezpośrednio do `automations.yaml`, każda jest elementem listy: dodaj `-` przed `alias` i odpowiednio wcięcia. Bloki powyżej są przeznaczone do edytora YAML pojedynczej automatyzacji.

## Dostosowanie do innej bramy lub furtki

Zmień encję lock i czujnika na odpowiadające konkretnemu zasobowi funkcyjnemu. Dla każdego szablonu użyj innego `unique_id` oraz nazwy. Najpierw potwierdź zachowanie napędu i znaczenie odczytów przy fizycznym zamknięciu i otwarciu. Nie używaj switcha tylko dlatego, że ma podobną nazwę.

## Dokumentacja Home Assistanta

- [Encje szablonowe](https://www.home-assistant.io/integrations/template/)
- [Klasy czujników binarnych](https://www.home-assistant.io/integrations/binary_sensor/)
- [Akcje kart dashboardu](https://www.home-assistant.io/dashboards/actions/)
