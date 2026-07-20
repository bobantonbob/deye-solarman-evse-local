# Deye EVSE → Home Assistant через Solarman (локально, без хмари)

# Deye EVSE Local Integration for Home Assistant

Local control and monitoring of a Deye single-phase EV charger through a Solarman Wi-Fi logger, without using the Deye cloud.

<p align="center">
  <img src="docs/images/deye-evse-device.webp"
       alt="Deye SUN-EVSE22K01-EU EV charger"
       width="420">
</p>

## Home Assistant result

The custom Solarman profile exposes local control and real-time monitoring entities directly in Home Assistant.

Available entities include:

- requested charging power;
- calculated requested current;
- actual charging power;
- actual charging current;
- charging voltage;
- supply voltage;
- charging state flags;
- EVSE operating status;
- rated charger power;
- Modbus slave address.

<p align="center">
  <img src="docs/images/home-assistant-evse-sensors.png"
       alt="Deye EVSE sensors in Home Assistant"
       width="420">
</p>

## Local charging-power control

Charging power is controlled by writing directly to holding register `0x0012`.

- `0 W` stops charging;
- each `230 W` step represents approximately `1 A`;
- the configured range is `0–6900 W`;
- the supported charging-current range is approximately `5–30 A`.

The new value is written immediately. Monitoring entities are refreshed by the Solarman integration on its normal polling interval.

<p align="center">
  <img src="docs/images/home-assistant-evse-control.png"
       alt="Deye EVSE charging power control in Home Assistant"
       width="420">
</p>

## Solarman configuration

Example connection settings:

- Transport: `TCP`
- Port: `8899`
- Profile: `custom/deye_evse_22kw.yaml`
- Modbus slave ID: `3`

Use the local IP address assigned to your own Solarman logger.

<p align="center">
  <img src="docs/images/solarman-evse-configuration.png"
       alt="Solarman configuration for Deye EVSE"
       width="420">
</p>
Локальна інтеграція **однофазної зарядної станції Deye EVSE** з Home Assistant через Solarman V5 / Modbus TCP-тунель на порту `8899`.

Цей репозиторій документує повний шлях: Home Assistant знаходить Solarman-логер, але не має готового профілю зарядної станції; ми перевіряємо локальне підключення, визначаємо Modbus-параметри, підтверджуємо регістр читання/запису та додаємо власний YAML-профіль у `ha-solarman`.

> **Статус:** робочий proof-of-concept / v0.1.0. Підтверджено локальне читання і керування заданою потужністю через holding register `18`.

## Що вже працює

- локальне підключення без хмари;
- виявлення Solarman-логера Home Assistant;
- власний профіль `ha-solarman`;
- сенсор заданої потужності;
- регулятор заданої потужності;
- локальний REST API для встановлення струму, старту і зупинки;
- автозапуск API через `systemd`;
- безпечні read-only утиліти для перевірки та сканування регістрів.

## Confirmed Modbus register map

| Register | Decimal | Description              |   Scale |
| -------- | ------: | ------------------------ | ------: |
| `0x0012` |      18 | Requested charging power |   `1 W` |
| `0x0026` |      38 | Actual charging power    |  `10 W` |
| `0x0029` |      41 | EVSE supply voltage      | `0.1 V` |
| `0x002C` |      44 | Charging voltage         | `0.1 V` |
| `0x002F` |      47 | Charging current         | `0.1 A` |
| `0x0038` |      56 | Rated EVSE power         |   `1 W` |
| `0x0039` |      57 | Raw operating status     |     raw |
| `0x004D` |      77 | Charging activity flag   |     raw |
| `0x004E` |      78 | Session-state flag       |     raw |

Observed state values:

| Condition      | Status raw | Charging flag | Session flag |
| -------------- | ---------: | ------------: | -----------: |
| Charging       |      `416` |           `0` |          `0` |
| Stopped / idle |      `641` |           `1` |          `1` |

## Підтверджені параметри тестового пристрою

| Параметр          |                                Значення |
| ----------------- | --------------------------------------: |
| Тип               |                          однофазна EVSE |
| Solarman port     |                                  `8899` |
| Modbus Slave ID   |                                     `3` |
| Holding register  |                         `18` (`0x0012`) |
| Читання           |                                    FC03 |
| Запис             | FC16 / Write Multiple Holding Registers |
| Значення регістра |               задана потужність у ватах |

Для однофазної зарядки використовується наближення:

```text
power_w = current_a × 230
```

| Струм | Значення регістра |
| ----: | ----------------: |
|  стоп |             `0 W` |
|   5 A |          `1150 W` |
|   6 A |          `1380 W` |
|  10 A |          `2300 W` |
|  16 A |          `3680 W` |
|  25 A |          `5750 W` |
|  30 A |          `6900 W` |

## Важливо перед початком

Карта регістрів може відрізнятися залежно від моделі, ревізії та прошивки. Не записуйте невідомі регістри. Спочатку виконуйте лише читання, звіряйте значення з реальною поведінкою зарядки, і тільки після цього робіть контрольований запис.

Максимальний струм у конфігурації має відповідати зарядній станції, кабелю, автомату та виділеній потужності.

## Структура репозиторію

```text
.
├── README.md
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── requirements.txt
├── .env.example
├── api/
│   └── evse_api.py
├── systemd/
│   └── deye-evse-api.service
├── solarman/
│   └── deye_evse_22kw.yaml
├── tools/
│   ├── read_register.py
│   └── scan_registers.py
├── home-assistant/
│   └── rest_commands.yaml
└── docs/
    ├── INSTALLATION.md
    ├── HOW_IT_WORKS.md
    ├── REGISTER_MAP.md
    ├── RESEARCH_METHOD.md
    └── TROUBLESHOOTING.md
```

## Швидкий старт: власний профіль `ha-solarman`

1. Встановіть інтеграцію `ha-solarman` через HACS.
2. Скопіюйте файл:

```text
solarman/deye_evse_22kw.yaml
```

до:

```text
/config/custom_components/solarman/inverter_definitions/custom/deye_evse_22kw.yaml
```

3. Повністю перезапустіть Home Assistant.
4. Додайте знайдений Solarman-пристрій.
5. Оберіть профіль `custom/deye_evse_22kw.yaml`.
6. Вкажіть власні параметри:
   - IP зарядки/логера;
   - порт `8899`;
   - серійний номер Solarman-логера;
   - Modbus Slave ID `3` (перевірте для свого пристрою).
7. Спочатку протестуйте безпечне значення, наприклад `1380 W` ≈ `6 A`.

## Швидкий старт: локальний REST API

### 1. Підготовка

```bash
sudo mkdir -p /home/ha/deye_evse_test
sudo chown -R ha:ha /home/ha/deye_evse_test
cd /home/ha/deye_evse_test
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Скопіюйте `api/evse_api.py`, `requirements.txt` і створіть `.env` на основі `.env.example`.

### 2. Запуск вручну

```bash
set -a
source .env
set +a
./venv/bin/python evse_api.py
```

API слухає `0.0.0.0:8765`.

### 3. Перевірка

```bash
curl http://127.0.0.1:8765/status
curl -X POST http://127.0.0.1:8765/set \
  -H 'Content-Type: application/json' \
  -d '{"amps": 6}'
curl -X POST http://127.0.0.1:8765/stop
curl -X POST http://127.0.0.1:8765/start \
  -H 'Content-Type: application/json' \
  -d '{"amps": 6}'
```

### 4. Автозапуск

```bash
sudo cp systemd/deye-evse-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now deye-evse-api.service
sudo systemctl status deye-evse-api.service --no-pager
```

## Для кого цей репозиторій

- власники Deye EVSE із Solarman-логером;
- користувачі Home Assistant;
- інсталятори СЕС та EVSE;
- розробники власних профілів `ha-solarman`;
- усі, хто хоче локальне керування без залежності від хмари.

## Авторство та спільнота

Проєкт підготовлено для практичного використання та навчального відео каналу **ANMAelectric**. Пропозиції, перевірені карти регістрів, підтримка інших прошивок і pull requests вітаються.

## Відмова від відповідальності

Це неофіційний community-проєкт, не пов’язаний із Deye або Solarman. Усі зміни ви виконуєте на власний ризик. Неправильний запис у Modbus-регістри може змінити службові параметри пристрою.

## Contributions are welcome

This project is still under active investigation.

The currently documented registers were discovered through controlled
experiments with different charging states, power limits and current levels.
There may be additional registers for:

- session energy;
- charging duration;
- cable and vehicle states;
- alarms and fault codes;
- charger temperature;
- schedules and charging modes.

Pull requests, register dumps, test results and documentation improvements
are welcome.

When submitting test results, please include:

- EVSE model;
- firmware version, if known;
- Solarman logger model;
- Modbus slave ID;
- charger state during the test;
- requested current or power;
- register values before and after the change.

Do not publish logger serial numbers, passwords, tokens or public IP addresses.
