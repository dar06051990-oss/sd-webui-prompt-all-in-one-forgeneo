const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'javascript/prompt-aio-native-settings.js'), 'utf8');
const bundle = fs.readFileSync(path.join(root, 'javascript/main.entry.js'), 'utf8');

function fakeElement(tag = '') {
    return {
        tag, style: {}, dataset: {}, children: [], events: {},
        appendChild(el) { this.children.push(el); return el; },
        append(...els) { this.children.push(...els); },
        replaceChildren(...els) { this.children = els; },
        addEventListener(name, fn) { this.events[name] = fn; },
        getAttribute() { return null; },
    };
}

function fixture() {
    const startup = fakeElement('startup');
    const events = {};
    let mainClicks = 0, subClicks = 0, startupChanges = 0, editorCalls = 0;
    const mainTab = {textContent:'Настройки',getAttribute:()=>null,click:()=>mainClicks++};
    const subTab = {textContent:'Prompt All-in-One',getAttribute:k=>k==='aria-controls'?'settings_prompt_aio_settings':null,click:()=>subClicks++};
    const panel = {autoInputPrompt:'last',autoInputPromptKey:'autoInputPrompt-txt2img_prompt',
        onAutoInputPromptChange(){startupChanges++}};
    const negPanel = {autoInputPrompt:'disabled',autoInputPromptKey:'autoInputPrompt-txt2img_neg_prompt',
        onAutoInputPromptChange(){startupChanges++}};
    const application = {
        languageCode:'ru_RU', startWatchSave:true, showExtraNetworksTab:false, enableTooltip:true,
        prompts:[{id:'p',name:'txt2img_prompt',neg:false},{id:'n',name:'txt2img_neg_prompt',neg:true}],
        $refs:{p:[panel],n:[negPanel]}, onTranslateApiClick(){editorCalls++}
    };
    const window = {promptAioNativeApp:application,phystonPromptfavorites:[
        {type:'prompt',list:[{id:'f1',name:'Favorite',prompt:'hello'}]},
        {type:'negative_prompt',list:[{id:'n1',name:'Neg favorite',prompt:'negative'}]}
    ]};
    const dom = {
        querySelector(id) {
            if (id==='#tabs') return {querySelectorAll:()=>[mainTab]};
            if (id==='#settings') return {querySelectorAll:()=>[{textContent:'Prompt All-in-One',getAttribute:()=>null,click:()=>{throw Error('wrong section')}},subTab]};
            if (id==='#prompt-aio-native-startup') return startup;
            return null;
        },
        addEventListener(name, fn) { events[name]=fn; }
    };
    const opts = {prompt_aio_showExtraNetworksTab:false, prompt_aio_enableTooltip:true};
    let loaded, changed, updated;
    vm.runInNewContext(source,{
        window,opts,document:{createElement:fakeElement,createDocumentFragment:()=>fakeElement('fragment')},
        gradioApp:()=>dom,onUiLoaded:fn=>loaded=fn,onUiUpdate:fn=>updated=fn,onOptionsChanged:fn=>changed=fn,
        setTimeout:fn=>fn()
    });
    loaded();
    return {window,application,opts,changed,updated,startup,panel,events,
        counts:()=>[mainClicks,subClicks,startupChanges,editorCalls]};
}

test('direct gear opens the native Forge settings section',()=>{
    const f=fixture();
    f.window.promptAioOpenSettings();
    assert.deepEqual(f.counts().slice(0,2),[1,1]);
    assert.ok(bundle.includes('onClick:()=>window.promptAioOpenSettings?.()'));
    assert.ok(!bundle.includes('class:"setting-box"'));
    assert.ok(!bundle.includes('name:"show_extra_networks_tab"'));
    assert.ok(source.includes("'settings_prompt_aio_settings'"));
    assert.ok(bundle.includes('viewBox:"0 0 24 24",style:{display:"block",width:"18px",height:"18px"'));
});

test('native updates apply live only when the option changes',()=>{
    const f=fixture();
    f.changed();
    assert.equal(f.application.showExtraNetworksTab,false);
    f.opts.prompt_aio_showExtraNetworksTab=true;
    f.changed();
    assert.equal(f.application.showExtraNetworksTab,true);
    f.application.showExtraNetworksTab=false;
    f.changed(); // unrelated change: don't reapply stale snapshot
    assert.equal(f.application.showExtraNetworksTab,false);
    f.application.startWatchSave=false;
    f.opts.prompt_aio_enableTooltip=false;
    f.changed();
    assert.equal(f.application.enableTooltip,true);
    f.application.startWatchSave=true;
    f.updated();
    assert.equal(f.application.enableTooltip,false);
});

test('startup picks last or favorites in the native tab, with type-specific options',()=>{
    const f=fixture();
    const rows=f.startup.children[0].children;
    const select=rows[0].children[1], neg=rows[1].children[1];
    assert.deepEqual(select.children.map(x=>x.value),['disabled','last','f1']);
    assert.deepEqual(neg.children.map(x=>x.value),['disabled','last','n1']);
    assert.equal(select.value,'last');
    select.value='f1';
    select.events.change();
    assert.equal(f.panel.autoInputPrompt,'f1');
    assert.equal(f.counts()[2],1);
    f.window.phystonPromptfavorites[0].list.push({id:'f2',name:'New'});
    f.updated();
    const newSelect=f.startup.children[0].children[0].children[1];
    assert.equal(newSelect.value,'f1');
    assert.ok(newSelect.children.some(x=>x.value==='f2'));
});

test('advanced editor launches from native settings',()=>{
    const f=fixture();
    f.events.click({target:{closest:()=>({dataset:{promptAioAction:'translator'}})},preventDefault(){}});
    assert.equal(f.counts()[3],1);
});
