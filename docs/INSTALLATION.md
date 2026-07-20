# Встановлення

## Варіант A — профіль `ha-solarman`

1. Переконайтеся, що Home Assistant бачить Solarman-логер.
2. Перевірте порт:

```bash
nc -zv 192.168.1.208 8899
```

3. Скопіюйте `solarman/deye_evse_22kw.yaml` у:

```text
/config/custom_components/solarman/inverter_definitions/custom/
```

4. Перезапустіть контейнер Home Assistant.
5. Додайте пристрій із власним профілем.

## Варіант B — REST API

```bash
cd /home/ha
mkdir -p deye_evse_test
cd deye_evse_test
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Скопіюйте файли, створіть `.env`, перевірте запуск вручну, потім установіть systemd unit.

## Home Assistant у Docker

Профіль зберігається у змонтованій папці `/config`, а не всередині тимчасової файлової системи контейнера. File Browser має відкривати саме цю змонтовану папку.
