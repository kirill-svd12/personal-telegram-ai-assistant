# Развёртывание без VM: GitHub Actions + Cloudflare D1 и Workers AI

Этот вариант запускает Telethon через ваш Telegram-аккаунт каждые полчаса в GitHub Actions. Сообщения и состояние хранятся в Cloudflare D1; запросы ИИ идут в Cloudflare Workers AI. Бот нужен только для управления в приватной группе. Добавлять бота в читаемые каналы и группы не требуется.

## Ограничения схемы

- GitHub Actions может задержать или пропустить запуск по расписанию. Сводка после 22:00 Москвы и напоминания могут приходить позже.
- Исходники в публичном репозитории видны всем. Секреты находятся в GitHub Actions Secrets, данные — в D1. Не публикуйте `.env`, `telegram.session` и `telegram.string-session`.
- Следите за лимитами D1/Workers AI. D1 Free ограничена 10 базами, 500 МБ на базу, 5 млн прочитанных и 100 тыс. записанных строк в сутки. Когда лимит будет исчерпан, запросы прекратятся.
- Платформа не подключена к реальным аккаунтам в этой поставке. Для запуска требуются ваши учётные записи и собственноручная авторизация Telegram.

## 1. Telegram

1. На [my.telegram.org/apps](https://my.telegram.org/apps) получите `TG_API_ID` и `TG_API_HASH`.
2. Создайте бота через `@BotFather`. Отключите его privacy mode, чтобы он получал обычный текст в приватной управляющей группе.
3. Создайте приватную управляющую группу, добавьте бота и определите числовые `CONTROL_CHAT_ID` и `OWNER_USER_ID`.
4. Локально установите Python 3.12, выполните `pip install -r requirements.txt`, заполните `.env` по `.env.example` и запустите `python login.py`. Если код подтверждения не приходит, выполните `pip install "qrcode[pil]"` и `python login_qr.py`, затем отсканируйте QR-код в мобильном Telegram нужного аккаунта через «Настройки → Устройства → Подключить устройство». Код и пароль 2FA вводятся только локально. Файл `telegram.string-session` даёт полный доступ к сессии; храните его как пароль.

## 2. Cloudflare

1. Создана отдельная D1 база `personal-telegram-assistant` с UUID `96883594-0c91-4eba-bb73-7723edba7c4c`.
2. Worker `personal-telegram-assistant-api` уже развёрнут по адресу `https://personal-telegram-assistant-api.kirillsvedesev.workers.dev`. К нему привязаны D1 база (`DB`) и Workers AI (`AI`). Конфигурация для Wrangler находится в `worker/wrangler.toml`.
3. Создайте для Worker секрет `GATEWAY_SECRET` — случайную строку не короче 32 байт. Ту же строку сохраните в GitHub Actions Secret `CF_GATEWAY_SECRET`. URL Worker сохраните в `CF_GATEWAY_URL`.
4. Проверьте доступность выбранных моделей и лимиты бесплатного плана.

Доступ GitHub Actions к другим базам Cloudflare не требуется. Worker привязан только к базе ассистента. См. [лимиты D1](https://developers.cloudflare.com/d1/platform/limits/) и [AI bindings](https://developers.cloudflare.com/workers-ai/configuration/bindings/).

## 3. GitHub

1. Публичный репозиторий `kirill-svd12/personal-telegram-ai-assistant` уже создан. Проверьте, что `.env`, `*.session`, `*.string-session` и `*.sqlite3` не попали в коммит.
2. В настройках репозитория откройте **Settings → Secrets and variables → Actions → New repository secret**. Создайте секреты: `TG_API_ID`, `TG_API_HASH`, `TG_STRING_SESSION` (содержимое локального файла), `TG_BOT_TOKEN`, `CONTROL_CHAT_ID`, `OWNER_USER_ID`, `CF_GATEWAY_URL`, `CF_GATEWAY_SECRET`.
3. Вкладка **Actions → Telegram Assistant → Run workflow** запускает первую проверку. Посмотрите результат и журнал без вывода секретов. Затем в управляющей группе проверьте `/menu`, `/status` и тестовое напоминание.
4. Workflow срабатывает в `:07` и `:37` каждого часа UTC и дополнительно в `19:00 UTC` (22:00 Москвы). Реальное время запуска зависит от GitHub. Пропущенные сообщения Telethon догружает по сохранённому ID источника.

Источники добавляются командой `/addsource ID | название | сведения о разрешении` после проверки доступа и оснований для их обработки. Личные чаты программно исключены.

## Восстановление и отзыв доступа

Для резервной копии используйте экспорт или Time Travel D1. При отзыве Telegram-сессии удалите `TG_STRING_SESSION` из GitHub Secrets и завершите сессию в Telegram «Устройства». При компрометации токенов отзовите их в Telegram/Cloudflare и замените GitHub Secrets. Для полного удаления удалите репозиторий, D1 базу, Secrets и локальные файлы сессии.
