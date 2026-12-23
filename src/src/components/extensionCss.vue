<template>
    <Teleport to="body">
    <aside v-if="isOpen" class="prompt-aio-appearance-panel" :style="{...panelStyle, ...panelTone}"
           :aria-label="tr('Оформление', 'Appearance')">
        <div :style="headerStyle">
            <strong>{{ tr('Оформление', 'Appearance') }}</strong>
            <button type="button" :style="closeStyle" :title="tr('Закрыть', 'Close')"
                    :aria-label="tr('Закрыть', 'Close')" @click="close">×</button>
        </div>
        <div :style="{...bodyStyle, scrollbarColor: theme === 'light' ? '#8996a9 #eef1f6' : '#53647b #192230'}">
            <div v-if="loading">{{ tr('Загрузка…', 'Loading…') }}</div>
            <div v-else-if="!appearanceGroups.length">{{ tr('Нет доступных вариантов оформления', 'No appearance options available') }}</div>
            <section v-for="group in appearanceGroups" :key="group.key" :style="groupStyle">
                <div :style="groupTitleStyle">{{ group.title }}</div>
                <label v-for="item in group.items" :key="item.id" :style="rowStyle" :title="item.help || item.label">
                    <input type="checkbox" :checked="item.selected" :disabled="item.saving"
                           :style="{margin: '0', flexShrink: 0, width: '15px', height: '15px', accentColor: '#259de7', cursor: 'pointer'}" @change="onChangeSelect(item.id, $event.target.checked)">
                    <span>{{ item.label }}</span>
                    <span v-if="item.help" :title="item.help" :aria-label="item.help" style="margin-left:auto;opacity:.65;font-size:11px">ⓘ</span>
                </label>
            </section>
        </div>
    </aside>
    </Teleport>
</template>
<script>
import LanguageMixin from "@/mixins/languageMixin";
import common from "@/utils/common";

export default {
    name: 'ExtensionCss',
    mixins: [LanguageMixin],
    props: {theme: {type: String, default: 'dark'}},
    data() {
        return {
            isOpen: false, list: [], loading: false, loaded: false,
            panelStyle: {
                position: 'fixed', top: 'max(100px, 12vh)', right: '16px',
                width: 'min(370px, calc(100vw - 32px))', maxHeight: '75vh',
                display: 'flex', flexDirection: 'column', zIndex: '2147483000', isolation: 'isolate',
                border: '1px solid',
                borderRadius: '9px', boxShadow: '0 6px 24px #0005',
                fontSize: '13px', overflow: 'hidden', pointerEvents: 'auto'
            },
            headerStyle: {display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '9px 13px', borderBottom: '1px solid var(--border-color-primary, #424a5a)'},
            closeStyle: {fontSize: '22px', lineHeight: '24px', width: '28px', cursor: 'pointer', border: 'none', background: 'transparent', color: 'inherit'},
            bodyStyle: {overflowY: 'auto', scrollbarWidth: 'thin', padding: '4px 12px 12px', minHeight: 0},
            groupStyle: {padding: '3px 0 7px'},
            groupTitleStyle: {fontWeight: '600', padding: '8px 0 5px', borderBottom: '1px solid var(--border-color-primary, #424a5a)'},
            rowStyle: {display: 'flex', alignItems: 'center', gap: '9px', cursor: 'pointer', padding: '6px 1px', lineHeight: '1.35'}
        }
    },
    computed: {
        panelTone() {
            return this.theme === 'light'
                ? {background: '#f5f7fb', color: '#182234', borderColor: '#b8c2d0', colorScheme: 'light'}
                : {background: '#18212e', color: '#edf2fa', borderColor: '#445167', colorScheme: 'dark'}
        },
        appearanceGroups() {
            const categories = [
                ['themes', 'Темы', 'Themes'],
                ['tags', 'Теги', 'Tags'],
                ['input', 'Поле ввода', 'Input field'],
                ['groups', 'Группы тегов', 'Tag groups'],
                ['other', 'Дополнительно', 'Other']
            ]
            // Known bundled CSS extensions: meaningful labels, no implementation IDs.
            const known = {
                'MyStyle-shuai': ['themes', "Тема MyStyle", "MyStyle theme", "Меняет оформление тегов, заголовков и некоторые элементы Forge, включая карточки моделей.", "Changes tags, headers and some Forge elements, including model cards."],
                'Webui': ['themes', "Тема WebUI", "WebUI theme", "Другой стиль заголовков, кнопок, тегов и групп.", "Alternative style for headers, buttons, tags and groups."],
                'minimalist': ['themes', "Минималистичная тема", "Minimalist theme", "Компактный вид тегов, кнопок и всплывающих окон.", "Compact style for tags, buttons and popups."],
                'weaken-keywords': ['tags', "Компактные теги без фона", "Compact tags without fill", "Уменьшает отступы, делает фон прозрачным и рамки менее контрастными.", "Reduces padding, removes the fill and softens borders."],
                'hide-tag-btns': ['tags', "Скрыть панель действий тегов", "Hide tag action bar", "Скрывает весь ряд действий при наведении: вес, перевод, копирование и другие кнопки.", "Hides the complete hover action bar, including weight, translation and copy."],
                'hide-tag-btns-blacklist': ['tags', "Скрыть кнопку чёрного списка", "Hide blacklist button", "Убирает только кнопку добавления в чёрный список.", "Hides only the add-to-blacklist button."],
                'hide-tag-btns-weight': ['tags', "Скрыть регулятор веса", "Hide weight control", "Убирает числовой регулятор веса с кнопками − и +.", "Hides the numeric weight control with minus and plus."],
                'hide-tag-extra-network-popup': ['tags', "Скрыть предпросмотр моделей у тегов", "Hide model preview on tags", "Отключает всплывающую карточку модели при наведении на тег LoRA, не скрывает сам раздел Extra Networks.", "Disables the model popup on a LoRA tag, not the Extra Networks section."],
                'hide-tag-local': ['tags', "Скрыть перевод под тегами", "Hide translation below tags", "Скрывает локализованную строку под тегом, не удаляет сохранённый перевод.", "Hides the localized line without deleting the saved translation."],
                'tag-btns-right': ['tags', "Кнопки действий справа от тега", "Tag actions on the right", "Перемещает всплывающий ряд действий вправо от тега.", "Moves the hovering action bar to the right of a tag."],
                'tag-weight-character': ['tags', "Выделять символы веса", "Emphasize weight syntax", "Делает скобки и другие символы веса жирнее.", "Makes brackets and other weight symbols bold."],
                'line-breaks-new-line': ['tags', "Переносить теги на новый ряд", "Wrap tags at line breaks", "При наличии переноса строки в промпте начинает отдельный ряд тегов.", "Starts a new visual row at a prompt line break."],
                'full-input': ['input', "Поле добавления тегов на всю ширину", "Full-width tag input", "Растягивает поле ввода по доступной ширине.", "Expands the input to the available width."],
                'left-input': ['input', "Поле добавления тегов слева", "Tag input on the left", "Перемещает поле добавления перед кнопками заголовка.", "Moves the input before the header action buttons."],
                'hide-input-dropdown': ['input', "Скрыть меню истории и избранного в поле", "Hide history and favorites dropdown", "Скрывает выпадающий список самого расширения (история, избранное, перенос строки).", "Hides the extension dropdown with history, favorites and line breaks."],
                'remove-hide-default-input': ['input', "Скрыть галочки рядом с полем ввода", "Hide checkboxes beside tag input", "Убирает обе галочки: видимость штатного поля Forge и автозагрузку промпта.", "Hides both the native-input visibility and auto-load checkboxes."],
                'hide-group-tags-en-text': ['groups', "Скрыть английские подписи в группах тегов", "Hide English tag group labels", "Скрывает второй английский текст, оставляя локализованную подпись.", "Hides the secondary English text while retaining the localized label."],
                'tag-group-tweak': ['groups', "Компактные группы тегов", "Compact tag groups", "Ограничивает высоту списка до 250 пикселей и ширину одного тега до 32%.", "Limits group height to 250px and item width to 32%."],
                'firefox-fix': ['other', "Исправление отображения в Firefox", "Firefox display fix", "Старый CSS-патч для размеров и отображения тегов в Firefox.", "Legacy CSS fix for tag sizing in Firefox."]
            }
            const grouped = categories.map(([key, ru, en]) => ({key, title: this.tr(ru, en), items: []}))
            for (const item of this.list) {
                const meta = known[item.dir]
                const category = meta ? meta[0] : item.manifest.type === 'theme' ? 'themes' : 'other'
                grouped.find(group => group.key === category).items.push({
                    ...item, label: meta ? this.tr(meta[1], meta[2]) : this.getName(item),
                    help: meta ? this.tr(meta[3], meta[4]) : ""
                })
            }
            return grouped.filter(group => group.items.length)
        }
    },
    methods: {
        tr(ru, en) {
            return this.languageCode === 'ru_RU' ? ru : en
        },
        init() {
            this.refresh(true)
        },
        refresh(init = false) {
            if (this.loading) return
            this.loading = true
            return this.gradioAPI.getExtensionCssList().then(res => {
                const list = []
                for (const item of res || []) {
                    let manifest
                    try { manifest = typeof item.manifest === 'string' ? JSON.parse(item.manifest) : item.manifest }
                    catch { continue }
                    if (!manifest || typeof manifest !== 'object' || !manifest.name) continue
                    // Removed toolbar/bracket controls no longer have an appearance setting.
                    if (['setting-btns-top', 'hide-tag-btns-weight-brackets'].includes(item.dir)) continue
                    list.push({...item, manifest, selected: !!item.selected,
                        saving: false, id: 'physton-prompt-extension-' + item.dir})
                }
                list.sort((a, b) => a.dir.localeCompare(b.dir))
                this.list = list
                this.loaded = true
                if (init) {
                    for (const item of this.list) {
                        if (item.selected) common.loadCSS(item.style, item.id, true, false)
                    }
                }
            }).catch(() => {
                this.$toastr?.error(this.tr('Не удалось загрузить оформление', 'Could not load appearance'))
            }).finally(() => { this.loading = false })
        },
        getName(item) {
            return item.manifest.i18n?.[this.languageCode] || item.manifest.name
        },
        applyStyle(item) {
            if (item.selected) common.loadCSS(item.style, item.id, true, false)
            else common.removeCSS(item.id)
        },
        onChangeSelect(id, checked) {
            const item = this.list.find(item => item.id === id)
            if (!item || item.saving) return
            const previous = item.selected
            item.selected = typeof checked === 'boolean' ? checked : !previous
            item.saving = true
            this.applyStyle(item)
            return this.gradioAPI.setData(item.dataName, item.selected).catch(() => {
                item.selected = previous
                this.applyStyle(item)
                this.$toastr?.error(this.tr('Не удалось сохранить настройку', 'Could not save setting'))
            }).finally(() => { item.saving = false })
        },
        open() {
            this.isOpen = true
            if (!this.loaded && !this.loading) this.refresh(true)
        },
        close() {
            this.isOpen = false
        }
    },
}
</script>
