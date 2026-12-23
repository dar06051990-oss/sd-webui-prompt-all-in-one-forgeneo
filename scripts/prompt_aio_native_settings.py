"""Prompt All-in-One settings in Forge's built-in Settings tab.

The extension's existing JSON storage is still the persisted source of truth
and compatible with its portable settings. Forge's opts mirror these values;
credentials and complex editors are deliberately not copied to config.json.
"""
from modules import script_callbacks, shared
from modules.options import OptionInfo, OptionHTML
from scripts.physton_prompt.storage import Storage

SECTION = ("prompt_aio_settings", "Prompt All-in-One")
CATEGORY = "ui"
PREFIX = "prompt_aio_"

FORMAT_OPTIONS = (
    ("autoRemoveSpace", True, "Удалять пробелы после запятых", "Remove spaces after commas"),
    ("autoRemoveLastComma", False, "Удалять последнюю запятую", "Remove trailing comma"),
    ("autoKeepWeightZero", False, "Сохранять вес 0", "Keep zero weight"),
    ("autoBreakBeforeWrap", False, "Перенос строки перед BREAK", "Add line break before BREAK"),
    ("autoBreakAfterWrap", False, "Перенос строки после BREAK", "Add line break after BREAK"),
    ("autoRemoveLoraBeforeComma", False, "Убирать запятую перед LoRA", "Remove comma before LoRA"),
    ("autoRemoveLoraAfterComma", False, "Убирать запятую после LoRA", "Remove comma after LoRA"),
    ("useNovelAiWeightSymbol", False, "Использовать синтаксис весов NovelAI", "Use NovelAI weight syntax"),
    ("autoRemoveBeforeLineComma", False, "Убирать запятую перед новой строкой", "Remove comma before line break"),
)


def current_value(key, default):
    value = Storage.get(key)
    return value if type(value) is type(default) else default


def register_settings():
    opts = shared.opts
    lang = Storage.get("languageCode")
    if not isinstance(lang, str):
        lang = None
    ru = lang == "ru_RU"

    def tr(russian, english):
        return russian if ru else english

    def heading(key, russian, english, extra=""):
        opts.add_option(PREFIX + "_heading_" + key, OptionHTML(
            "<h3>" + tr(russian, english) + "</h3>" + extra
        ))
        opts.data_labels[PREFIX + "_heading_" + key].section = SECTION
        opts.data_labels[PREFIX + "_heading_" + key].category_id = CATEGORY

    def option(key, default, russian, english):
        name = PREFIX + key

        def changed():
            value = getattr(opts, name)
            Storage.set(key, value)
        info = OptionInfo(default, tr(russian, english), onchange=changed, section=SECTION, category_id=CATEGORY)
        opts.add_option(name, info)
        # Import the previous value (including False) rather than replacing it
        # with Forge's defaults or an older mirror from config.json.
        opts.data[name] = current_value(key, default)

    def actions(key, buttons):
        markup = '<div class="prompt-aio-native-actions" style="display:flex;flex-wrap:wrap;gap:8px">'
        for action, russian, english in buttons:
            markup += ('<button type="button" class="lg secondary" data-prompt-aio-action="'
                       + action + '" style="padding:6px 12px;border:1px solid var(--border-color-primary);border-radius:8px">'
                       + tr(russian, english) + '</button>')
        markup += '</div>'
        name = PREFIX + "_actions_" + key
        info = OptionHTML(markup)
        info.section = SECTION
        info.category_id = CATEGORY
        opts.add_option(name, info)

    heading("interface", "Интерфейс", "Interface")
    option("showExtraNetworksTab", True, "Показывать раздел Extra Networks", "Show Extra Networks tab")
    option("enableTooltip", True, "Показывать всплывающие подсказки", "Enable tooltips")
    actions("interface", (
        ("language", "Язык расширения", "Extension language"),
        ("switchTheme", "Светлая / тёмная тема Forge", "Forge light / dark theme"),
    ))

    heading("translation", "Перевод", "Translation")
    actions("translation", (("translator", "Выбор переводчика, ключи API и словари", "Translator, API keys and dictionaries"),))

    heading("format", "Форматирование промпта", "Prompt formatting")
    for args in FORMAT_OPTIONS:
        option(*args)

    heading("startup", "Промпты при запуске", "Prompts on startup",
            '<p>' + tr("Сохраняются сразу. Можно выбрать последний ввод или запись из избранного.",
                       "Saved immediately. Choose the last input or a favorite.") + '</p>'
            '<div id="prompt-aio-native-startup"></div>')

    heading("advanced", "Дополнительные", "Advanced")
    actions("advanced", (
        ("blacklist", "Чёрный список", "Blacklist"),
        ("hotkey", "Действия мыши", "Mouse actions"),
        ("about", "О расширении", "About"),
    ))


script_callbacks.on_ui_settings(register_settings)
