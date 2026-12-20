# sfw-cards

Карточки персонажей (SFW) в формате **urv-char v2** (JSON). Это только карточки: лор, характер, речь.
В этих карточках `{{user}}` — просто пользователь, без имён и титулов.

## Каталог

- **Живая страница:** https://roflsockie.github.io/sfw-cards/ — поиск по имени и описанию, фильтр по категориям.
- **Исходник каталога:** [index.html](index.html) — новая карточка добавляется одним объектом в массив `SFW_CARDS`.

## Форки

Переводы иностранных SFW-карточек (chub.ai): [каталог форков](https://roflsockie.github.io/sfw-cards/forks/).
Форки хранят исходный текст и только переводятся; у карточек заполнено напоминание.

### Как открыть каталог

GitHub Pages, ветка `main`, папка `/` (корень):

1. Открой репозиторий → **Settings** → **Pages**.
2. В **Source** выбери **Deploy from a branch**.
3. Branch: `main`, папка: `/ (root)` → **Save**.
4. Через минуту страница будет на https://roflsockie.github.io/sfw-cards/.

## Структура

```
sfw-cards/
  index.html          — каталог для GitHub Pages
  README.md           — эта страница
  AGENTS.md           — правила исполнителя
  docs/
    SBORKA-KARTY.md   — главный документ сборки карточки
    ISTOCHNIKI.md     — рабочие сайты-источники по франшизам
  tools/              — assemble.py, check_cards.py, check_quality.py, sync_index.py, make_blank.py
  cards/              — сами карточки (.json, формат urv-char v2)
    .gitkeep          — держит пустую папку в репозитории
```

## Как добавить карточку

Полный порядок — в [docs/SBORKA-KARTY.md](docs/SBORKA-KARTY.md). Источники — в [docs/ISTOCHNIKI.md](docs/ISTOCHNIKI.md).

1. Получи от Ogi ссылку на аватар.
2. `python3 tools/make_blank.py <Имя> --avatar <url>` — создаст `cards/<Имя>_Profile.json`.
3. Добавь объект в массив `SFW_CARDS` в `index.html` (`name`, `nameEn`, `category`, `tags`, `file`, `avatar`).
4. Собирай карточку по шагам из `docs/SBORKA-KARTY.md` через `tools/assemble.py`.
5. После каждого шага: `python3 tools/check_cards.py` и `python3 tools/check_quality.py cards/<Имя>_Profile.json`.
6. Шаг каталога: `python3 tools/sync_index.py`.

### Категории

`All`, `Anime`, `Video Game`, `Manga`. Порядок кнопок: `All`, `Anime`, `Video Game`, `Manga`.
Категория карточки хранится в поле `category` у объекта в `SFW_CARDS` и равна ровно одному из: `Anime`, `Video Game`, `Manga`.

### Откуда берётся описание

Каталог читает JSON карточки и берёт её поле `description`.
Если `description` пустое или содержит HTML/CSS, каталог берёт раздел `Overview` внутри
`systemPrompt` и оставляет первые два целых предложения.

## Формат в напоминании

Строка формата живёт **только** в `reminderMessage` (напоминание / стикер):

Формат: *действия* курсивом, речь — через тире «...». Мысль — всегда одной строкой: ```он смотрит, пусть смотрит``` — бэктики вплотную к тексту, переносов внутри нет. Каомодзи — на новой строке.

В `systemPrompt` этой строки быть не должно: правила задвоятся. Подробнее — [docs/SBORKA-KARTY.md](docs/SBORKA-KARTY.md).

## Карточки

| Персонаж | Файл | Импорт |
|---|---|---|
| Руше Лувис | Roushe_Luvis_Profile.json | готовая |

Список обновляется по мере появления карточек.
