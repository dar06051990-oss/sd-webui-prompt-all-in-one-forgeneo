const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'javascript/main.entry.js'), 'utf8');
function section(a,b) {
    const start=source.indexOf(a), end=source.indexOf(b,start+a.length);
    assert.ok(start>=0&&end>start);
    return source.slice(start,end);
}
function appearanceFixture(fail=false){
    const changes=[],css=[],errors=[];
    const code=section('_sfc_main$8={','const ExtensionCss=');
    const context={
        LanguageMixin:{}, Teleport:"teleport", common$1:{loadCSS:(file,id)=>css.push(['on',id]),removeCSS:id=>css.push(['off',id])},
        createVNode:(tag,props,children)=>({tag,props,children}),createCommentVNode:()=>({tag:'comment'})
    };
    const {component,render}=vm.runInNewContext('(()=>{let '+code+';return {component:_sfc_main$8,render:_sfc_render$8}})()',context);
    const instance={
        ...component.data(),theme:'dark',languageCode:'ru_RU',$toastr:{error:msg=>errors.push(msg)},
        gradioAPI:{
            getExtensionCssList:()=>Promise.resolve([
                {dir:'minimalist',manifest:'{"type":"theme","name":"Minimalist"}',selected:true,style:'css1',dataName:'extensionSelect.minimalist'},
                {dir:'hide-tag-local',manifest:'{"type":"improve","name":"Hide local"}',selected:false,style:'css2',dataName:'extensionSelect.hide-tag-local'},
                {dir:'full-input',manifest:'{"type":"improve","name":"Full input"}',selected:false},
                {dir:'tag-group-tweak',manifest:'{"type":"improve","name":"Tag group"}',selected:false},
                {dir:'setting-btns-top',manifest:'{"type":"improve","name":"Old setting"}',selected:true},
                {dir:'hide-tag-btns-weight-brackets',manifest:'{"type":"improve","name":"Old brackets"}',selected:true},
                {dir:'custom',manifest:'{"type":"theme","name":"Custom theme"}',selected:false},
                {dir:'broken',manifest:'invalid'}
            ]),
            setData:(key,v)=>{changes.push([key,v]);return fail?Promise.reject(Error('fail')):Promise.resolve()}
        }
    };
    for(const [key,method] of Object.entries(component.methods)) instance[key]=method.bind(instance);
    Object.defineProperty(instance,'appearanceGroups',{get:()=>component.computed.appearanceGroups.call(instance)});
    Object.defineProperty(instance,'panelTone',{get:()=>component.computed.panelTone.call(instance)});
    return {instance,render,changes,css,errors};
}
test('appearance groups are localized in Russian; obsolete choices never load',async()=>{
    const f=appearanceFixture();
    await f.instance.refresh(true);
    const groups=f.instance.appearanceGroups;
    assert.equal(groups.map(g=>g.title).join(','),'Темы,Теги,Поле ввода,Группы тегов');
    assert.ok(groups[0].items.some(x=>x.label==='Минималистичная тема'));
    assert.ok(groups[0].items.some(x=>x.label==='Custom theme'));
    assert.ok(groups[1].items.some(x=>x.label==='Скрыть перевод под тегами'&&x.help.includes('локализованную строку')));
    assert.deepEqual(f.css,[['on','physton-prompt-extension-minimalist']]);
    assert.ok(!f.instance.list.some(x=>x.dir==='setting-btns-top'||x.dir==='hide-tag-btns-weight-brackets'));
});
test('appearance is a nonmodal side panel, styles apply immediately and persist',async()=>{
    const f=appearanceFixture();
    await f.instance.refresh(true);
    f.instance.open();
    const portal=f.render(f.instance);
    assert.equal(portal.tag,'teleport');
    assert.equal(portal.props.to,'body');
    const rendered=portal.children[0];
    assert.equal(rendered.tag,'aside');
    assert.equal(rendered.props.style.background,'#18212e');
    assert.ok(Number(rendered.props.style.zIndex)>1000000);
    f.instance.theme='light';
    assert.equal(f.render(f.instance).children[0].props.style.background,'#f5f7fb');
    assert.equal(rendered.props.style.position,'fixed');
    assert.equal(rendered.props.style.pointerEvents,'auto');
    const pending=f.instance.onChangeSelect('physton-prompt-extension-hide-tag-local',true);
    assert.deepEqual(f.css.at(-1),['on','physton-prompt-extension-hide-tag-local']);
    await pending;
    assert.deepEqual(f.changes,[['extensionSelect.hide-tag-local',true]]);
    f.instance.close();
    assert.equal(f.render(f.instance).tag,'comment');
});
test('failed save restores the previous appearance',async()=>{
    const f=appearanceFixture(true);
    await f.instance.refresh(true);
    await f.instance.onChangeSelect('physton-prompt-extension-hide-tag-local',true);
    assert.equal(f.instance.list.find(x=>x.dir==='hide-tag-local').selected,false);
    assert.deepEqual(f.css.at(-1),['off','physton-prompt-extension-hide-tag-local']);
    assert.equal(f.errors.length,1);
});
test('append-only translation selects new non-English text tags, not English or model IDs',async()=>{
    const method=vm.runInNewContext('({'+section('translateNewKeywords(indexes){',',onAppendTagKeyUp(_n)')+'})',{
        common$1:{canTranslate:value=>value.trim()!=='',isEnglishByLangCode:value=>/[А-Яа-я]/.test(value)?0:1}
    }).translateNewKeywords;
    const calls=[];
    const tags=[
        {id:'old',value:'старый',type:'text'},
        {id:'new',value:'дерево',type:'text'},
        {id:'en',value:'landscape',type:'text'},
        {id:'lora',value:'модель',type:'text',isLora:true},
        {id:'wrap',value:'\n',type:'wrap'}
    ];
    let tick;
    const panel={tags,languageCode:'ru_RU',updatePrompt(){calls.push('prompt')},updateTags(){calls.push('updated')},
        $nextTick(fn){tick=fn},translates(indexes,local,network){calls.push([Array.from(indexes),local,network]);return Promise.resolve()}}
    method.call(panel,[1,2,3,4]);
    // Reorder before nextTick: select by stable ID, not stale array index.
    panel.tags=[tags[1],tags[0],...tags.slice(2)];
    tick();
    await new Promise(resolve=>setImmediate(resolve));
    assert.deepEqual(calls,['prompt',[[0],false,true],'updated']);
});
test('global legacy auto translation cannot trigger on prompt loading, group tags or LoRA triggers',()=>{
    assert.ok(!source.includes('autoTranslateByIndexes'));
    assert.ok(!source.includes('if(this.autoTranslateToLocal&&_n)'));
    assert.ok(!source.includes('this.autoTranslateToLocal?this.translates'));
    assert.ok(!source.includes('Cn.autoTranslateToEnglish!==null'));
    assert.equal((source.match(/this\.translateNewKeywords\(/g)||[]).length,1);
    assert.ok(source.includes('this.autoTranslate=!1,this.autoTranslateToEnglish=!1,this.autoTranslateToLocal=!1'));
});
