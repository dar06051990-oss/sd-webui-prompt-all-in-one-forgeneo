/* Prompt All-in-One Forge Neo — quick favorite save, replaces old ChatGPT toolbar action. */
(() => {
  'use strict';
  const groups = ['txt2img', 'img2img'];
  const oldSelector = '.extend-btn-item > .icon-svg-chatgpt';
  const newClass = 'paio-quick-save';
  const labels = {
    ru: {save:'Сохранить промпты в избранное', saving:'Сохранение…', saved:'Сохранено в избранное', same:'Уже в сохранённых промптах', empty:'Промпты пустые', error:'Ошибка сохранения'},
    en: {save:'Save prompts to favorites', saving:'Saving…', saved:'Saved to favorites', same:'Already in saved prompts', empty:'Prompts are empty', error:'Save failed'}
  };
  function groupOf(panel) {
    const group = (panel?.getAttribute('name') || '').replace(/_prompt$/, '');
    return groups.includes(group) ? group : null;
  }
  function readFields(root, group) {
    if (!groups.includes(group)) throw Error('Invalid prompt group');
    function read(key) {
      const field = root.querySelector('#' + key + '_prompt');
      const textarea = field?.matches?.('textarea') ? field : field?.querySelector('textarea');
      if (!textarea) throw Error('Prompt field unavailable: ' + key);
      return String(textarea.value ?? '');
    }
    return {type:group,prompt:read(group),negative_prompt:read(group+'_neg')};
  }
  async function saveFields(location, fetcher, fields) {
    if (!fields.prompt.trim() && !fields.negative_prompt.trim()) return 'empty';
    const base=location.origin+location.pathname.replace(/\/?$/,'/')+'physton_prompt/';
    const response=await fetcher(base+'save_prompt_favorite',{
      method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(fields)
    });
    if (!response.ok) throw Error('HTTP '+response.status);
    const data=await response.json();
    if (!data.success || !Number.isInteger(data.count) || data.count<0) throw Error(data.message||'Favorite write failed');
    return data.count>0?'saved':'same';
  }
  function icon(doc, state) {
    const svg=doc.createElementNS('http://www.w3.org/2000/svg','svg');
    for (const [k,v] of Object.entries({viewBox:'0 0 24 24',width:'17',height:'17',fill:'none',stroke:'currentColor','stroke-width':'1.8','stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true'})) svg.setAttribute(k,v);
    const path=doc.createElementNS('http://www.w3.org/2000/svg','path');
    path.setAttribute('d',state==='saved'||state==='same'?'m5 12 4 4L19 6':state==='error'?'M12 5v9m0 4h.01':state==='empty'?'M5 12h14':'M4 3h13l4 4v14H3V3h1zm3 0v7h10V3M7 21v-7h10v7');
    svg.append(path);
    return svg;
  }
  function install(root, location, fetcher, locale) {
    for (const oldIcon of root.querySelectorAll(oldSelector)) {
      const old = oldIcon.parentElement;
      const panel=old?.closest('.physton-prompt');
      const group=groupOf(panel);
      if (!group || !old.parentElement) continue;
      const existing=old.parentElement.querySelector('.'+newClass);
      if (existing) {
        if(old.style.getPropertyValue('display')!=='none')old.style.setProperty('display','none','important');
        continue;
      }
      const doc=old.ownerDocument;
      const button=doc.createElement('button');
      button.type='button';
      button.className='extend-btn-item '+newClass;
      // Use the existing toolbar geometry; no extra layout space.
      button.style.cssText='display:inline-flex;align-items:center;justify-content:center;cursor:pointer;color:#4ea8e5;min-width:0;line-height:1;';
      const t=labels[locale==='ru'?'ru':'en'];
      function show(state) {
        button.replaceChildren(icon(doc,state));
        button.title=t[state];button.setAttribute('aria-label',t[state]);
        button.style.color=state==='error'?'#f07878':state==='saved'||state==='same'?'#72c98a':'#4ea8e5';
      }
      show('save');
      let reset;
      button.addEventListener('click',async event=>{
        event.preventDefault();event.stopPropagation();
        if(button.disabled)return;
        clearTimeout(reset);button.disabled=true;
        button.title=t.saving;button.setAttribute('aria-label',t.saving);
        try {
          show(await saveFields(location,fetcher,readFields(root,group)));
        } catch(e) {
          show('error');
          console.warn('[Prompt AIO quick save]',e);
        } finally {
          button.disabled=false;
          reset=setTimeout(()=>show('save'),2200);
        }
      });
      old.parentElement.insertBefore(button,old);
      old.style.setProperty('display','none','important');
    }
  }
  if(typeof module==='object'&&module.exports){
    module.exports={groupOf,readFields,saveFields,install};return;
  }
  if(window.__paioQuickSave)return;
  window.__paioQuickSave=true;
  const scan=()=>{
    const root=typeof gradioApp==='function'?gradioApp():document;
    if(root) install(root,location,fetch.bind(window),navigator.language.startsWith('ru')?'ru':'en');
  };
  if(typeof onUiUpdate==='function') onUiUpdate(scan);
  // Also cover deferred extension mounts and tab rebuilds.
  setInterval(scan,1000);
  scan();
})();
