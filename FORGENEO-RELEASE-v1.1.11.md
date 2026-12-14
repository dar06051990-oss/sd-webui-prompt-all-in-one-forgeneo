## Forge Neo — обновление v1.1.11 (14.12.2026)

- Поддержка Legacy и JSON API пресетов Forge Neo: фильтрация LoRA по архитектуре, в том числе для пользовательских названий пресетов.
- Метаданные LoRA в виде словаря или JSON-строки; ошибка одной страницы Extra Networks не прерывает обработку остальных.
- Импорт настроек, истории и избранного из папки с произвольным именем. Поддержка корня старого расширения с вложенной папкой storage сохранена.
- Убраны прежние ограничения размера JSON при локальном импорте, объединении и резервном копировании. Для загружаемых ZIP действуют защитные лимиты: 512 МиБ архив и отдельный JSON, 1 ГиБ суммарно после распаковки; более крупные архивы можно распаковать и импортировать из папки.
- Нативный числовой переключатель лимита истории: 100, 200, 500, 1000, 5000 или 0 (без ограничения). Сохранённые числовые строки нормализуются; существующие записи не обрезаются при смене настройки.
- Сохранены оба режима переноса, резервные копии, прежний интерфейс промптов и переводчик. Данные пользователя не входят в обновление.

---

## Forge Neo release v1.1.11 (2026-12-14)

- Support legacy and JSON preset APIs: filter Prompt AIO LoRAs by architecture, including custom preset names.
- Read LoRA metadata as dictionaries or JSON strings; isolate errors on individual Extra Networks pages.
- Import settings, history and favorites from a folder with any name; selecting an old extension root containing storage still works.
- Remove previous JSON size caps for local folder import, merge and backup. Uploaded ZIPs retain safety limits: 512 MiB per archive and per JSON, 1 GiB total uncompressed. Larger archives can be extracted and imported as folders.
- Native numeric history limit selector: 100, 200, 500, 1000, 5000 or 0 (unlimited). Normalize previously saved numeric strings without truncating existing history when the setting changes.
- Preserve both transfer modes, backups, the prompt editor, translation and dependencies. User storage is not included in the update.

