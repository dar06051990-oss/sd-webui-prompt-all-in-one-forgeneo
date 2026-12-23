const assert=require('node:assert/strict');
const {searchRecords,readRecords,mutate,clickedLibrary,makeApi,applyNative,createWindow}=require('../javascript/prompt-aio-library-window.js');
const tick=()=>new Promise(r=>setImmediate(r));
class Node {
 constructor(tag,doc){this.tagName=tag;this.ownerDocument=doc;this.children=[];this.handlers={};this.attributes={};this.textContent='';this.value='';this.open=false;this.scrollTop=0;}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.children=[...nodes];}
 addEventListener(name,fn){this.handlers[name]=fn;}
 setAttribute(name,value){this.attributes[name]=value;}
 getAttribute(name){return this.attributes[name];}
 showModal(){this.open=true;}
 close(){this.open=false;this.handlers.close?.();}
 click(){if(!this.disabled)this.handlers.click?.({});}
 focus(){}
 remove(){}
}
const doc={createElement(tag){return new Node(tag,doc);}};
const tree=(node,match)=>match(node)?node:node.children.map(n=>tree(n,match)).find(Boolean);
(async()=>{
 const items=[{id:'one',time:1000,name:'Forest',prompt:'Green forest',tags:[{value:'forest',localValue:'лес'}]},{id:'two',time:2000,name:'Moon',prompt:'Night scene',tags:[]}];
 assert.equal(searchRecords(items,'лес green')[0].id,'one');
 assert.equal(searchRecords(items,'night')[0].id,'two');
 assert.deepEqual(searchRecords(items,'not found'),[]);
 const calls=[];
 const api={getHistories:async key=>{calls.push(['history',key]);return items;},getFavorites:async key=>{calls.push(['favorite',key]);return [items[0],{...items[1],saved_prompt:true}];},
 setHistoryName:async(...a)=>{calls.push(['rename',...a]);return true;},unFavorite:async(...a)=>{calls.push(['unfavorite',...a]);return true;},doFavorite:async(...a)=>{calls.push(['favoriteAdd',...a]);return true;},
 moveDownFavorite:async(...a)=>{calls.push(['up',...a]);return true;},deleteHistories:async key=>{calls.push(['clear',key]);return true;}};
 assert.deepEqual((await readRecords(api,'history','txt2img')).map(x=>x.id),['two','one']);
 assert.equal((await readRecords(api,'favorite','txt2img'))[0].is_favorite,true);
 await mutate(api,'history','img2img_neg','rename',items[0],'New');
 assert.deepEqual(calls.at(-1),['rename','img2img_neg','one','New']);
 await mutate(api,'favorite','txt2img','up',items[0]);assert.deepEqual(calls.at(-1),['up','txt2img','one']);
 await assert.rejects(mutate(api,'favorite','txt2img','clear'),/Invalid action/);
 await assert.rejects(readRecords(api,'history','invalid'),/Invalid history group/);
 const container=doc.createElement('div'),applied=[];
 const app={languageCode:'ru_RU',gradioAPI:api,applyToPrompt:(key,item)=>applied.push([key,item.id])};
 const ui=createWindow(app,container);
 const historyIcon={matches:s=>s.includes('.icon-svg-history')};
 const favoriteIcon={matches:s=>s.includes('.icon-svg-favorite')};
 const panel={getAttribute:k=>k==='name'?'txt2img_neg_prompt':null};
 const makeButton=icon=>({matches:s=>s==='.extend-btn-item',children:[icon],closest:s=>s==='.physton-prompt'?panel:null});
 const h=clickedLibrary([{},historyIcon,makeButton(historyIcon)]);
 assert.equal(h.mode,'history');assert.equal(h.key,'txt2img_neg');
 const f=clickedLibrary([{},favoriteIcon,makeButton(favoriteIcon)]);
 assert.equal(f.mode,'favorite');assert.equal(f.key,'txt2img_neg');
 assert.equal(clickedLibrary([{},makeButton({matches:()=>false})]),null);
 ui.open(h.mode,h.key);await tick();
 const dialog=container.children[0];assert.equal(dialog.open,true);
 assert.equal(dialog.handlers.mouseleave,undefined);
 const search=tree(dialog,x=>x.className==='paio-search');search.value='green';search.handlers.input();
 assert.equal(tree(dialog,x=>x.className==='paio-text').textContent,'Green forest');
 assert.equal(tree(dialog,x=>x.className==='paio-local-value').textContent,'лес');
 assert.equal(tree(dialog,x=>x.className==='paio-translations').tagName,'section');
 assert.equal(tree(dialog,x=>x.tagName==='details'),undefined);
 search.value='';search.handlers.input();
 const savedTab=tree(dialog,x=>x.tagName==='button'&&x.textContent==='Сохранённые промпты');
 savedTab.click();await tick();
 assert.equal(tree(dialog,x=>x.className==='paio-text').textContent,'Night scene');
 const favoriteTab=tree(dialog,x=>x.tagName==='button'&&x.textContent==='Избранное');
 favoriteTab.click();await tick();assert(dialog.open);
 tree(dialog,x=>x.tagName==='button'&&x.className?.startsWith('paio-card')&&x.children.some(c=>c.textContent.includes('Forest'))).click();
 const apply=tree(dialog,x=>x.tagName==='button'&&x.textContent==='Вставить');apply.click();
 assert.deepEqual(applied,[['txt2img_neg','one']]);assert.equal(dialog.open,false);
 ui.open('favorite','img2img_neg');await tick();
 tree(dialog,x=>x.tagName==='button'&&x.className?.startsWith('paio-card')&&x.children.some(c=>c.textContent.includes('Forest'))).click();
 tree(dialog,x=>x.tagName==='button'&&x.textContent==='Вставить').click();
 assert.deepEqual(applied.at(-1),['img2img_neg','one']);
 const requests=[];
 const rest=makeApi({origin:'http://127.0.0.1:7860',pathname:'/forge/'},async(url,opts)=>{
   requests.push([url,opts]);return {ok:true,json:async()=>({histories:items,success:true})};
 });
 await rest.getHistories('img2img_neg');
 assert.equal(requests[0][0],'http://127.0.0.1:7860/forge/physton_prompt/get_histories?type=img2img_neg');
 await rest.setFavoriteName('txt2img','one','Renamed');
 assert.deepEqual(JSON.parse(requests[1][1].body),{type:'txt2img',id:'one',name:'Renamed'});
 const textarea={value:'old',dispatchEvent:e=>requests.push([e.type])};let selector;
 applyNative({querySelector:s=>{selector=s;return {querySelector:()=>textarea};}},'img2img_neg',items[0]);
 assert.equal(selector,'#img2img_neg_prompt');assert.equal(textarea.value,'Green forest');assert.equal(requests.at(-1)[0],'input');
 console.log('PASS: search, group isolation, API mapping, persistent dialog, switching tabs, selected prompt application, direct toolbar detection, REST endpoints and native textarea');
})().catch(e=>{console.error(e);process.exitCode=1;});
