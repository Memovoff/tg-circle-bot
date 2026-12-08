# tg-circle-bot

Телеграм-бот, который делает **видеокружки** (видеосообщения) из обычных видео.

Аналог `@tgcRobot` по части кружков, но свой: работает на твоей машине или дешёвом
VPS, никаких сторонних сервисов — только Telegram Bot API и ffmpeg.

## Что умеет

- 🎥 Принимает видео, GIF и видео-файлы, отдаёт аккуратный кружок **640×640**.
- 🏆 Качество: CRF 18 и исходный FPS (до 60) — без лишнего «шакаления».
- ✂️ Видео длиннее 60 секунд обрезает до первых 60 (лимит Telegram).
- 🖼️ Кадр масштабируется и обрезается по центру — без растягивания.
- 🔊 Звук сохраняется (если он есть в исходнике).
- 📎 Работает и ответом: `/circle` на любое видео.
- 🚦 Ограничивает количество одновременных конвертаций, чтобы не положить VPS.

## Быстрый старт

### 1. Токен бота

1. В Telegram: `@BotFather` → `/newbot` → имя и username.
2. Скопируй токен вида `123456789:AAE...`.

### 2. ffmpeg

Нужен `ffmpeg` (и `ffprobe`) в PATH — на нём держится вся обработка видео.

- **Windows:** `winget install Gyan.FFmpeg` (после установки перезапусти терминал)
- **Ubuntu/Debian:** `sudo apt update && sudo apt install -y ffmpeg`
- **macOS:** `brew install ffmpeg`

Проверка: `ffmpeg -version` и `ffprobe -version` должны работать.

### 3. Запуск

```bash
cd tg-circle-bot
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

Создай `.env` из шаблона и вставь токен:

```bash
# Windows
copy .env.example .env
# Linux/macOS
cp .env.example .env
```

```env
BOT_TOKEN=123456789:AAE...
```

Проверь, что ffmpeg и конвертация работают:

```bash
python smoke_test.py
```

Запуск бота:

```bash
python -m bot.main
```

В Telegram напиши боту `/start`.

## Деплой через панель хостинга (Git URL)

Панели с полями «Bot Token / Git URL / Ветка» собирают бота из репозитория.
Порядок:

1. Залей код в GitHub (можно приватный репозиторий):

   ```bash
   cd tg-circle-bot
   git init -b main
   git add .
   git commit -m "tg circle bot"
   git remote add origin https://github.com/USER/tg-circle-bot.git
   git push -u origin main
   ```

   `.env` в `.gitignore` — токен в репозиторий не попадёт.

2. Заполни форму:

   | Поле | Что указать |
   |---|---|
   | Bot Token | токен от `@BotFather` (панель обычно сама сделает из него `BOT_TOKEN`) |
   | Локация | Нидерланды / Европа — в РФ доступ к `api.telegram.org` может блокироваться |
   | Переменные окружения | `BOT_TOKEN` (если не подставился сам), при слабом сервере `MAX_JOBS=1` |
   | Git URL репозитория | `https://github.com/USER/tg-circle-bot.git` |
   | Ветка | `main` |
   | Дополнительные настройки | сборка по **Dockerfile** — тогда ffmpeg установится автоматически |

3. После деплоя в логах должно появиться `Run polling for bot @...`. Если вместо
   этого ошибки сети — сервер не видит Telegram, меняй локацию или прокси.

Если панель не умеет Dockerfile, бот всё равно запустится: при отсутствии
системного ffmpeg он возьмёт статический бинарник из пакета `imageio-ffmpeg`.

## Настройки (.env)

| Переменная | По умолчанию | Что делает |
|---|---|---|
| `BOT_TOKEN` | — | токен от `@BotFather`, обязателен |
| `MAX_NOTE_SECONDS` | `60` | максимальная длина кружка (лимит Telegram — 60) |
| `NOTE_SIZE` | `640` | сторона кружка в пикселях, максимум 640 |
| `NOTE_CRF` | `18` | качество: меньше — лучше и тяжелее (14–30) |
| `NOTE_PRESET` | `medium` | скорость кодирования ffmpeg |
| `NOTE_MAX_FPS` | `60` | выше этого FPS не поднимать; 0 — как в исходнике |
| `MAX_INPUT_MB` | `20` | лимит входящего файла (лимит Bot API) |
| `MAX_JOBS` | `2` | сколько видео конвертировать одновременно |
| `FFMPEG_BIN` / `FFPROBE_BIN` | `ffmpeg` / `ffprobe` | пути, если не в PATH |
| `TEMP_DIR` | системный temp | куда складывать временные файлы |
| `TG_PROXY` | — | прокси для Telegram: `socks5://127.0.0.1:1080` или `http://127.0.0.1:8080` |

## Как это устроено

```
bot/
  main.py            # запуск, команды, DI
  config.py          # чтение .env
  handlers/
    common.py        # /start, /help, меню
    video.py         # приём видео и отправка кружка
  services/
    video.py         # ffmpeg: квадрат 640×640, обрезка, кодирование
smoke_test.py        # проверка ffmpeg без запуска бота
```

Кружок делается примерно так:

```bash
ffmpeg -i input.mp4 -t 60 \
  -vf "scale=640:640:force_original_aspect_ratio=increase,crop=640:640,setsar=1" \
  -c:v libx264 -preset medium -crf 18 -profile:v main -pix_fmt yuv420p \
  -c:a aac -b:a 128k -movflags +faststart note.mp4
```

Кадр масштабируется так, чтобы короткая сторона стала 640, и обрезается по центру
до квадрата. Звук сохраняется, если он есть. FPS не трогается, если он не выше 60.

> Telegram всё равно пережимает видеокружки на своей стороне, но чем лучше исходник
> (640×640, CRF 18), тем меньше артефактов после этого пережатия. Больше 640
> Telegram не принимает — это максимум для кружков.

Если хочется ещё выше качество (и не жалко времени/трафика), в `.env`:

```env
NOTE_CRF=16
NOTE_PRESET=slow
```

## Деплой на дешёвый VPS

Подойдёт любой VPS за ~3–5 €/мес (1 vCPU, 1 ГБ RAM): Hetzner CX22, Aeza,
Timeweb Cloud, Vultr и т.п.

### Вариант 1: Docker (рекомендую)

```bash
# на сервере
apt update && apt install -y docker.io docker-compose-v2 git
git clone <твой-репозиторий> tg-circle-bot   # или загрузи папку через scp
cd tg-circle-bot
cp .env.example .env
nano .env            # вставь BOT_TOKEN
docker compose up -d --build
docker compose logs -f
```

Обновление после правок: `docker compose up -d --build`.

### Вариант 2: без Docker (systemd)

```bash
apt update && apt install -y python3-venv ffmpeg
cd /opt && git clone <твой-репозиторий> tg-circle-bot
cd tg-circle-bot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env && nano .env
```

`/etc/systemd/system/tg-circle-bot.service`:

```ini
[Unit]
Description=tg-circle-bot
After=network.target

[Service]
WorkingDirectory=/opt/tg-circle-bot
ExecStart=/opt/tg-circle-bot/.venv/bin/python -m bot.main
Restart=always
RestartSec=3
User=www-data

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now tg-circle-bot
journalctl -u tg-circle-bot -f
```

## Ограничения Telegram, о которых стоит знать

- **Скачивание файлов ботом — до 20 МБ.** Это лимит облачного Bot API, обойти его
  в коде нельзя. Варианты: присылать короткие видео или поднять
  [локальный Bot API server](https://github.com/tdlib/telegram-bot-api) (тогда
  лимит вырастает до 2 ГБ).
- **Кружок — максимум 60 секунд** и должен быть квадратным. Бот обрезает длинное
  видео и всегда отдаёт 640×640.
- Отправка ботом — до 50 МБ, но 60-секундный кружок весит 1–3 МБ.

## Частые проблемы

| Симптом | Причина / решение |
|---|---|
| `BOT_TOKEN не задан` | нет `.env` или пустой токен |
| `ffmpeg не найден` | не установлен или не в PATH; задай `FFMPEG_BIN`/`FFPROBE_BIN` |
| «Не смог скачать файл» | видео больше 20 МБ |
| Бот молчит | проверь логи; токен мог быть отозван в BotFather |
| Долго обрабатывает видео | 1 vCPU на VPS — нормально; уменьши `MAX_JOBS` до 1 |
| `api.telegram.org` недоступен | сеть блокирует Telegram: включи VPN и укажи его локальный прокси в `TG_PROXY`, или запускай бота на VPS |
| `Telegram не принял кружок` | битый/экзотический кодек в исходнике; попробуй пересохранить в MP4 (H.264) |

## Лицензия и честные предупреждения

Музыку и чужое видео конвертируй с учётом авторских прав.
