const $ = id => document.getElementById(id);
const channels = [
  ['Standpipe pressure','kPa','#60e4bd',11000,21000],
  ['Rotary speed','rpm','#87b9ff',100,132],
  ['Flow rate','L/s','#c5a3ff',28,36]
];
const now = () => Math.floor(Date.now()/1000);
const clock = t => new Date(t*1000).toTimeString().slice(0,8);
let key=0, cursor=null, playing=false, events;
function reset(){
  const t=now();
  events={R01:[],R02:[]};
  inject(events.R01,'spike',t-73);
  inject(events.R02,'fault',t-48);
  goLive();
}
function goLive(){cursor=null;playing=false;render()}
function chart(rows,t){
  const [name,unit,color,min,max]=channels[key];
  const width=Math.max(260,$('plot').clientWidth), height=width<500?225:286;
  const x=i=>54+(width-66)*i/(rows.length-1);
  const y=v=>18+(max-v)/(max-min)*(height-48);
  const label=(a,b,s,anchor='end')=>`<text x="${a}" y="${b}" text-anchor="${anchor}" fill="#99aeba" font-family="monospace" font-size="11">${s}</text>`;
  let svg='';
  for(let i=0;i<=4;i++){
    const v=min+(max-min)*i/4;
    svg+=label(46,y(v)+4,v.toLocaleString('en-US'))+`<path stroke="#293e4c" d="M54 ${y(v)}H${width-12}"/>`;
  }
  const ticks=width<460?2:4;
  for(let i=0;i<=ticks;i++){
    const j=(rows.length-1)*i/ticks;
    svg+=label(x(j),height-6,clock(t-rows.length+1+j),i===ticks?'end':i?'middle':'start');
  }
  if(key===0)svg+=`<path stroke="#ffba6a" stroke-dasharray="6 5" d="M54 ${y(18000)}H${width-12}"/>`;
  svg+=`<path fill="none" stroke="${color}" stroke-width="2.3" stroke-linejoin="round" d="${trace(rows,key,x,y)}"/>`;
  rows.forEach((r,i)=>{
    if(!r)svg+=`<rect x="${x(i)}" y="18" width="${x(1)-54+.2}" height="${height-48}" fill="#ffba6a22"><title>Sensor offline</title></rect>`;
    else svg+=`<circle cx="${x(i)}" cy="${y(r[key])}" r="${i===rows.length-1?4:key===0&&r[0]>=18000?3:1.5}" fill="${key===0&&r[0]>=18000?'#ffba6a':color}"><title>${clock(t-rows.length+1+i)} · ${r[key]} ${unit}</title></circle>`;
  });
  $('plot').innerHTML=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${name} in ${unit} over ${rows.length-1} seconds">${svg}</svg>`;
  $('channel').textContent=name+' · '+unit;
  $('channel').style.color=color;
  $('marker').textContent=key===0?'– –  18,000 kPa marker':'';
}
channels.forEach(([name,unit,color],i)=>{
  const btn=document.createElement('button');
  btn.style.setProperty('--accent',color);
  btn.innerHTML=`<small>${name.toUpperCase()}</small><strong></strong><span></span><svg viewBox="0 0 120 46" preserveAspectRatio="none" aria-hidden="true"></svg>`;
  btn.onclick=()=>{key=i;render()};
  $('metrics').append(btn);
});
function render(){
  const rig=$('rig').value, live=now(), t=cursor??live;
  const list=events[rig], rows=series(rig,t,Number($('window').value),list);
  const last=rows.at(-1), outage=!last, high=last&&last[0]>=18000;
  $('mode').textContent=cursor!==null?(playing?'▶ Replay 2×':'Ⅱ Paused'):outage?'● Offline':high?'● High pressure':'● Live';
  $('mode').className=outage||high?'warn':'';
  $('time').textContent=clock(t);
  $('target').textContent=rig;
  $('play').textContent=cursor===null||playing?'Ⅱ Pause':'▶ Play 2×';
  $('seek').value=Math.max(0,300-(live-t));
  $('offset').textContent=cursor===null?'Live edge':(live-t)+' s ago';
  $('live').disabled=cursor===null;
  channels.forEach(([name,unit,color,min,max],i)=>{
    const btn=$('metrics').children[i];
    btn.setAttribute('aria-pressed',i===key);
    btn.querySelector('strong').innerHTML=(last?last[i].toLocaleString('en-US'):'—')+' <span>'+unit+'</span>';
    const state=btn.querySelector(':scope > span');
    state.textContent=outage?'Sensor offline':high&&i===0?'Above marker':'Receiving data';
    state.style.color=outage||high&&i===0?'#ffba6a':color;
    btn.querySelector('svg').innerHTML=`<path fill="none" stroke="${color}" stroke-width="2" d="${trace(rows.slice(-61),i,j=>j*2,v=>44-(v-min)/(max-min)*42)}"/>`;
  });
  chart(rows,t);
  const log=[];
  for(const e of list){
    const fault=e.kind==='fault';
    if(e.start<=t)log.push([e.start,fault?'Sensor offline':'Pressure above 18,000 kPa']);
    if(e.end<=t)log.push([e.end,fault?'Feed restored':'Pressure returned below marker']);
  }
  const html=log.reverse().slice(0,4).map(([stamp,msg])=>`<div class="entry"><time>${clock(stamp)}</time>${msg}</div>`).join('');
  if($('log').innerHTML!==html)$('log').innerHTML=html||'<p>No events yet.</p>';
  $('count').textContent=rig+' · '+log.length;
  for(const id of ['fault','spike']){
    const active=list.find(e=>e.start<=live&&live<e.end);
    $(id).disabled=!!active;
    $(id).querySelector('span').textContent=active&&active.kind===id?(active.end-live)+' s left':id==='fault'?'15 s':'10 s';
  }
}
$('play').onclick=()=>{
  if(cursor===null)cursor=now();
  else playing=!playing;
  render();
};
$('live').onclick=goLive;
$('seek').oninput=()=>{cursor=now()-300+Number($('seek').value);playing=false;render()};
$('rig').onchange=render;
$('window').onchange=render;
$('reset').onclick=reset;
for(const id of ['fault','spike'])$(id).onclick=()=>{inject(events[$('rig').value],id,now());goLive()};
window.addEventListener('resize',render);
reset();
setInterval(()=>{
  if(playing){
    cursor+=2;
    if(cursor>=now()){goLive();return}
  }
  render();
},1000);
