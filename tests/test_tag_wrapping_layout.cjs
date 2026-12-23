const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');
const fixture = process.env.AIO_CSS_FIXTURE || path.join(root,'styles');
const read = p => fs.readFileSync(p,'utf8');
const css = read(path.join(root,'styles/forge-tag-readability.css'));
const bundle = read(path.join(root,'javascript/main.entry.js'));

test('tag size synchronization never writes a fixed height to card or delete button',()=>{
    const a=bundle.indexOf('_setTagHeight(_n){'),b=bundle.indexOf(',_getTagType',a);
    assert.ok(a>=0&&b>a);
    let callback;
    const methods=vm.runInNewContext('({'+bundle.slice(a,b)+'})',{
        setInterval:fn=>{callback=fn;return 1},clearInterval:()=>{}
    });
    const removed=[];
    const el={offsetHeight:64,parentNode:{style:{removeProperty:k=>removed.push(['parent',k])}}};
    const del={style:{removeProperty:k=>removed.push(['delete',k])}};
    const editor={style:{height:''}};
    const ctx={$refs:{'promptTagValue-a':[el],'promptTagDelete-a':[del],'promptTagEdit-a':[editor]}};
    methods._setTagHeight.call(ctx,{id:'a'});callback();
    assert.deepEqual(removed,[['parent','height'],['delete','height']]);
    assert.equal(editor.style.height,'64px');
    el.offsetHeight=0;
    methods._setTagHeight.call(ctx,{id:'a'});callback();
    assert.equal(editor.style.height,'64px');
    assert.match(css,/\.character\s*\{[^}]*min-width:\s*0;[^}]*white-space:\s*pre-wrap !important;[^}]*overflow-wrap:\s*anywhere !important;/s);
});

let playwright;
try { playwright=require('playwright'); } catch {}
const base=path.join(fixture,'main.min.css');
const executable=process.env.AIO_TEST_CHROMIUM || (fs.existsSync('/usr/lib/chromium/chromium')?'/usr/bin/chromium':undefined) || playwright?.chromium.executablePath();
const canRender=!!playwright && fs.existsSync(base) && !!executable && fs.existsSync(executable);
test('long tags fit and reflow at multiple widths in dark/light themes (local Chromium)',{skip: !canRender},async()=>{
    const browser=await playwright.chromium.launch({executablePath:executable,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
    const page=await browser.newPage({viewport:{width:1100,height:1000}});
    await page.route('**/*',route=>route.abort());
    const baseCss=read(base);
    const getTheme=name=>{
        const local=path.join(root,'styles/extensions',name,'style.min.css');
        const src=fs.existsSync(local)?local:path.join(fixture,'extensions',name,'style.min.css');
        if(!fs.existsSync(src)) throw new Error('Missing fixture: '+src);
        return read(src);
    };
    const long='An old wooden footbridge crosses a quiet river, with sunlight filtering through tall trees and a winding trail leading into the distant hills. The composition is centered on the bridge, with soft natural light and muted shades of green and amber.';
    const local='Старинный деревянный мост пересекает тихую реку, солнечные лучи пробиваются сквозь высокие деревья, а извилистая тропа уходит к далёким холмам. '.repeat(2);
    function tag(id,text,translation='',weight=false,other='') {
        return '<div class="prompt-tag" id="'+id+'"><div class="prompt-tag-main"><div class="prompt-tag-edit" style="height:24px"><div class="prompt-tag-value '+other+'">'+(weight?'<div class="weight-character">((</div>':'')+'<div class="character">'+text+'</div>'+(weight?'<div class="weight-character">))</div>':'')+'</div><textarea class="input-tag-edit" style="display:none"></textarea><button class="btn-tag-delete" style="height:24px">×</button></div></div><div class="prompt-local-language"><div class="translate-to-local">▣</div><div class="local-language">'+translation+'</div></div></div>';
    }
    const combined=tag('short1','tree')+tag('short2','river')+tag('long',long,local)+tag('weighted',long,'',true)+tag('unbroken','q'.repeat(260),'')+tag('model','model_name_'+'x'.repeat(135),'',false,'lora-tag');
    // Simulate older/custom themes with a single-line text override and fixed tag heights.
    const awkwardTheme='.physton-prompt .prompt-tag-value { height:24px; } .physton-prompt .prompt-tag-value .character { white-space:nowrap; }';
    const themes=[
        ['standard',''],
        ['MyStyle',getTheme('MyStyle-shuai')],
        ['WebUI',getTheme('Webui')],
        ['minimalist',getTheme('minimalist')],
        ['combined',getTheme('MyStyle-shuai')+getTheme('Webui')],
        ['compact',getTheme('weaken-keywords')],
        ['custom nowrap',awkwardTheme]
    ];
    try {
        for(const [name,themeCss] of themes) for(const tone of ['dark','light']) {
            // Theme CSS is deliberately loaded last, just as when switching themes live.
            await page.setContent('<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{margin:0;font:14px Arial;}*{box-sizing:border-box;}#host{margin:12px;--body-text-color:#eee;--background-fill-secondary:#253143;--button-secondary-background-fill-hover:#344155;--border-color-primary:#405166;} .light#host{--body-text-color:#202938;--background-fill-secondary:#edf1f6;}</style><style>'+baseCss+'</style><style>'+css+'</style><style>'+themeCss+'</style></head><body><div id="host" class="physton-gradio-container '+tone+'"><div class="physton-prompt"><div class="prompt-tags"><div class="prompt-tags-list">'+combined+'</div></div></div></div></body></html>');
            for(const width of [860,375,260,660]){
                await page.locator('#host').evaluate((e,w)=>e.style.width=w+'px',width);
                const result=await page.evaluate(()=>{
                    const list=document.querySelector('.prompt-tags-list').getBoundingClientRect();
                    const rect=e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height}};
                    const textRects=e=>{const range=document.createRange();range.selectNodeContents(e);return Array.from(range.getClientRects()).map(r=>({left:r.left,right:r.right,top:r.top,bottom:r.bottom}))};
                    const tags=Array.from(document.querySelectorAll('.prompt-tag')).map(t=>{
                        const value=t.querySelector('.prompt-tag-value'),character=t.querySelector('.character'),button=t.querySelector('.btn-tag-delete'),local=t.querySelector('.local-language'),edit=t.querySelector('.prompt-tag-edit');
                        return {id:t.id,card:rect(t),value:rect(value),character:rect(character),button:rect(button),edit:rect(edit),local:rect(local),textRects:textRects(character),localRects:textRects(local)};
                    });
                    return {list:{left:list.left,right:list.right,width:list.width},tags};
                });
                const context=name+'/'+tone+'/'+width;
                for(const t of result.tags){
                    assert.ok(t.card.right<=result.list.right+1,context+' '+t.id+' card overflow');
                    assert.ok(t.button.right<=t.card.right+1,context+' '+t.id+' delete overflow');
                    assert.ok(t.button.left>=t.value.right-1,context+' '+t.id+' delete overlaps value');
                    assert.ok(t.edit.height>=t.value.height-1,context+' '+t.id+' card height');
                    for(const r of t.textRects) {
                        assert.ok(r.right<=t.value.right+1,context+' '+t.id+' text overflow '+JSON.stringify(r)+' value '+JSON.stringify(t.value));
                        assert.ok(r.bottom<=t.value.bottom+1,context+' '+t.id+' vertical text overflow');
                    }
                    for(const r of t.localRects) assert.ok(r.right<=t.card.right+1,context+' '+t.id+' translation overflow');
                }
                const short=result.tags.find(t=>t.id==='short1');
                assert.ok(short.card.width<130,context+' short tag stretched');
                const longTag=result.tags.find(t=>t.id==='long');
                assert.ok(longTag.textRects.length>1,context+' prose did not wrap');
                assert.ok(longTag.value.height>30,context+' prose card did not grow');
            }
        }
    } finally {await browser.close();}
});
