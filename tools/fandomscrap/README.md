# fandomscrap

[buffy-only]

Собирает факты со страниц Fandom через MediaWiki API в Markdown, HTML, wikitext и JSON для карточек.

Предупреждение: скрипт не до конца протестирован. Проверен на Канне, Тору и Эльме. На Naruto Uzumaki старый инфобокс и раздел `Background` не подхватываются. Результат перед использованием проверяйте вручную. Сырые файлы остаются полными.

Использование:

```bash
python3 tools/fandomscrap/fandomscrap.py --wiki https://kobayashi-san.fandom.com/ru --title "Канна Камуи" --out-dir <dir>
```