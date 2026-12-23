/* Forge native Settings navigation and bridge to the existing Vue app.
   Standard option values are persisted by Forge's Python callbacks; custom
   startup selectors and advanced editors keep using the existing API. */
(() => {
    'use strict';
    const prefix = 'prompt_aio_';
    const keys = [
        'showExtraNetworksTab', 'enableTooltip',
        'autoRemoveSpace', 'autoRemoveLastComma', 'autoKeepWeightZero',
        'autoKeepWeightOne', 'autoBreakBeforeWrap', 'autoBreakAfterWrap',
        'autoRemoveLoraBeforeComma', 'autoRemoveLoraAfterComma',
        'useNovelAiWeightSymbol', 'autoRemoveBeforeLineComma'
    ];
    const actions = {
        language: 'onSelectLanguageClick',
        translator: 'onTranslateApiClick',
        switchTheme: 'onSwitchTheme',
        blacklist: 'onBlacklistClick',
        hotkey: 'onHotkeyClick',
        about: 'onShowAbout'
    };
    const previous = new Map();
    const pending = new Map();
    const root = () => typeof gradioApp === 'function' ? gradioApp() : document;
    const app = () => window.promptAioNativeApp;

    function findTab(containerId, panelId, labels) {
        const base = root().querySelector('#' + containerId);
        if (!base) return null;
        const buttons = Array.from(base.querySelectorAll(':scope > div.tab-nav > button, :scope > div > button'));
        const panel = root().querySelector('#' + panelId);
        const labelledBy = panel?.getAttribute('aria-labelledby');
        return buttons.find(button => button.getAttribute('aria-controls') === panelId ||
            (labelledBy && button.id === labelledBy)) ||
            buttons.find(button => labels.includes(button.textContent.trim())) || null;
    }

    window.promptAioOpenSettings = () => {
        const tab = findTab('tabs', 'tab_settings', ['Settings', 'Настройки']);
        if (!tab) {
            app()?.$toastr?.error('Forge: Settings not found');
            return;
        }
        tab.click();
        let attempts = 0;
        const select = () => {
            const button = findTab('settings', 'settings_prompt_aio_settings', ['Prompt All-in-One']);
            if (button) {
                button.click();
                renderStartup();
            } else if (++attempts < 25) {
                setTimeout(select, 80);
            } else {
                app()?.$toastr?.error('Prompt All-in-One: restart Forge to register settings');
            }
        };
        setTimeout(select, 50);
    };

    // Only react to an actual change in Forge's options snapshot, not initial
    // load or unrelated changes. Do not copy stale opts over imported Storage.
    function onOptions() {
        if (typeof opts !== 'object' || !opts) return;
        for (const key of keys) {
            const value = opts[prefix + key];
            if (typeof value !== 'boolean') continue;
            if (previous.has(key) && previous.get(key) !== value) {
                pending.set(key, value);
            }
            previous.set(key, value);
        }
        applyPending();
    }

    function applyPending() {
        const target = app();
        if (!target?.startWatchSave) return;
        for (const [key, value] of pending) {
            // The Vue watchers preserve all the original side effects
            // (tooltip refresh, prompt formatting, group rebuilding).
            if (target[key] !== value) target[key] = value;
        }
        pending.clear();
    }

    const names = {
        txt2img_prompt: ['txt2img — Позитив', 'txt2img — Positive'],
        txt2img_neg_prompt: ['txt2img — Негатив', 'txt2img — Negative'],
        img2img_prompt: ['img2img — Позитив', 'img2img — Positive'],
        img2img_neg_prompt: ['img2img — Негатив', 'img2img — Negative']
    };

    function startupControls(target) {
        const rus = target.languageCode === 'ru_RU';
        const groups = Array.isArray(window.phystonPromptfavorites) ? window.phystonPromptfavorites : [];
        return (target.prompts || []).flatMap(item => {
            const panel = target.$refs[item.id]?.[0];
            if (!panel || !panel.autoInputPromptKey || !names[item.name]) return [];
            const choices = [
                ['disabled', rus ? 'Отключено' : 'Disabled'],
                ['last', rus ? 'Последний запрос на ввод' : 'Last input prompt']
            ];
            const seen = new Set(choices.map(c => c[0]));
            for (const group of groups) {
                if (group.type !== (item.neg ? 'negative_prompt' : 'prompt')) continue;
                for (const favorite of group.list || []) {
                    if (typeof favorite.id !== 'string' || seen.has(favorite.id)) continue;
                    seen.add(favorite.id);
                    const title = favorite.name || String(favorite.prompt || '').slice(0, 60);
                    choices.push([favorite.id, title || favorite.id]);
                }
            }
            const value = panel.autoInputPrompt || 'disabled';
            // Keep a saved favorite even if its list has not loaded yet.
            if (!seen.has(value)) choices.push([value, rus ? 'Сохранённое избранное' : 'Saved favorite']);
            return [{ item, panel, label: names[item.name][rus ? 0 : 1], choices, value }];
        });
    }

    let lastMount;
    let lastSignature = '';
    function renderStartup() {
        const mount = root().querySelector('#prompt-aio-native-startup');
        const target = app();
        if (!mount || !target?.startWatchSave) return;
        const controls = startupControls(target);
        // No rebuilding on each MutationObserver callback.
        const signature = JSON.stringify(controls.map(({ item, label, choices, value }) =>
            [item.id, label, choices, value]));
        if (mount === lastMount && signature === lastSignature) return;
        lastMount = mount;
        lastSignature = signature;
        const fragment = document.createDocumentFragment();
        for (const { panel, label, choices, value } of controls) {
            const row = document.createElement('label');
            row.style.cssText = 'display:flex;align-items:center;gap:12px;margin:6px 0;flex-wrap:wrap';
            const title = document.createElement('span');
            title.textContent = label;
            title.style.minWidth = '160px';
            const select = document.createElement('select');
            select.style.cssText = 'flex:1;min-width:180px;padding:6px 10px;color:var(--body-text-color);background:var(--input-background-fill);border:1px solid var(--border-color-primary);border-radius:8px';
            for (const [id, text] of choices) {
                const option = document.createElement('option');
                option.value = id;
                option.textContent = text;
                select.appendChild(option);
            }
            select.value = value;
            select.addEventListener('change', () => {
                panel.autoInputPrompt = select.value;
                panel.onAutoInputPromptChange();
            });
            row.append(title, select);
            fragment.appendChild(row);
        }
        mount.replaceChildren(fragment);
    }

    function onUi() {
        applyPending();
        renderStartup();
    }

    function attach() {
        const container = root();
        if (container.__promptAioNativeSettingsBound) return;
        container.__promptAioNativeSettingsBound = true;
        container.addEventListener('click', event => {
            const button = event.target.closest?.('[data-prompt-aio-action]');
            if (!button) return;
            const target = app();
            const method = actions[button.dataset.promptAioAction];
            if (target && target.startWatchSave && method && typeof target[method] === 'function') {
                event.preventDefault();
                target[method](event);
            }
        });
        onUi();
    }

    if (typeof onOptionsChanged === 'function') onOptionsChanged(onOptions);
    if (typeof onUiLoaded === 'function') onUiLoaded(attach);
    if (typeof onUiUpdate === 'function') onUiUpdate(onUi);
})();
