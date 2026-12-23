# OceaniqHub

Открытый компьютер для морского аквариума на Raspberry Pi. Следит за водой, управляет светом, помпами, дозатором и автодоливом, а при протечке останавливает оборудование.

**[Сайт](https://oceaniqhub.ru)** · **[Живое демо](https://demo.oceaniqhub.ru)** · [In English](#in-english)

![Дашборд OceaniqHub](docs/img/dashboard.webp)

## Зачем

Обычно у каждого прибора в аквариуме своё приложение или розетка с таймером, и друг о друге они не знают. OceaniqHub собирает их в одну систему: она видит состояние воды и может остановить всё сразу, если что-то пошло не так.

Проект начинался для собственного рифа на 120 литров. Продавать его не планируется, код открыт для всех.

## Что готово

Проект в разработке. Логика и дашборд работают, железо подключается постепенно.

| Часть | Состояние |
|---|---|
| Дашборд, режимы, расписания, алармы, журнал, тесты воды, подмены | Работает |
| Home Assistant (MQTT), уведомления в Telegram | Работает |
| Датчики на Raspberry Pi: DS18B20, ADS1115 (pH, ОВП, проводимость), поплавки, протечка | Драйверы написаны, нужна проверка на живом аквариуме |
| Реле нагревателя, вентилятора и долива | Драйверы написаны, нужна проверка |
| Помпы и дозаторы Jebao, свет Radion | Только симулятор |
| Несколько аквариумов через облако | В планах |

> **Осторожно с живым рифом.** Не делайте хаб единственной защитой. Оставьте на нагревателе свой термостат, а на доливе свой предохранитель от перелива.

## Запуск на компьютере

Датчики не нужны, хаб работает на симуляторе. Понадобятся Python 3.11+ и Node.js 20+.

```bash
git clone https://github.com/ipkirill/oceaniqhub.git
cd oceaniqhub
./scripts/dev.sh
```

Дашборд откроется на http://127.0.0.1:5173, описание API на http://127.0.0.1:8000/docs.

Новый хаб стартует без приборов. Добавьте их в настройках или возьмите готовый набор до первого запуска: `cp config/devices.example.json config/devices.json`.

Менять настройки можно после входа с паролем. По умолчанию это `admin`, для раздела с имитацией аварий `developer`.

## Запуск на Raspberry Pi

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt -r backend/requirements-pi.txt
(cd frontend && npm ci && npm run build)
cp .env.example .env
```

В `.env` укажите `ENVIRONMENT=pi`, `SENSOR_BACKEND=hardware` и **поменяйте оба пароля**: `AUTH_ADMIN_PASSWORD` и `AUTH_DEVELOPER_PASSWORD`. Затем:

```bash
PYTHONPATH=backend .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Хаб рассчитан на домашнюю сеть. Не открывайте его порт в интернет. Подключение датчиков и номера контактов: [docs/HARDWARE.md](docs/HARDWARE.md).

## Как помочь

- Проверить датчики и реле на настоящей Raspberry Pi и рассказать, что вышло.
- Написать драйвер своей помпы, дозатора или светильника: [docs/EQUIPMENT.md](docs/EQUIPMENT.md), [docs/RADION.md](docs/RADION.md).
- Рассказать об ошибке или идее в [Issues](https://github.com/ipkirill/oceaniqhub/issues).

## Устройство

```
backend/app/   хаб на FastAPI: датчики, логика, MQTT, Telegram
frontend/      дашборд на React
config/        карта контактов, примеры приборов и настроек Home Assistant
docs/          подробности по каждой части, план в ROADMAP.md
```

## In English

OceaniqHub is an open-source reef tank controller for Raspberry Pi: water monitoring, lights, pumps, dosing, auto top-off, leak shutdown, a web dashboard (English and Russian) and Home Assistant over MQTT. It is a work in progress: sensors and relays have drivers that still need testing on real tanks, pumps and lights are simulated for now. Try the [live demo](https://demo.oceaniqhub.ru) or run `./scripts/dev.sh` (Python 3.11+, Node.js 20+); no hardware needed. Docs in `docs/` are in English.

## Лицензия

[MIT](LICENSE).

Jebao, EcoTech, Radion, Home Assistant и Raspberry Pi принадлежат своим владельцам, проект с ними не связан.
