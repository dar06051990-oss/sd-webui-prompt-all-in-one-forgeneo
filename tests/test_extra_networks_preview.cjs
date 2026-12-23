const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'javascript/main.entry.js'), 'utf8');
function section(start, end, offset=0) {
  const a = source.indexOf(start,offset);
  assert.notEqual(a,-1,start);
  const b = source.indexOf(end,a+start.length);
  assert.notEqual(b,-1,end);
  return source.slice(a,b);
}
const common = vm.runInNewContext('({'+section('isVideoPreview(value){',',getTagWeightNum(_n)')+'})',{URL,decodeURIComponent});
const mixin = vm.runInNewContext('('+section('GroupTagsMixin={',',_sfc_main$f=').replace('GroupTagsMixin=','')+')',{
  common$1:{isVideoPreview:common.isVideoPreview,getSamePrefixPath:()=>''}
});
const vid='./sd_extra_networks/thumb?filename=D%3A%2FModels%2FMinimax%20lora.preview.MP4&mtime=123';
const webm='./sd_extra_networks/thumb?filename=D%3A%2FModels%2Fmy%26test.webm&mtime=42';

test('Forge Neo and direct preview URLs identify MP4/WebM only',()=>{
  for(const url of [vid,webm,'./file=D:/a%20b.webm?mtime=3','https://example.test/a.MP4?token=abc#t=0','./thumb?file=x%2Ewebm']){
    assert.equal(common.isVideoPreview(url),true,url);
  }
  for(const url of ['',null,'file.png','foo.gif','./thumb?filename=foo.jpg&mtime=44','https://example.test/image.png?x=sample.mp4','model.safetensors']){
    assert.equal(common.isVideoPreview(url),false,String(url));
  }
});
function state(show=true){
  const saved=[], emitted=[];
  const data = Object.assign(mixin.data(),{
    $appMode:false,showExtraNetworksTab:show,favoriteKey:'txt2img',
    groupTagsActive:'favorite',subGroupTagsActive:'favorite-txt2img',
    groupTags:[{tabKey:'groupTags-0',groups:[{tabKey:'subGroupTags-0-0'}]}],
    extraNetworks:[{name:'lora',title:'LoRA',items:[{name:'test',dirname:'D:/models'}]}],
    getLang:key=>key,getCurrentTypeFavorites:()=>[{key:'txt2img',name:'Favorites',list:[]}],
    _setGroupTagItemWidth:()=>{},$emit:(...a)=>emitted.push(a),name:'txt2img',
    gradioAPI:{setData:(k,v)=>{saved.push([k,v]);return Promise.resolve()},getData:()=>Promise.resolve({groupTagsActive:'extraNetworks',subGroupTagsActive:'extraNetworks-lora'})}
  });
  for (const [k,v] of Object.entries(mixin.methods)) data[k]=v.bind(data);
  data._setGroupTagItemWidth=()=>{};
  return {data,saved,emitted};
}
test('visibility affects only browser tab, not available model data or tag categories',()=>{
  const {data}=state(true);
  data.genGroup();
  assert.equal(data.groupTagsProcessed.map(x=>x.tabKey).join(','),'favorite,extraNetworks,groupTags-0');
  data.showExtraNetworksTab=false;
  data.genGroup();
  assert.equal(data.groupTagsProcessed.map(x=>x.tabKey).join(','),'favorite,groupTags-0');
  assert.equal(data.extraNetworks[0].items[0].name,'test');
  data.showExtraNetworksTab=true;
  data.genGroup();
  assert.equal(data.groupTagsProcessed.map(x=>x.tabKey).join(','),'favorite,extraNetworks,groupTags-0');
});
test('hiding active Extra Networks selects Favorites and persists selection',()=>{
  const {data,saved,emitted}=state(true);
  data.groupTagsActive='extraNetworks';data.subGroupTagsActive='extraNetworks-lora';
  data.showExtraNetworksTab=false;
  mixin.watch.showExtraNetworksTab.call(data,false);
  assert.equal(data.groupTagsActive,'favorite');
  assert.equal(data.subGroupTagsActive,'favorite-txt2img');
  assert.equal(saved[0][0],'groupTagsActive-txt2img');
  assert.equal(saved[0][1].groupTagsActive,'favorite');
  assert.equal(emitted[0][0],'hideExtraNetworks');
});
test('saved hidden active tab cannot reappear on reload',async()=>{
  for(const show of [false,true]){
    const {data}=state(show);
    mixin.mounted.call(data);
    await Promise.resolve();
    assert.equal(data.groupTagsActive,show?'extraNetworks':'favorite');
  }
});
test('App setting persists without overwriting the initial value before restoration',async()=>{
  const watcher=vm.runInNewContext('({'+section('showExtraNetworksTab(value){this.startWatchSave','},extraNetworksWidth(){')+'}})',{console}).showExtraNetworksTab;
  const calls=[];
  const app={startWatchSave:false,gradioAPI:{setData:(key,value)=>{calls.push([key,value]);return Promise.resolve()}}};
  watcher.call(app,false);
  assert.equal(calls.length,0);
  app.startWatchSave=true;
  watcher.call(app,false);
  assert.deepEqual(calls,[['showExtraNetworksTab',false]]);
  assert.ok(source.includes('typeof Cn.showExtraNetworksTab==="boolean"&&(this.showExtraNetworksTab=Cn.showExtraNetworksTab)'));
  assert.ok(source.includes('"show-extra-networks-tab":Bn.showExtraNetworksTab,"onUpdate:showExtraNetworksTab":vi=>Bn.showExtraNetworksTab=vi'));
  assert.ok(source.includes('"extra-networks","show-extra-networks-tab","onUpdate:showExtraNetworksTab","loras"'));
});
function render(expr,context) {
  return vm.runInNewContext('('+expr+')',{
    openBlock:()=>{}, createElementBlock:(tag,props)=>({tag,props}),
    createCommentVNode:()=>({tag:'comment'}),normalizeStyle:value=>value,...context
  });
}
const cards=section('!$n.hidePanel&&!$n.hideGroupTags&&_n.isVideoPreview(ei.preview)',',createBaseVNode("div",_hoisted_88');
test('card render video, image, failed video fallback, and hide behavior',()=>{
  const errors={};
  const context={$n:{hidePanel:false,hideGroupTags:false},_n:{isVideoPreview:common.isVideoPreview,videoPreviewErrors:errors,onVideoPreviewError:url=>errors[url]=true},ei:{preview:vid}};
  let r=render(cards,context);
  assert.equal(r.tag,'video');
  for(const k of ['autoplay','loop','muted','playsinline']) assert.equal(r.props[k],true);
  assert.equal(r.props.src,vid);
  r.props.onError();
  r=render(cards,context);
  assert.equal(r.tag,'div');
  assert.equal(r.props.title,'Preview failed to load');
  delete errors[vid];
  context.$n.hideGroupTags=true;
  assert.equal(render(cards,context).tag,'comment');
  context.$n.hideGroupTags=false;
  context.$n.hidePanel=true;
  assert.equal(render(cards,context).tag,'comment');
  context.$n.hidePanel=false;
  context.ei.preview='test.png';
  assert.equal(render(cards,context).tag,'img');
  assert.equal(render(cards,context).props.src,'test.png');
  render(cards,context).props.onError();
  assert.equal(render(cards,context).tag,'div');
  assert.equal(render(cards,context).props.title,'Preview failed to load');
  context.ei.preview=null;
  assert.equal(render(cards,context).tag,'div');
  assert.equal(render(cards,context).props.title,'Forge returned no preview file');
});
const popup=section('Bn.isShow&&Ln.isVideoPreview(Bn.data.preview)',',createBaseVNode("div",_hoisted_4$1');
test('popup only renders video while open; picture and failure fallback remain',()=>{
  const context={$n:{languageCode:'ru_RU'},Bn:{isShow:true,data:{preview:webm,previewVideoError:false},previewStyle:{}},Ln:{isVideoPreview:common.isVideoPreview,onPreviewLoad:()=>{}},Cn:[],_hoisted_3$1:[]};
  let r=render(popup,context);
  assert.equal(r.tag,'video');
  assert.equal(r.props.muted,true);
  context.Bn.isShow=false;
  assert.equal(render(popup,context).tag,'comment');
  context.Bn.isShow=true;
  r.props.onError();
  assert.equal(render(popup,context).tag,'div');
  context.Bn.data={preview:'still.webp',previewVideoError:false};
  assert.equal(render(popup,context).props.src,'still.webp');
  render(popup,context).props.onError();
  assert.equal(render(popup,context).tag,'div');
});
test('Russian and English settings labels, and Preview 8 modifications remain',()=>{
  const lang=JSON.parse(fs.readFileSync(path.join(root,'i18n.json'),'utf8')).languages;
  const ru=lang.find(x=>x.code==='ru_RU').lang;
  const en=lang.find(x=>x.code==='en_US').lang;
  assert.equal(ru.prompt,'Позитив');
  assert.equal(ru.negative_prompt,'Негатив');
  assert.ok(ru.show_extra_networks_tab.includes('Extra Networks'));
  assert.equal(en.show_extra_networks_tab,'Show Extra Networks tab');
  assert.ok(!source.includes('name:"weight-parentheses-inc",onClick:'));
  assert.ok(source.includes('onTagWeightNumChange(Gn.id,nr)'));
  assert.ok(source.includes('children:Cn.children.filter($n=>!$n.hidden)'));
});
