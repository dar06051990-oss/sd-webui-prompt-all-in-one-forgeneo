## Forge Neo — обновление v1.1.13 (23.12.2026)

- Переработаны переводчики: Google (web) использует одну повторно используемую сессию и пакетные POST-запросы; при 403/429 выдерживается пауза. Дополнительно доступны Yandex (экспериментальный), MyMemory, DeepL API Free (бесплатный ключ) и локальный mBART50. Устаревшие платные сервисы отключены.
- Автоматический перевод только при добавлении нового ключевого слова через маленькое поле. Перевод остальных тегов и промптов запускается вручную; веса и служебный синтаксис сохраняются.
- «Позитив» и «Негатив»; единый регулятор веса с шагом 0,1 вместо дублирующих кнопок скобок.
- Все общие настройки в одном штатном разделе **Settings → User Interface → Prompt All-in-One**. Шестерёнка открывает этот раздел, палитра — отдельную панель оформления с понятными подписями и изменениями в реальном времени.
- Читаемые теги, адаптация к цветам Forge, перенос длинных названий и переводов внутри панели.
- Extra Networks можно отключить в настройках; поддерживаются видеопревью MP4/WebM и понятные статусы недоступных превью.
- История пополняется при запуске генерации, а не при редактировании. Кнопка сохранения добавляет текущие промпты в избранное и список сохранённых промптов без дубликатов. Сохранены поиск, переименование, копирование и применение.
- Существующие настройки, история, избранное и импорт/экспорт сохранены; пользовательские файлы storage не входят в обновление.

Онлайн-переводчики зависят от внешних сервисов: Google/Yandex не являются официальными бесплатными API. Поддержка видео зависит от доступного файла и кодека браузера.

## Forge Neo release v1.1.13 (2026-12-23)

- Updated translation providers: Google (web) uses a persistent session and batched POST requests, with cooldowns on HTTP 403/429. Yandex (experimental), MyMemory, DeepL API Free (free key required) and local mBART50 remain available. Legacy paid providers are disabled.
- Automatic translation is limited to newly entered keywords in the small input. Other prompts/tags are translated manually; attention weights and special syntax are preserved.
- Simplified weight controls (0.1 step); Russian Positive/Negative labels.
- One native **Settings → User Interface → Prompt All-in-One** section. Gear opens settings; palette opens an independent, live appearance panel with clearer labels and help.
- Readable tag catalog, Forge theme-aware tag colors and wrapping of long tags and translations.
- Optional Extra Networks section; MP4/WebM previews and explicit missing/failed preview states.
- Generation-only history and quick save of current positive/negative prompts to favorites and Saved prompts without duplicates. Search, rename, copy and apply saved prompts.
- Existing settings, history, favorites and import/export are preserved. User storage is not included in the update.

Online translation services can rate-limit requests. Google/Yandex web interfaces are not official free APIs. Video support depends on the available preview and browser codecs.
