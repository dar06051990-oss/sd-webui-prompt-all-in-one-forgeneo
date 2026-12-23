/* Prompt All-in-One Forge Neo — library window preview 6.
   DOM click adapter and existing API. No private Vue hooks. */
(() => {
  'use strict';
  const GROUPS=['txt2img','txt2img_neg','img2img','img2img_neg'];
  const normal=x=>String(x??'').toLocaleLowerCase();
  const searchRecords=(records,query)=>{
    const words=normal(query).trim().split(/\s+/).filter(Boolean);
    return records.filter(item=>{
      if(!words.length)return true;
      const tags=Array.isArray(item.tags)?item.tags.map(t=>[t?.value,t?.localValue].join(' ')).join(' '):'';
      const text=normal([item.name,item.prompt,tags].join(' '));
      return words.every(w=>text.includes(w));
    });
  };
  const cleanRecords=(data,mode)=>{
    if(!Array.isArray(data))throw Error('Invalid response from Prompt All-in-One');
    return data.filter(x=>x&&x.id!=null).slice().reverse().map(x=>({...x,is_favorite:mode!=='history'||!!x.is_favorite}));
  };
  const readRecords=async(api,mode,key)=>{
    if(!GROUPS.includes(key))throw Error('Invalid history group');
    if(!['history','favorite','savedPrompts'].includes(mode))throw Error('Invalid library mode');
    const records=cleanRecords(await (mode==='history'?api.getHistories(key):api.getFavorites(key)),mode);
    return mode==='savedPrompts'?records.filter(item=>item.saved_prompt===true):records;
  };
  const mutate=async(api,mode,key,action,item,name)=>{
    if(!GROUPS.includes(key))throw Error('Invalid history group');
    let result;
    switch(action){
      case 'rename':result=await (mode!=='history'?api.setFavoriteName(key,item.id,name):api.setHistoryName(key,item.id,name));break;
      case 'star':result=await (item.is_favorite?api.unFavorite(key,item.id):api.doFavorite(key,item.id));break;
      case 'delete':if(mode!=='history')throw Error('Invalid action');result=await api.deleteHistory(key,item.id);break;
      case 'clear':if(mode!=='history')throw Error('Invalid action');result=await api.deleteHistories(key);break;
      // API order is oldest first; the displayed list is reversed.
      case 'up':if(mode!=='favorite')throw Error('Invalid action');result=await api.moveDownFavorite(key,item.id);break;
      case 'down':if(mode!=='favorite')throw Error('Invalid action');result=await api.moveUpFavorite(key,item.id);break;
      default:throw Error('Invalid action');
    }
    if(!result)throw Error('Prompt All-in-One did not save the change.');
    return result;
  };
  // The actual v1.1.12 header uses div.extend-btn-item with a direct
  // .icon-svg-history or .icon-svg-favorite child. Capture the DOM click
  // before Vue sees it. No access to private Vue internals is required.
  function clickedLibrary(path){
    for(const node of path){
      if(!node?.matches?.('.extend-btn-item'))continue;
      const icon=Array.from(node.children||[]).find(child=>child.matches?.('.icon-svg-history,.icon-svg-favorite'));
      if(!icon)return null;
      const panel=node.closest('.physton-prompt');
      const name=panel?.getAttribute('name')||panel?.id?.replace(/^phystonPrompt_/,'');
      const key=name?.replace(/_prompt$/,'');
      if(!GROUPS.includes(key))return null;
      return {panel,button:node,key,mode:icon.matches('.icon-svg-history')?'history':'favorite'};
    }
    return null;
  }
  function makeApi(location,fetcher){
    const base=location.origin+location.pathname.replace(/\/?$/,'/')+'physton_prompt/';
    const get=async(endpoint,type,field)=>{
      const response=await fetcher(base+endpoint+'?'+new URLSearchParams({type}),{credentials:'same-origin'});
      if(!response.ok)throw Error('HTTP '+response.status);
      const data=await response.json();return data[field];
    };
    const post=async(endpoint,type,id,name)=>{
      const body={type};if(id!==undefined)body.id=id;if(name!==undefined)body.name=name;
      const response=await fetcher(base+endpoint,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      if(!response.ok)throw Error('HTTP '+response.status);
      return (await response.json()).success;
    };
    return {
      getHistories:type=>get('get_histories',type,'histories'),
      getFavorites:type=>get('get_favorites',type,'favorites'),
      setHistoryName:(...a)=>post('set_history_name',...a),setFavoriteName:(...a)=>post('set_favorite_name',...a),
      doFavorite:(...a)=>post('dofavorite',...a),unFavorite:(...a)=>post('unfavorite',...a),
      deleteHistory:(...a)=>post('delete_history',...a),deleteHistories:(...a)=>post('delete_histories',...a),
      moveUpFavorite:(...a)=>post('move_up_favorite',...a),moveDownFavorite:(...a)=>post('move_down_favorite',...a)
    };
  }
  function applyNative(root,key,item){
    if(!GROUPS.includes(key))throw Error('Unknown prompt field');
    const box=root.querySelector('#'+key+'_prompt');
    const textarea=box?.matches?.('textarea')?box:box?.querySelector('textarea');
    if(!textarea)throw Error('Forge prompt field unavailable');
    textarea.value=String(item.prompt??'');
    // Match the native Forge prompt update path. The original Prompt AIO
    // observes the native textarea and refreshes its tags.
    if(typeof updateInput==='function')updateInput(textarea);
    else textarea.dispatchEvent(new Event('input',{bubbles:true,composed:true}));
  }
  const dict={
    ru:{title:'Промпты',history:'История',favorite:'Избранное',savedPrompts:'Сохранённые промпты',search:'Поиск по тексту, названию и тегам…',close:'Закрыть',empty:'Нет записей',noMatches:'Ничего не найдено',loading:'Загрузка…',preview:'Промпт',choose:'Выберите запись',name:'Название',unnamed:'Без названия',save:'Сохранить',copy:'Копировать',use:'Вставить',add:'В избранное',remove:'Из избранного',delete:'Удалить',clear:'Очистить историю',confirmDelete:'Удалить эту запись из истории?',confirmClear:'Очистить историю только выбранной категории? Избранное не будет затронуто.',confirmRemove:'Удалить запись из избранного?',error:'Не удалось выполнить операцию',more:'Показать ещё',target:'Вставка в',up:'Выше',down:'Ниже',copied:'Скопировано',saved:'Сохранено',tags:'Переводы тегов',retry:'Повторить'},
    en:{title:'Prompts',history:'History',favorite:'Favorites',savedPrompts:'Saved prompts',search:'Search prompt, name and tags…',close:'Close',empty:'No entries',noMatches:'No matches',loading:'Loading…',preview:'Prompt',choose:'Select an entry',name:'Name',unnamed:'Untitled',save:'Save',copy:'Copy',use:'Apply',add:'Add to favorites',remove:'Remove from favorites',delete:'Delete',clear:'Clear history',confirmDelete:'Delete this history entry?',confirmClear:'Clear only the selected history group? Favorites are not affected.',confirmRemove:'Remove this favorite?',error:'Operation failed',more:'Show more',target:'Apply to',up:'Move up',down:'Move down',copied:'Copied',saved:'Saved',tags:'Translated tags',retry:'Retry'}
  };
  const groupLabel=key=>key.replace('_neg',' −').replace(/^(txt2img|img2img)$/,'$1 +');
  const css=`
  .paio-library{box-sizing:border-box;position:fixed;inset:0;margin:auto;width:min(1120px,94vw);height:min(820px,88vh);max-width:94vw;max-height:88vh;padding:0;border:1px solid var(--border-color-primary,#45566a);border-radius:14px;box-shadow:0 20px 70px #0008;background:var(--body-background-fill,var(--block-background-fill,#151c27));color:var(--body-text-color,#e4e9f2);font:14px/1.5 system-ui,sans-serif;overflow:hidden;z-index:10001}
  .paio-library::backdrop{background:rgba(0,0,0,.62)}
  .paio-library *{box-sizing:border-box}
  .paio-library [hidden]{display:none!important}
  .paio-library[open]{display:flex;flex-direction:column}
  .paio-library button,.paio-library input{font:inherit;color:inherit}
  .paio-library button{cursor:pointer;border:1px solid var(--border-color-primary,#43526a);border-radius:7px;background:var(--button-secondary-background-fill,var(--block-background-fill,#232e3c));padding:6px 12px;min-height:34px;white-space:nowrap}
  .paio-library button:hover:not(:disabled){filter:brightness(1.13)}
  .paio-library button:focus-visible,.paio-library input:focus-visible{outline:2px solid #6b9ff0;outline-offset:1px}
  .paio-library button:disabled{opacity:.45;cursor:default}
  .paio-library button[aria-pressed=true],.paio-library .paio-active{border-color:#739ce6;background:var(--button-primary-background-fill,#315786);color:var(--button-primary-text-color,#fff)}
  .paio-library .paio-danger{color:var(--error-text-color,#e97070)}
  .paio-library .paio-head{padding:16px 18px 10px;display:flex;gap:12px;align-items:center;border-bottom:1px solid var(--border-color-primary,#43526a)}
  .paio-library .paio-head h2{font-size:19px;margin:0;font-weight:650;flex:1}
  .paio-library .paio-close{font-size:20px;padding:0 12px;line-height:1}
  .paio-library .paio-tabs,.paio-library .paio-groups,.paio-library .paio-tools,.paio-library .paio-actions{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
  .paio-library .paio-filters{padding:12px 18px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;border-bottom:1px solid var(--border-color-primary,#43526a)}
  .paio-library input{min-width:0;border:1px solid var(--input-border-color,#45566a);border-radius:7px;padding:7px 10px}
  .paio-library input[type="text"],.paio-library input[type="search"]{background:var(--body-background-fill,var(--block-background-fill,#202a39)) !important;color:var(--body-text-color,inherit) !important;-webkit-text-fill-color:currentColor !important}
  .paio-library input::placeholder{color:inherit !important;opacity:.65}
  .paio-library .paio-search{flex:1;min-width:190px}
  .paio-library .paio-body{display:grid;grid-template-columns:minmax(230px,38%) minmax(0,1fr);flex:1;min-height:0}
  .paio-library .paio-left{display:flex;flex-direction:column;min-height:0;border-right:1px solid var(--border-color-primary,#43526a)}
  .paio-library .paio-list{flex:1;overflow:auto;padding:10px 12px;min-height:0;scrollbar-width:thin}
  .paio-library .paio-list button.paio-card{width:100%;display:block;text-align:left;white-space:normal;margin:0 0 7px;padding:10px 12px;overflow:hidden}
  .paio-library .paio-card-title{font-size:14px;font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .paio-library .paio-muted{opacity:.72;font-size:12px}
  .paio-library .paio-snippet{margin-top:5px;font-size:13px;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  .paio-library .paio-detail{padding:18px;min-width:0;min-height:0;overflow:auto;display:flex;flex-direction:column;gap:13px}
  .paio-library .paio-name{display:flex;gap:6px;align-items:center}
  .paio-library .paio-name input{flex:1;min-width:0}
  .paio-library .paio-text{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.75;font-size:15px;user-select:text;background:var(--input-background-fill,#202a39);padding:14px;border:1px solid var(--border-color-primary,#43526a);border-radius:9px;min-height:110px;max-height:50vh;overflow:auto}
  .paio-library .paio-translations{display:flex;flex-direction:column;gap:6px;min-width:0}
  .paio-library .paio-translation-title{font-size:13px;font-weight:650}
  .paio-library .paio-translation-list{padding:9px 12px;max-height:28vh;overflow:auto;user-select:text;background:var(--body-background-fill,var(--block-background-fill,#202a39));border:1px solid var(--border-color-primary,#43526a);border-radius:9px}
  .paio-library .paio-translation-row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:10px;padding:4px 0;overflow-wrap:anywhere;line-height:1.55}
  .paio-library .paio-translation-row+.paio-translation-row{border-top:1px solid var(--border-color-primary,#43526a)}
  .paio-library .paio-local-value{color:var(--body-text-color,inherit);font-size:14px}
  .paio-library .paio-footer{padding:9px 18px;border-top:1px solid var(--border-color-primary,#43526a);display:flex;gap:12px;align-items:center;justify-content:space-between}
  .paio-library .paio-status{min-height:18px;overflow-wrap:anywhere}
  .paio-library .paio-count{white-space:nowrap}
  @media(max-width:680px){.paio-library{width:96vw;height:94vh;max-height:94vh}.paio-library .paio-body{grid-template-columns:1fr;grid-template-rows:minmax(110px,35%) minmax(0,1fr)}.paio-library .paio-left{border-right:0;border-bottom:1px solid var(--border-color-primary,#43526a)}.paio-library .paio-head{flex-wrap:wrap}.paio-library .paio-filters,.paio-library .paio-detail{padding:10px}.paio-library .paio-text{max-height:30vh}}
  `;
  function createWindow(app,container){
    const doc=container.ownerDocument||document;
    const el=(tag,cls,text)=>{const n=doc.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;};
    const btn=(label,fn)=>{const b=el('button','',label);b.type='button';b.addEventListener('click',fn);return b;};
    const s={mode:'history',key:GROUPS[0],target:GROUPS[0],items:[],selected:null,query:'',limit:50,request:0,busy:false,loading:false,error:'',message:''};
    let lang=dict.en;
    const dialog=el('dialog','paio-library');dialog.setAttribute('aria-label','Prompt library');
    const style=el('style','',css);dialog.append(style);
    const head=el('header','paio-head'),title=el('h2',''),tabs=el('div','paio-tabs'),close=btn('×',()=>dialog.close());close.className='paio-close';head.append(title,tabs,close);
    const filters=el('div','paio-filters'),groups=el('div','paio-groups'),search=el('input','paio-search');search.type='search';filters.append(groups,search);
    const body=el('div','paio-body'),left=el('div','paio-left'),list=el('div','paio-list'),detail=el('section','paio-detail');left.append(list);body.append(left,detail);
    const footer=el('footer','paio-footer'),status=el('div','paio-status'),count=el('div','paio-muted paio-count'),clear=btn('',()=>perform('clear'));clear.className='paio-danger';footer.append(status,count,clear);
    dialog.append(head,filters,body,footer);container.append(dialog);
    function filtered(){return searchRecords(s.items,s.query);}
    function selected(){return s.items.find(i=>String(i.id)===s.selected);}
    function date(item){let d=new Date(Number(item.time)*1000);return Number.isFinite(d.getTime())?d.toLocaleString(lang===dict.ru?'ru-RU':undefined):'';}
    function setStatus(msg){s.message=msg;status.textContent=msg;}
    function renderTabs(){
      title.textContent=lang.title;close.title=lang.close;close.setAttribute('aria-label',lang.close);search.placeholder=lang.search;search.setAttribute('aria-label',lang.search);
      tabs.replaceChildren(...['history','favorite','savedPrompts'].map(mode=>{const b=btn(lang[mode],()=>change(mode,s.key));b.setAttribute('aria-pressed',String(mode===s.mode));b.disabled=s.busy;return b;}));
      groups.replaceChildren(...GROUPS.map(key=>{const b=btn(groupLabel(key),()=>change(s.mode,key));b.setAttribute('aria-pressed',String(s.key===key));b.disabled=s.busy;return b;}));
      clear.textContent=lang.clear;clear.hidden=s.mode!=='history';clear.disabled=s.busy||s.loading||!s.items.length||!!s.error;
    }
    function renderList(reset=false){
      const scroll=reset?0:list.scrollTop;list.replaceChildren();let matches=filtered();
      count.textContent=matches.length+' / '+s.items.length;
      if(s.loading){list.append(el('div','paio-muted',lang.loading));return;}
      if(s.error){list.append(el('div','paio-muted',s.error),btn(lang.retry,load));return;}
      if(!matches.length){list.append(el('div','paio-muted',s.items.length?lang.noMatches:lang.empty));return;}
      for(const item of matches.slice(0,s.limit)){
        const id=String(item.id),card=btn('',()=>{s.selected=id;renderList();renderDetail();});
        card.className='paio-card'+(s.selected===id?' paio-active':'');card.setAttribute('aria-pressed',String(s.selected===id));
        card.append(el('div','paio-card-title',(item.is_favorite?'★  ':'')+(item.name||lang.unnamed)),el('div','paio-muted',date(item)),el('div','paio-snippet',item.prompt||''));
        list.append(card);
      }
      if(matches.length>s.limit)list.append(btn(lang.more,()=>{s.limit+=50;renderList();}));
      list.scrollTop=scroll;
    }
    function renderDetail(){
      detail.replaceChildren();const item=selected();
      if(!item||s.loading||s.error||!filtered().some(x=>String(x.id)===s.selected)){detail.append(el('div','paio-muted',lang.choose));return;}
      detail.append(el('div','paio-muted',date(item)+'  ·  '+lang.target+' '+groupLabel(s.target)));
      const nameRow=el('div','paio-name'),name=el('input');name.type='text';name.value=item.name||'';name.placeholder=lang.name;name.setAttribute('aria-label',lang.name);
      const save=btn(lang.save,()=>perform('rename',item,name.value));save.disabled=s.busy;name.disabled=s.busy;name.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();save.click();}});nameRow.append(name,save);detail.append(nameRow);
      detail.append(el('div','paio-text',item.prompt||''));
      // Show only translations already saved with the record. No network
      // translation request, no changing or synthesizing a new prompt.
      const translations=(Array.isArray(item.tags)?item.tags:[]).filter(t=>t?.localValue&&t.value!==t.localValue&&t.type!=='wrap');
      if(translations.length){
        const section=el('section','paio-translations');
        section.append(el('div','paio-translation-title',lang.tags));
        const values=el('div','paio-translation-list');
        for(const tag of translations){
          const row=el('div','paio-translation-row');
          row.append(el('span','paio-muted',tag.value),el('span','paio-local-value',tag.localValue));
          values.append(row);
        }
        section.append(values);detail.append(section);
      }

      const actions=el('div','paio-actions');
      const use=btn(lang.use,()=>apply(item));use.className='paio-active';use.disabled=s.busy;
      const copy=btn(lang.copy,async()=>{try{if(typeof app.$copyText==='function')await app.$copyText(item.prompt||'');else await navigator.clipboard.writeText(item.prompt||'');setStatus(lang.copied);}catch(e){setStatus(lang.error+': '+e.message);}});
      const star=btn(item.is_favorite?'★ '+lang.remove:'☆ '+lang.add,()=>perform('star',item));star.disabled=s.busy;
      actions.append(use,copy,star);
      if(s.mode==='history'){const del=btn(lang.delete,()=>perform('delete',item));del.className='paio-danger';del.disabled=s.busy;actions.append(del);}
      else if(s.mode==='favorite'){const index=s.items.indexOf(item);const up=btn('↑ '+lang.up,()=>perform('up',item)),down=btn('↓ '+lang.down,()=>perform('down',item));up.disabled=s.busy||index===0;down.disabled=s.busy||index===s.items.length-1;actions.append(up,down);}
      detail.append(actions);

    }
    function render(){renderTabs();renderList();renderDetail();setStatus(s.message);}
    async function load(){
      const seq=++s.request,mode=s.mode,key=s.key;
      s.loading=true;s.error='';s.items=[];render();
      try{
        const items=await readRecords(app.gradioAPI,mode,key);
        if(seq!==s.request)return;
        s.items=items;
        const matches=filtered();
        if(!matches.some(i=>String(i.id)===s.selected))s.selected=matches.length?String(matches[0].id):null;
      }catch(e){if(seq===s.request)s.error=lang.error+': '+e.message;}
      finally{if(seq===s.request){s.loading=false;render();}}
    }
    function change(mode,key){
      if(s.busy||s.mode===mode&&s.key===key)return;
      s.mode=mode;s.key=key;s.selected=null;s.limit=50;s.message='';load();
    }
    async function refreshFavorites(key){
      try{
        const items=await readRecords(app.gradioAPI,'favorite',key);
        // Existing header mixin uses this shared reactive list, when present.
        const group=window.phystonPromptfavorites?.find(x=>x.key===key);
        if(group)group.list=items;
      }catch(e){console.warn('[Prompt AIO Library] Favorites refresh failed',e);}
    }
    async function perform(action,item,name){
      if(s.busy||s.loading||s.error)return;
      if(action==='delete'&&!confirm(lang.confirmDelete)||action==='clear'&&!confirm(lang.confirmClear)||action==='star'&&s.mode!=='history'&&item.is_favorite&&!confirm(lang.confirmRemove))return;
      const mode=s.mode,key=s.key;
      s.busy=true;render();
      try{
        await mutate(app.gradioAPI,mode,key,action,item,name);
        if(['star','rename','up','down'].includes(action))await refreshFavorites(key);
        setStatus(lang.saved);
        if(dialog.open)await load();
      }catch(e){setStatus(lang.error+': '+e.message);}
      finally{s.busy=false;if(dialog.open)render();}
    }
    function apply(item){
      try{
        app.applyToPrompt(s.target,item);
        dialog.close();
      }catch(e){setStatus(lang.error+': '+e.message);}
    }
    search.addEventListener('input',()=>{
      s.query=search.value;s.limit=50;const matches=filtered();
      if(!matches.some(x=>String(x.id)===s.selected))s.selected=matches.length?String(matches[0].id):null;
      renderList(true);renderDetail();
    });
    dialog.addEventListener('close',()=>{s.request++;s.loading=false;});
    return {
      open(mode,key){
        if(s.busy)return;
        lang=normal(app.languageCode).startsWith('ru')?dict.ru:dict.en;
        s.mode=mode;s.key=key;s.target=key;
        s.query='';search.value='';s.selected=null;s.limit=50;s.message='';
        if(!dialog.open)dialog.showModal();
        load();search.focus();
      },
      remove(){dialog.remove();}
    };
  }
  if(typeof module==='object'&&module.exports){
    module.exports={GROUPS,searchRecords,cleanRecords,readRecords,mutate,clickedLibrary,makeApi,applyNative,createWindow};return;
  }
  if(window.__paioLibraryV2)return;
  window.__paioLibraryV2=true;
  const windows=new WeakMap();
  window.addEventListener('click',event=>{
    const hit=clickedLibrary(event.composedPath());
    if(!hit)return;
    try{
      const root=hit.panel.getRootNode();
      const container=hit.panel.closest('.gradio-container')||(root.nodeType===11?root:document.body);
      let entry=windows.get(container);
      const ru=/[а-яё]/i.test(hit.button.getAttribute('data-tippy-content')||'')||navigator.language.startsWith('ru');
      if(!entry){
        const adapter={languageCode:ru?'ru_RU':'en_US',gradioAPI:makeApi(window.location,window.fetch.bind(window)),
          applyToPrompt:(key,item)=>applyNative(root,key,item)};
        entry={adapter,ui:createWindow(adapter,container)};
        windows.set(container,entry);
      }
      entry.adapter.languageCode=ru?'ru_RU':'en_US';
      entry.ui.open(hit.mode,hit.key);
      event.preventDefault();event.stopImmediatePropagation();
    }catch(err){
      console.warn('[Prompt AIO Library] Original window fallback:',err);
    }
  },true);
  console.info('[Prompt AIO Library] Preview 6 — saved prompts section loaded');
})();
