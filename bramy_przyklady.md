# Brama garażowa — konfiguracja w Home Assistant

Integracja udostępnia osobno zasoby zgłoszone przez Nexo. W tym przykładzie:

| Encja | Znaczenie |
| --- | --- |
| `binary_sensor.brama_garazowa` | Dolny czujnik: `off` = zamknięta, `on` = niezamknięta. |
| `lock.brama_garaz` | Wysłanie impulsu do sterownika przez `lock.unlock`. |
| `switch.brama_garazowa` | Przekaźnik; nie używamy go bezpośrednio w tej konfiguracji. |

Sterowanie jest krokowe: impuls uruchamia otwieranie lub zamykanie, podczas ruchu zatrzymuje bramę, a kolejny impuls po zatrzymaniu zmienia kierunek. Czujnik potwierdza tylko pełne zamknięcie — nie rozróżnia ruchu, zatrzymania i pełnego otwarcia. Dlatego nie można wiernie przypisać impulsu do osobnych poleceń `cover`: otwórz, zamknij i stop.

Proponowane rozwiązanie to czujnik z ikoną bramy i przycisk wysyłający impuls. Nie wymaga zmian w plikach integracji.

## 1. Czujnik — `/config/configuration.yaml`

Dodaj poniższy wpis. Jeśli masz już `template:`, dopisz do niego element `- binary_sensor:`, bez powtarzania klucza `template:`. Przy `template: !include templates.yaml` wklej do `/config/templates.yaml` samą listę zaczynającą się od `- binary_sensor:`. Jeśli korzystałeś z wcześniejszego przykładu `cover`, usuń tylko tamten wpis i zastąp go tym czujnikiem.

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

Sprawdź konfigurację i przeładuj encje szablonowe lub uruchom ponownie HA. Sprawdź, czy utworzona encja nazywa się `binary_sensor.nexo_brama_garazowa`; jeśli HA nadał inną nazwę, użyj jej w karcie poniżej. Stan „otwarta” oznacza tutaj **niezamknięta**, niekoniecznie całkowicie otwarta. Stan zależy od aktualności danych Nexo.

## 2. Przycisk — dashboard

Wybierz **Edytuj dashboard → Dodaj kartę → Ręcznie** i wklej cały blok. W dashboardzie edytowanym przez interfejs nie zmieniasz żadnego pliku. Jeśli używasz dashboardu YAML, dodaj kartę do listy `cards:` w jego pliku.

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

Kliknięcie wysyła jeden impuls; przytrzymanie pokazuje szczegóły czujnika. Zachowaj wcięcia: `target` jest wewnątrz `tap_action`, a `entity_id` wewnątrz `target`. Każde kolejne kliknięcie może zatrzymać bramę lub zmienić kierunek jej ruchu.

Dla innej bramy zamień encje czujnika i zamka na właściwe oraz nadaj szablonowi inną nazwę i `unique_id`. Sprawdź wcześniej, czy jej czujnik również zgłasza `off` przy zamknięciu.
