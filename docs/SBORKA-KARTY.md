# Как собирать карточку SFW

Главный документ репозитория. По нему карточка собирается с нуля.

## 1. Суть механизма

Карточку собирают двое, и роли не смешиваются:

- **Сборщик** — облачная помощница Баффи (Freebuff, режим-ассистент). Она выходит в интернет своим браузером, открывает страницы-источники, читает их, переводит факты и сама пишет весь текст карточки. Затем собирает JSON-файл `sources-<имя>.json` и отдаёт его исполнителю. Баффи не запускает скрипты и не коммитит.
- **Исполнитель** — кодовый агент в Freebuff Code (чат проекта `sfw-cards`). Он не ходит в сеть, не читает лор и не придумывает ни одного слова. Он кладёт присланный JSON, запускает `tools/assemble.py`, проверяет вывод `check_cards.py` и `check_quality.py`, коммитит только нужные файлы и пушит в `main`.

Почему так: агент, который сам ищет лор и пишет текст, делает шаблонные карточки и кучу ошибок. Сборщик работает с источниками и пишет живой текст под конкретного персонажа, агент только аккуратно вставляет готовое и проверяет.

## 2. Источники

Сначала прочитать `docs/ISTOCHNIKI.md`. Фиксированной игры нет: для каждой карточки сначала определяют франшизу персонажа, затем открывают нужную вики/фандом в реальном браузере.

Открывать только своим браузером: `preview_open` (mode browser) → `preview_snapshot`. Запасной вариант — `read_url` с `live: true`. `web_search` и `curl` для чтения страниц не годятся: сайты отдают 403 / «Just a moment» — это блокировка, а не «сайта нет».

Правила работы с источниками:

1. Один вопрос — одна страница. Открывать только тот раздел, что нужен для поля.
2. Каждый факт — с URL и короткой цитатой. Нет факта — писать `не указан`, не выдумывать.
3. Проверить, что страница принадлежит нужному персонажу (имя, франшиза, внешность).
4. Расхождение источников записывать в отчёт по карточке.
5. Иконки и фото с сайтов не тянуть. Аватар — только ссылка от Ogi.
6. Если нужного сайта нет в `docs/ISTOCHNIKI.md` — добавить его туда с URL и тем, что с него взято.

## 3. Что из фактов куда идёт

| Поле карточки | Откуда | Объём и правила |
|---|---|---|
| `description` | источник (перевод) | 400–500 знаков |
| `firstMessage` | сцены с пользователем, реплики, counselling | 5 разных сцен, всего 1400–1800 знаков |
| `systemPrompt` | характер, реакции, реплики | 2400–3200 знаков, только характер и реакции, без правил формата |
| `lorebook` | характер, память, отношения, сцены | 3–5 записей, у каждой `name`, `keys`, `content`; не повторять описание дословно (60 знаков подряд), не стат-дамп |
| `profile.age/gender/appearance/personality/background/scenario/systemNote` | источник | нет данных — `не указан` |
| `userOverride.description` | лор | кто такой пользователь для этого персонажа |
| `tags` | эталон | `["TAVERN", "ROOT", "Multiple Greetings"]` |
| `index.html` | карточка | только через `tools/sync_index.py` |
| `id`, `name`, `avatar`, `reminderMessage` | не трогать | берутся при создании карточки |

Формат текста:

- Русский язык. Латиница только имя в скобках при первом упоминании и URL; в лоре латиницы нет.
- Пользователь везде — `{{user}}`, никогда не «Капитан».
- Речь: `*действие*` курсивом, реплика через тире «— …».
- Мысль — всегда одной строкой в бэктиках вплотную к тексту: ```` ```мысль``` ````; переносов внутри нет; внутри мысли не должно быть бэктиков.
- Каомодзи — на новой строке, в каждом приветствии своя.
- Никаких шаблонных фраз, стат-дампа, названий карт и цифр в тексте ролей.
- Персонаж не говорит о себе как об игровом персонаже.
- В `systemPrompt` не дублировать правило формата: оно живёт только в `reminderMessage`.

`userOverride`:

- `userOverride.description` описывает, кого играет пользователь. Обычно — обычное описание пользователя. Для парных карточек может быть конкретный персонаж (пример: Руше — Эльма).
- `userOverride.name` может быть пустым.

## 4. Файл `sources-<имя>.json`

Сборщик пишет его в облаке и присылает исполнителю вложением. Ключи только из схемы (лишние отвергаются):

```json
{
  "description": "400–500 знаков",
  "firstMessage": ["сцена 1", "сцена 2", "сцена 3", "сцена 4", "сцена 5"],
  "systemPrompt": "2400–3200 знаков",
  "profile": {"name": "", "age": "", "gender": "", "appearance": "", "personality": "", "background": "", "scenario": "", "systemNote": ""},
  "lorebook": [{"name": "название", "keys": ["ключ"], "content": "текст", "priority": 10, "constant": true}],
  "userOverride": {"name": "", "description": ""},
  "tags": ["TAVERN", "ROOT", "Multiple Greetings"],
  "systemNoteDesc": ""
}
```

Допустимо прислать не все ключи сразу, а частями — по одному шагу за раз. Один шаг — один ключ (или группа `description`+`profile`+`userOverride`+`tags`).

## 5. Порядок сборки (по шагам)

Перед началом: аватар URL от Ogi. Затем `python3 tools/make_blank.py <Имя> --avatar <url>` и строка в `index.html` (массив `SFW_CARDS`).

Шаги (каждый — отдельное сообщение исполнителю, один коммит, пуш в `main`):

1. **Описание, профиль, теги.** Приложить `sources-<имя>.json` с `description`, `profile`, `userOverride`, `tags`. Исполнитель: сохранить временный файл в корне репо → `python3 tools/assemble.py <Имя> sources-<имя>.json` → `python3 tools/check_cards.py` → `python3 tools/check_quality.py cards/<Имя>_Profile.json` → удалить временный файл → закоммитить только `cards/<Имя>_Profile.json` → пуш. В отчёте: вывод команд, sha, остаточные ошибки качества.
2. **Приветствия.** `sources-<имя>-fm.json` с `firstMessage` (5 сцен). Те же команды и коммит.
3. **systemPrompt.** `sources-<имя>-sp.json` с `systemPrompt`. Те же команды и коммит.
4. **Лорбук.** `sources-<имя>-lb.json` с `lorebook`. Те же команды и коммит. После этого `check_quality` должен быть PASS.
5. **Каталог.** `python3 tools/sync_index.py` → `git diff --stat` → `python3 tools/check_cards.py` → `python3 tools/check_quality.py cards/<Имя>_Profile.json` → `python3 tools/check_quality.py` (все карточки) → коммит только `index.html` (и то, что запишет сам скрипт) → пуш.
6. **Проверка Ogi.** Сказать Ogi: карточка в каталоге, можно скачивать и открывать. Тестирует Ogi, не сборщик и не исполнитель. После его отзыва — правки или закрытие.

Правила для каждого шага:

- Одна карточка за прогон, никаких пачек.
- Меняются только поля из текущего шага; остальные не трогаются.
- `assemble.py` не имеет права менять `id`, `name`, `avatar`, `reminderMessage`, `lastModified` и дополнительные SFW-поля.
- Временный `sources-*.json` в коммит не попадает.
- Сообщения коммитов на английском.

## 6. Шаблон задания исполнителю (английский)

```
Repo: Roflsockie/sfw-cards, branch main. Part N of the card <Name> work per docs/SBORKA-KARTY.md. The text is attached in sources-<name>.json; do not write or invent any text, no network.
1. Save the attachment as sources-<name>.json at repo root (temporary, do NOT commit).
2. python3 tools/assemble.py <Name> sources-<name>.json
3. python3 tools/check_cards.py
4. python3 tools/check_quality.py cards/<Name>_Profile.json
5. rm sources-<name>.json && git status --short
Rules: only the fields from the attachment change; do not touch other fields, id, name, avatar, reminderMessage, other cards, index.html, docs. Commit only cards/<Name>_Profile.json, English message like "<Name>: ...", push to main. Paste full output of commands 2–4 and report commit sha, added keys, remaining check_quality failures.
```

Для последнего шага — отдельный текст: `sync_index.py`, `check_cards.py`, `check_quality.py`, коммит только `index.html`.

## 7. Запреты

- Исполнителю: не трогать сеть; не писать текст; не менять структуру v2, id, name, avatar, reminderMessage, другие карточки и `index.html` вручную; не батчить; не переписывать файл целиком; без вывода проверок не отчитываться.
- Сборщику: не брать факты без URL; не оставлять латиницу вне имени/URL; не повторять описание в лорбуке; не тащить картинки с сайтов; не использовать слово «Капитан».
- Никаких «готово» без проверки.

## 8. Приёмка

- `check_cards.py`: `ALL CHECKS PASSED`, exit 0.
- `check_quality.py cards/<Имя>_Profile.json`: `PASS` с метриками (desc, fm, sp, lb).
- `check_quality.py` по всем карточкам: новая карточка PASS, остальные не хуже, чем были.
- `sync_index.py --check`: 0 различий.
- В каталоге (`index.html`) у карточки обновлены `name` и `avatar`; живая страница — `https://roflsockie.github.io/sfw-cards/`.
- Карточка скачивается и открывается у Ogi. Его отзыв — финальная приёмка.
