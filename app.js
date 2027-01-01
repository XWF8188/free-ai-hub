const grid=document.querySelector('#resource-grid'),search=document.querySelector('#search'),filters=document.querySelector('#filters'),regions=document.querySelector('#regions'),sort=document.querySelector('#sort'),more=document.querySelector('#load-more'),tagsBox=document.querySelector('#model-tags');
let data=[],type='all',region='all',model='all',page=1;
const PAGE=30,STORE='freeai-favorites-v1';
let favs=new Set(JSON.parse(localStorage.getItem(STORE)||'[]'));
let speakingId=null;
const synth='speechSynthesis' in window?window.speechSynthesis:null;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const low=s=>String(s||'').toLowerCase();
const typeLabel=t=>t==='公益'?'社区公益':t==='中转'?'中转站':t;
const apiLabel=s=>s===200?'公开可读':s===401||s===403?'需 API Key':s===404?'路径待确认':s?'HTTP '+s:'不可达';
function filtered(){
  const q=low(search.value.trim());
  let a=data.filter(x=>(type==='all'||(type==='fav'?favs.has(x.id):x.type===type))&&(region==='all'||x.region===region)&&(model==='all'||x.models.some(m=>low(m).includes(low(model))))&&(!q||[x.name,x.url,x.apiBase,x.type,x.region,x.description,x.freeQuota,x.threshold,...x.models].join(' ').toLowerCase().includes(q)));
  a.sort((x,y)=>{let k=sort.value;return String(x[k]||'').localeCompare(String(y[k]||''),'zh')||x.name.localeCompare(y.name,'zh')});
  return a;
}
function card(x){
  const cls=x.type==='公益'?'official':'limited';
  const status=x.apiStatus===200?'ok':x.apiStatus===401||x.apiStatus===403?'key':'warn';
  return `<article class="resource"><div class="card-top"><span class="icon ${cls}">${x.type==='公益'?'✳':'⚑'}</span><span class="badge ${cls}">${esc(typeLabel(x.type))}</span></div><h3>${esc(x.name)}</h3><div class="source-line">${esc(x.region)} · API 中转</div><p class="quota"><b>免费说明：</b>${esc(x.freeQuota||'额度未确认；以站内公告为准。')}</p>${x.threshold?`<p class="threshold"><b>门槛：</b>${esc(x.threshold)}</p>`:''}<p>${esc(x.description||'')}</p><p class="api-line"><b>API：</b><code>${esc(x.apiBase||'未标注')}</code><span class="api-status ${status}">${esc(apiLabel(x.apiStatus))}</span></p><div class="meta">${x.models.slice(0,6).map(m=>`<span class="tag">${esc(m)}</span>`).join('')}${x.models.length>6?`<span class="tag">+${x.models.length-6}</span>`:''}</div><div class="card-bottom"><span class="updated-at">探测：${esc(x.apiChecked||x.checked||'—')}</span><span class="links"><button class="speak" data-speak="${esc(x.id)}" aria-label="朗读${esc(x.name)}" aria-pressed="${speakingId===x.id}" title="语音朗读">${speakingId===x.id?'⏹':'🔊'}</button><button class="fav ${favs.has(x.id)?'saved':''}" data-fav="${esc(x.id)}" aria-label="收藏">${favs.has(x.id)?'★':'☆'}</button><a class="visit evidence" href="${esc(x.sourceLink||x.url)}" target="_blank" rel="noopener noreferrer">来源 ↗</a><a class="visit" href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">访问 ↗</a></span></div></article>`;
}
function render(){
  const a=filtered(),shown=a.slice(0,page*PAGE);
  grid.innerHTML=shown.map(card).join('');
  document.querySelector('#empty').classList.toggle('hidden',a.length>0);
  more.classList.toggle('hidden',shown.length>=a.length);
  more.textContent=`加载更多（已显示 ${shown.length} / ${a.length}）`;
  document.querySelector('#total-count').textContent=data.length;
  document.querySelector('#gongyi-count').textContent=data.filter(x=>x.type==='公益').length;
  document.querySelector('#relay-count').textContent=data.filter(x=>x.type==='中转').length;
  document.querySelector('#updated').textContent=`仅第三方公益/中转 API · 数据快照 ${window.snapshotAt||'—'} · 当前匹配 ${a.length} 项 · 收藏仅保存在本机`;
  [[filters,'data-category',type],[regions,'data-region',region]].forEach(([root,attr,value])=>root.querySelectorAll(`[${attr}]`).forEach(b=>b.classList.toggle('active',b.getAttribute(attr)===value)));
}
function createTags(){
  const t=['Claude','GPT','Gemini','DeepSeek','GLM','Qwen','Kimi','Codex','生图'];
  tagsBox.innerHTML=t.map(m=>`<button class="model-tag ${model===m?'active':''}" data-model="${m}">${m}</button>`).join('');
}
filters.addEventListener('click',e=>{const b=e.target.closest('[data-category]');if(!b)return;type=b.dataset.category;page=1;render()});
regions.addEventListener('click',e=>{const b=e.target.closest('[data-region]');if(!b)return;region=b.dataset.region;page=1;render()});
tagsBox.addEventListener('click',e=>{const b=e.target.closest('[data-model]');if(!b)return;model=model===b.dataset.model?'all':b.dataset.model;page=1;createTags();render()});
search.addEventListener('input',()=>{page=1;render()});
sort.addEventListener('change',render);
more.addEventListener('click',()=>{page++;render()});
grid.addEventListener('click',e=>{const b=e.target.closest('[data-fav]');if(!b)return;const id=b.dataset.fav;favs.has(id)?favs.delete(id):favs.add(id);localStorage.setItem(STORE,JSON.stringify([...favs]));render()});
fetch('data.json').then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()}).then(d=>{data=d.sites||[];window.snapshotAt=d.snapshotAt;createTags();render()}).catch(e=>{grid.innerHTML='<p class="empty">目录数据加载失败，请刷新页面。</p>';console.error(e)});

const themeSelect=document.querySelector('#theme-select');
const themeMeta=document.querySelector('meta[name="theme-color"]');
const THEME_KEY='freeai-theme';
const darkQuery=window.matchMedia('(prefers-color-scheme: dark)');
function applyTheme(mode){
  const dark=mode==='dark'||(mode==='system'&&darkQuery.matches);
  document.documentElement.dataset.theme=dark?'dark':'light';
  if(themeMeta)themeMeta.setAttribute('content',dark?'#0f1220':'#f7f8fc');
}
if(themeSelect){
  const saved=localStorage.getItem(THEME_KEY)||'system';
  themeSelect.value=['system','light','dark'].includes(saved)?saved:'system';
  applyTheme(themeSelect.value);
  themeSelect.addEventListener('change',()=>{localStorage.setItem(THEME_KEY,themeSelect.value);applyTheme(themeSelect.value)});
  darkQuery.addEventListener('change',()=>{if(themeSelect.value==='system')applyTheme('system')});
}

function speakCard(id){
  const item=data.find(x=>x.id===id);
  if(!item||!synth)return;
  if(speakingId===id){synth.cancel();speakingId=null;updateSpeakButtons();return;}
  synth.cancel();
  const u=new SpeechSynthesisUtterance(`${item.name}。${item.freeQuota||''} ${item.description||''}`);
  u.lang='zh-CN';u.rate=1.05;u.pitch=1;
  const voices=synth.getVoices();
  const v=voices.find(v=>v.lang&&v.lang.toLowerCase().startsWith('zh'))||voices.find(v=>v.default);
  if(v)u.voice=v;
  speakingId=id;
  u.onend=u.onerror=()=>{if(speakingId===id){speakingId=null;updateSpeakButtons();}};
  synth.speak(u);updateSpeakButtons();
}
function updateSpeakButtons(){
  document.querySelectorAll('[data-speak]').forEach(b=>{
    const on=b.dataset.speak===speakingId;
    b.textContent=on?'⏹':'🔊';
    b.setAttribute('aria-pressed',String(on));
  });
}
if(!synth)document.documentElement.classList.add('no-tts');
grid.addEventListener('click',e=>{const b=e.target.closest('[data-speak]');if(b)speakCard(b.dataset.speak)});
