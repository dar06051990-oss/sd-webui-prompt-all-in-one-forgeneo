const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');
const read = p => fs.readFileSync(path.join(root,p),'utf8');
const code = read('javascript/main.entry.js');
const common = read('src/src/utils/common.js');
const mixin = read('src/src/mixins/phystonPrompt/groupTagsMixin.js');
const css = read('styles/forge-tag-readability.css');
const webui = read('styles/extensions/Webui/style.min.css');
function method(start,end,context={}) {
    const a=code.indexOf(start),b=code.indexOf(end,a+start.length);
    assert.ok(a>=0&&b>a);
    return vm.runInNewContext('({'+code.slice(a,b)+'})',context);
}
test('English prose with unicode punctuation is English; Russian and mixed Cyrillic are not',()=>{
    const f=method('isEnglishByLangCode(_n,Cn){',',isSameLang(');
    const ctx={canOneTranslate:l=>l==='ru_RU'||l==='vi_VN'};
    for(const text of ['portrait — cinematic light','person’s coat “blue”, café','landscape 🌿','2.1']){
        assert.equal(f.isEnglishByLangCode.call(ctx,text,'ru_RU'),1);
    }
    for(const text of ['красивый пейзаж','landscape — горы']){
        assert.equal(f.isEnglishByLangCode.call(ctx,text,'ru_RU'),0);
    }
    assert.equal(f.isEnglishByLangCode.call(ctx,'một người','vi_VN'),0);
    assert.equal(f.isEnglishByLangCode.call(ctx,'café','fr_FR'),-1);
    assert.ok(common.includes('match(/\\p{L}/gu)'));
});
test('category color remains an accent; model and transparent tags remain unchanged',()=>{
    const context={common$1:{isColorTransparent:x=>x==='transparent',getTagsColorKey:(g,s)=>g+'||'+s}};
    const active=method('getTagColorStyle(_n){',',onGroupExtraNetworkMouseEnter',context);
    const group=method('getGroupTagStyle(_n,Cn,$n){',',_groupTagsExtraNetworkTagsIndexes',context);
    const ctx={groupTagsColorKeyCache:{tree:'nature||plants',sky:'nature||clear'},groupTagsColor:{'nature||plants':'#ff6600','nature||clear':'transparent'},tags:[{originalValue:'tree'}]};
    assert.equal(active.getTagColorStyle.call(ctx,{value:'tree'})['--aio-tag-accent'],'#ff6600');
    assert.equal(Object.keys(active.getTagColorStyle.call(ctx,{value:'tree',isLora:true})).length,0);
    assert.equal(Object.keys(active.getTagColorStyle.call(ctx,{value:'sky'})).length,0);
    const result=group.getGroupTagStyle.call(ctx,'nature','plants','tree');
    assert.equal(result['--aio-tag-accent'],'#ff6600');
    assert.equal(result.filter,'grayscale(1)');
    assert.ok(!('background' in result));
    assert.ok(mixin.includes("'--aio-tag-accent': color"));
});
test('tag readability uses Forge variables with light/dark fallbacks and no tiny WebUI tag font',()=>{
    assert.ok(code.includes('loadCSS("forge-tag-readability.css","physton-prompt-tag-readability",!0)'));
    assert.ok(read('src/src/App.vue').includes("loadCSS('forge-tag-readability.css'"));
    assert.match(webui,/\.tag-local\s*\{[^}]*font-size:\s*14px/);
    assert.match(webui,/\.tag-en\s*\{[^}]*font-size:\s*12px/);
    assert.match(webui,/\.tag-item\s*\{[^}]*max-width:\s*220px/);
    assert.match(css,/--aio-tag-text: var\(--body-text-color,/);
    assert.match(css,/--aio-tag-surface: var\(--background-fill-secondary,/);
    assert.match(css,/color-mix\(in srgb, var\(--aio-tag-surface\) 80%, var\(--aio-tag-accent,/);
    assert.ok(css.includes('not(.lora-tag,.lyco-tag,.embedding-tag,.lora-not-exists,.lyco-not-exists)'));
    assert.ok(read('styles/extensions/weaken-keywords/style.min.css').includes('--aio-active-tag-background:transparent'));
});
