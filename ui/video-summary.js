const byId = id => document.getElementById(id);
const base = '/api/video-summary';
let project = new URL(location.href).searchParams.get('project');
let draft;
let pollTimer;
let busy = false;

async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  return data;
}

function status(message) {
  byId('status').textContent = message;
}
function setBusy(active) {
  busy = active;
  byId('render').disabled = active;
  byId('import').querySelector('button').disabled = active;
}
function appendOptions(select, rows) {
  for (const [id, label] of rows) select.add(new Option(label, id));
}

async function catalogs() {
  const catalogs = await Promise.allSettled(['/api/avatars','/api/voices','/api/music/tracks'].map(url=>request(url)));
  const [avatars,voices,music] = catalogs.map(result=>result.value);
  const avatarRows = avatars?.avatars || [];
  appendOptions(byId('avatar'), avatarRows.map(a=>[a.name,a.display_name || a.name]));
  appendOptions(byId('voice'), (voices || []).map(v=>[v.name,v.display_name || v.name]));
  appendOptions(byId('music'), (music?.tracks || []).map(t=>[t.id,t.name || t.id]));
  byId('avatar').addEventListener('change', ()=>{
    const selected = avatarRows.find(a=>a.name===byId('avatar').value);
    byId('voice').options[0].textContent = selected?.voice_profile ?
      'Use linked voice (' + selected.voice_profile + ')' : 'Use default voice';
  });
}

const kinds = [['clip','Source clip + narration'],['interview','Original interview audio'],
  ['photo','Source still'],['diagram','Diagram'],['presenter','Avatar presenter']];
function sceneEditor() {
  byId('scenes').replaceChildren();
  draft.scenes.forEach((scene,index)=>{
    const card=document.createElement('article');
    const heading=document.createElement('h3');
    heading.textContent='Scene ' + (index+1);
    card.append(heading);
    function field(key,label,type,options) {
      const caption=document.createElement('label');
      caption.textContent=label;
      const input=document.createElement(type==='select' || type==='textarea' ? type : 'input');
      if(type==='select') appendOptions(input,options);
      if(type==='number'){input.type='number';input.min='0';input.step='any';}
      input.value=key==='steps'?scene.steps.join('\n'):scene[key];
      input.oninput=()=>{scene[key]=key==='steps'?input.value.split('\n').map(s=>s.trim()).filter(Boolean):
        type==='number'?input.valueAsNumber:input.value;};
      caption.append(input);
      card.append(caption);
    }
    field('title','Title','text');
    field('kind','Media and audio','select',kinds);
    field('start','In (seconds)','number');
    field('end','Out (seconds)','number');
    field('framing','Framing','select',[['contain','Fit whole image'],['cover','Fill frame']]);
    field('credit','Source label','text');
    field('narration','Narration','textarea');
    field('steps','Diagram labels, one per line','textarea');
    for(const [label,action,disabled] of [
      ['Preview source',()=>{const player=byId('source');player.currentTime=scene.start;player.play().catch(()=>{});},false],
      ['Up',()=>move(index,index-1),index===0],['Down',()=>move(index,index+1),index===draft.scenes.length-1],
      ['Duplicate',()=>{draft.scenes.splice(index+1,0,structuredClone(scene));sceneEditor();},false],
      ['Remove',()=>{draft.scenes.splice(index,1);sceneEditor();},draft.scenes.length===1]]) {
      const button=document.createElement('button');
      button.textContent=label;button.onclick=action;button.disabled=disabled;card.append(button,' ');
    }
    byId('scenes').append(card);
  });
}

function move(index,to) {
  draft.scenes.splice(to,0,draft.scenes.splice(index,1)[0]);
  sceneEditor();
}

const settings=['avatar','voice','speed','music','music_db'];
async function refresh() {
  try {
    const state=await request(base+'/'+project);
    status(state.detail);
    setBusy(['processing','rendering'].includes(state.status));
    if(state.draft && !draft){
      draft=state.draft;
      for(const key of settings) byId(key).value=draft[key];
      byId('avatar').dispatchEvent(new Event('change'));
      byId('source').src=base+'/'+project+'/media/source.mp4';
      byId('studio').hidden=false;
      sceneEditor();
    }
    if(state.status==='complete'){
      const url=base+'/'+project+'/media/summary.mp4';
      byId('result').src=url+'?t='+Date.now();byId('download').href=url;byId('output').hidden=false;
    }
    if(busy) pollTimer=setTimeout(refresh,2000);
  } catch(error){setBusy(false);status(error.message);}
}

byId('import').onsubmit=async event=>{
  event.preventDefault();
  clearTimeout(pollTimer);
  const data=new FormData(event.currentTarget);
  if(!data.get('file').size) data.delete('file');
  setBusy(true);
  try {
    const created=await request(base,{method:'POST',body:data});
    project=created.id;draft=null;
    history.replaceState(null,'','?project='+project);
    byId('studio').hidden=byId('output').hidden=true;
    await refresh();
  }catch(error){status(error.message);setBusy(false);}
};
byId('add').onclick=()=>{
  draft.scenes.push({title:'New scene',kind:'clip',start:0,end:1,narration:'',credit:'',framing:'contain',steps:[]});
  sceneEditor();
};
async function submit(render) {
  try {
    for(const key of settings) draft[key]=byId(key).type==='number'?byId(key).valueAsNumber:byId(key).value;
    await request(base+'/'+project+(render?'/render':'/draft'),{
      method:render?'POST':'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(draft)});
    if(render){byId('output').hidden=true;await refresh();}
    else status('Draft saved');
  }catch(error){status(error.message);}
}
byId('save').onclick=()=>submit(false);
byId('render').onclick=()=>submit(true);
catalogs().then(()=>{if(project) refresh();}).catch(error=>status(error.message));
