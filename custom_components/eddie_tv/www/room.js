// Eddie TV • Home Assistant card 0.15.0 • MIT
// Direct control shares the paired room with the Agent.
(() => {
'use strict';
const tag='eddie-tv-room';
if(customElements.get(tag))return;
const room='eddietv://launch/room';
const defaults={
 'Eddie TV':room,'TV Apps':'eddietv://launch/apps',Controls:'eddietv://launch/controls',
 Netflix:'netflix://',Hulu:'eddietv://launch/hulu','HBO Max':'eddietv://launch/max',
 Prime:'https://app.primevideo.com',TiviMate:'eddietv://launch/tivimate',YouTube:'https://www.youtube.com',
 'Disney+':'eddietv://launch/disney',Spotify:'eddietv://launch/spotify',Plex:'plex://'
};
const labels={'com.netflix.ninja':'Netflix','com.amazon.amazonvideo.livingroom':'Prime Video',
 'com.hulu.livingroomplus':'Hulu','com.wbd.stream':'HBO Max','ar.tvplayer.tv':'TiviMate',
 'com.google.android.youtube.tv':'YouTube','com.disney.disneyplus':'Disney+',
 'com.spotify.tv.android':'Spotify','com.plexapp.android':'Plex','home.eddie.tv.pilot':'Eddie TV',
 'com.google.android.apps.tv.launcherx':'Google TV','com.android.tv.settings':'Android Settings'};
const metrics=['Remote shortcuts','Uptime','Available RAM','Free storage','Display mode','TV app count','Firmware',
 'Agent version','Wireless debugging','Last MQTT error','MQTT session','MQTT reconnects','Memory status','Agent owner status','Reboot access','Refresh diagnostics'];
const slug=s=>String(s||'').toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'');
const available=s=>s && !['unknown','unavailable'].includes(s.state);
// HA buttons may legitimately be 'unknown' until first pressed.
const pressable=s=>!!s && s.state!=='unavailable';
const check = [
'echo MODEL','getprop ro.product.model','echo DEVICE','getprop ro.product.device',
'echo ANDROID','getprop ro.build.version.release','echo BUILD','getprop ro.build.version.incremental',
'echo DEVICE_ADMIN','pm has-feature android.software.device_admin',
'echo USERS',"pm list users | grep -c 'UserInfo{'",
'echo ACCOUNT_COUNTS',"dumpsys account | grep -E '^[[:space:]]*Accounts: [0-9]+'",
'echo VERIFIED_BOOT','getprop ro.boot.verifiedbootstate','echo OWNERS','dpm list-owners'
].join('; ');
const html=`
<style>
:host{display:block;container-type:inline-size;color-scheme:dark}
ha-card{display:block;overflow:hidden;border-radius:23px;background:#101c2b;color:#eef5fc;
 font:14px/1.38 system-ui,sans-serif;--mint:#70e8cc;--muted:#afc1d2;--edge:#304257}
*{box-sizing:border-box} [hidden]{display:none!important}
header{position:relative;isolation:isolate;background:#14283b;display:flex;align-items:center;gap:10px;padding:18px 18px 16px}
header>svg{position:absolute;right:0;top:0;height:100%;width:100%;z-index:-2}
header:before{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(90deg,#112336 4%,#112336e8 27%,transparent 78%)}
header div{min-width:0;flex:1}
b{font-size:11px;letter-spacing:.21em;color:var(--mint)}
h2{font-size:23px;line-height:1.3;margin:3px 0 4px;font-weight:650;overflow-wrap:anywhere}
#roomPicker{display:block;max-width:100%;min-height:44px;padding:2px 32px 2px 10px;margin-left:-4px;
 font:inherit;color:inherit;appearance:none;cursor:pointer;text-overflow:ellipsis;
 border:1px solid #70e8cc55;border-radius:10px;background:#102235cc url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 18 18'%3E%3Cpath d='M4 7l5 5 5-5' fill='none' stroke='%2370e8cc' stroke-width='2' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 9px center}
#roomPicker:hover{border-color:var(--mint)}
#roomPicker option{background:#102235;color:#eef5fc}
#state{display:block;font-size:13px;color:#e0eaf3;white-space:nowrap;text-overflow:ellipsis;overflow:hidden;text-shadow:0 1px 3px #06101e}
#state:before{content:"";display:inline-block;width:8px;height:8px;background:#ffc585;border-radius:50%;margin-right:7px}
#state.live:before{background:var(--mint)}
main{padding:14px;display:grid;gap:10px;grid-template-columns:minmax(0,1fr)}
button,input{font:inherit;color:inherit;border:1px solid var(--edge);border-radius:13px;background:#203145;
 min-width:0;min-height:44px;padding:6px;line-height:1.2}
button{cursor:pointer;touch-action:manipulation;font-weight:600;display:flex;align-items:center;justify-content:center;gap:5px}
button:hover:enabled{border-color:var(--mint);filter:brightness(1.12)}
button:active:enabled{transform:scale(.96)}
button:disabled{opacity:.42;cursor:default}
:focus-visible{outline:2px solid #f8d495;outline-offset:2px}
ha-icon{--mdc-icon-size:22px;pointer-events:none}
#power{width:58px;height:58px;border-radius:50%;background:#102234ed;border-color:#76ecd0;color:var(--mint);flex-shrink:0}
#power.awake{color:#ffb09b;border-color:#ef967e}
#power ha-icon{--mdc-icon-size:28px}
#notice{padding:9px 11px;border-radius:10px;background:#382c2e;color:#ffceb8;overflow-wrap:anywhere}
.row,#apps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
#media{grid-template-columns:repeat(4,minmax(0,1fr))}
#pad{margin:1px auto;display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(3,1fr);
 width:min(100%,218px);aspect-ratio:1;background:radial-gradient(#22374e 50%,#2b4057);
 border-radius:50%;border:1px solid #374e65;padding:5px;box-shadow:0 5px 14px #09131f88}
#pad button{background:none;border:none;border-radius:50%;min-height:0}
#pad button:hover:enabled{background:#3d5169}
#pad ha-icon{--mdc-icon-size:32px}
#pad #ok,#send{background:var(--mint);color:#0b2b31;font-weight:750}
#pad #ok{font-size:18px;box-shadow:0 3px 8px #11202e}
form{display:flex;gap:8px} input{flex:1;padding:0 12px;background:#0c1724}
input::placeholder{color:var(--muted)} #send{padding:0 16px}
#apps{margin-top:3px} #apps button{font-size:14px;letter-spacing:-.02em;overflow-wrap:anywhere}
#apps .netflix{background:#350f19;color:#ff6471;text-transform:uppercase;letter-spacing:.02em;font-weight:850}
#apps .hulu{background:#0c302c;color:#52ed9b;font-size:19px;text-transform:lowercase;font-weight:850}
#apps .hbo_max{background:#271f48;color:#e0caff;font-weight:800}
#apps .prime{background:#123853;color:#85d9ff}
#apps .tivimate{background:#14354e;color:#80d9f5}
#apps .youtube{background:#30222c;color:#fff}
#apps .youtube ha-icon{color:#ff6262}
#apps .disney{background:#192e58;color:#cbdfff}
#apps .spotify{background:#10322f;color:#60e798}
#apps .plex{background:#352b1d;color:#ffcb61}
#apps .eddie_tv{color:var(--mint);background:#143b40}
#apps button.selected{box-shadow:inset 0 0 0 2px var(--mint)}
details{margin:3px 0 0;border-top:1px solid var(--edge)}
summary{padding:14px 2px 2px;cursor:pointer;color:var(--muted);font-size:13px}
summary small{float:right}
dl{font-size:13px;margin:12px 0;display:grid;grid-template-columns:1fr 1fr;gap:7px}
dt{color:var(--muted)}dd{margin:0;text-align:right;overflow-wrap:anywhere}
#shortcutPanel{padding:10px 0 12px;border-top:1px solid var(--edge)}
#shortcutPanel p{margin:5px 0 9px;line-height:1.35;color:var(--muted);font-size:12px}
#shortcutPanel strong{font-size:14px}
#shortcutPanel div{display:flex;flex-wrap:wrap;gap:6px}
#shortcutPanel button{flex:1 1 96px;font-size:13px}
#shortcutPanel #remember{color:var(--mint)}
#shortcutPanel output{display:block;line-height:1.45;font-size:13px;overflow-wrap:anywhere}
#shortcutPanel output:not(:empty){margin-top:8px}
#tools{display:flex;flex-wrap:wrap;gap:6px} #tools button{flex:1;font-size:13px}
#restart,#yes{color:#ffb49a;border-color:#85534a}
#confirm{padding:10px;margin-top:8px;border:1px solid #85534a;border-radius:12px}
#confirm div{display:flex;gap:6px;margin-top:8px}#confirm button{flex:1}
#history{border-top:1px solid var(--edge);color:var(--muted);font:12px/1.55 system-ui,sans-serif;white-space:pre-wrap;overflow-wrap:anywhere;padding:9px 0 0;margin-bottom:0}
#result{white-space:pre-wrap;max-height:180px;overflow:auto;overflow-wrap:anywhere;font-size:12px}
@container(max-width:340px){main{padding:9px;gap:7px}#apps,.row{gap:5px}#apps button{font-size:12px}#apps ha-icon{display:none}}
#journal:not(:empty){background:#0b1724;border:1px solid var(--edge);border-radius:12px;margin:12px 0;padding:12px}
#journal h3{margin:0;font-size:14px;font-weight:600}
#journal p{font-size:12px;color:var(--muted);margin:6px 0 0}
#journal ol{list-style:none;padding:0;margin:10px 0 0;font:12px/1.5 system-ui;font-variant-numeric:tabular-nums}
#journal li{display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px;padding:5px 0;border-top:1px solid #263648}
#journal li span{color:var(--mint)}#journal .unknown span{color:#ffc585}
#journal .bars{display:flex;gap:4px;margin-top:10px}
#journal .bars span{height:5px;border-radius:2px;flex:1;background:#334761}
#journal .bars .one{background:var(--mint)}#journal .bars .many{background:#7dbafa}#journal .bars .unknown{background:#ffc585}
</style>
<ha-card>
<header>
<svg viewBox="0 0 440 106" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
 <defs>
  <linearGradient id="dusk" x2="0" y2="1"><stop stop-color="#244568"/><stop offset=".62" stop-color="#f0ad77"/><stop offset="1" stop-color="#c9e4bb"/></linearGradient>
  <linearGradient id="water" x2="0" y2="1"><stop stop-color="#6fbcba"/><stop offset="1" stop-color="#16384e"/></linearGradient>
 </defs>
 <path fill="url(#dusk)" d="M0 0h440v106H0z"/><circle cx="295" cy="49" r="18" fill="#ffe2a2"/>
 <path fill="#536375" d="M0 60L145 28 203 53 233 37 254 47 265 41 311 56 369 25 421 44 440 32V82H0Z"/>
 <path fill="#284960" d="M0 46L187 32 248 63 275 55 311 59 365 45 440 31V77H0Z"/>
 <path fill="url(#water)" d="M0 66H440V106H0Z"/>
 <path stroke="#ffe1a2" opacity=".75" d="M281 67h31m-24 3h19m-24 3h17m-21 4h29m-14 4h15m-29 5h22m-9 5h13"/>
 <path fill="#112c40" d="M0 68L215 73 222 58 226 75 236 54 240 76 246 66 251 80 281 92 202 106H0ZM332 77L365 68 373 45 378 67 389 40 397 62 408 26 418 63 431 17 440 37V89Z"/>
 <path fill="#101c2b" d="M0 79L180 90 248 97 304 103 373 94 440 96V106H0Z"/>
 <path fill="none" stroke="#193047" stroke-width="1.5" d="M239 21l5 3 5-3m4 5 4 3 5-3m0-9 4 3 4-3"/>
</svg>
<div><b>EDDIE TV</b><h2></h2><span id="state" role="status"></span></div>
</header>
<main>
<div id="notice" role="alert" hidden></div>
<div class="row" id="nav"></div><div id="pad"></div>
<div class="row" id="media"></div><div class="row" id="volume"></div>
<form><input aria-label="Text for TV" placeholder="Type in a TV search field" autocomplete="off"><button id="send" type="submit">Send</button></form>
<div id="apps"></div>
<details><summary>Connection &amp; diagnostics <small>v0.15.0</small></summary>
<div id="journal"></div><dl></dl>
<section id="shortcutPanel" hidden>
<strong>TV shortcut access</strong>
<p id="approvalState"></p>
<div><button id="inspectAccess">Check access</button><button id="remember">Allow &amp; remember</button><button id="forget">Stop remembering</button></div>
<output id="accessResult" aria-live="polite"></output>
<hr style="border:0;border-top:1px solid var(--edge);margin:14px 0">
<strong>Home launcher</strong>
<p id="homeAgent"></p>
<p>Preview Eddie on the TV first. Restore Google TV before uninstalling Eddie or removing this pairing.</p>
<div><button id="homeInspect">Check Home</button><button id="homePreview">Preview Eddie</button>
<button id="homeApply">Use Eddie</button><button id="homeRestore">Restore Google</button></div>
<output id="homeResult" aria-live="polite"></output>
</section>
<div id="tools"></div>
<div id="confirm" hidden>Restart this device now? Playback will stop.<div><button id="cancel">Cancel</button><button id="yes">Restart now</button></div></div>
<pre id="history" hidden></pre><pre id="result" hidden></pre></details>
</main>
</ha-card>`;
class EddieRemote extends HTMLElement {
 constructor(){super();this.attachShadow({mode:'open'});this.$=s=>this.shadowRoot.querySelector(s)}
 getCardSize(){return 15}
 getGridOptions(){return {columns:12,rows:'auto'}}
 setConfig(config){
  const cfg={...config,remote:config.remote||config.android_tv_remote_entity};
  for(const [k,d] of Object.entries({remote:'remote',wake_button:'button',adb_entity:cfg.adb_provider==='eddie_tv'?'sensor':'media_player',volume_entity:'media_player',mqtt_uptime:'sensor',wake_script:'script'})){
   if(k!=='remote' && !cfg[k])continue;
   if(typeof cfg[k]!=='string'||cfg[k].split('.')[0]!==d||!/^\w+\.\w+$/.test(cfg[k]))throw Error('Set '+k+' to a '+d+' entity ID.');
  }
  if(cfg.apps && (typeof cfg.apps!=='object'||Array.isArray(cfg.apps)||Object.values(cfg.apps).some(x=>typeof x!=='string'||!x)))throw Error('apps must map button names to activity links.');
  this.reset();this.c=cfg;this.shadowRoot.innerHTML=html;
  this.$('h2').textContent=cfg.name||'TV Room';
  this.$('header').append(this.make('Power','power',()=>this.power(),'power'));
  const groups={
   nav:[['Back','arrow-left','BACK'],['Home','home','HOME'],['Menu','menu','MENU']],
   pad:[null,['Up','chevron-up','DPAD_UP'],null,['Left','chevron-left','DPAD_LEFT'],['OK','','DPAD_CENTER'],['Right','chevron-right','DPAD_RIGHT'],null,['Down','chevron-down','DPAD_DOWN'],null],
   media:[['Rewind','rewind','MEDIA_REWIND'],['Play or pause','play-pause','MEDIA_PLAY_PAUSE'],['Stop','stop','MEDIA_STOP'],['Fast forward','fast-forward','MEDIA_FAST_FORWARD']],
   volume:[['Volume down','volume-minus','VOLUME_DOWN'],['Mute','volume-mute','VOLUME_MUTE'],['Volume up','volume-plus','VOLUME_UP']]
  };
  for(const [group,items] of Object.entries(groups)){
   for(const item of items){
    if(!item){this.$('#'+group).append(document.createElement('span'));continue}
    const [name,icon,code]=item;
    this.$('#'+group).append(this.make(name,icon,()=>this.key(code),name==='OK'?'ok':''));
   }
  }
  const icons={YouTube:'youtube',Spotify:'spotify','Eddie TV':'television'};
  for(const [name,activity] of Object.entries(cfg.apps||defaults)){
   const b=this.make(name,Object.hasOwn(icons,name)?icons[name]:'',()=>this.launch(activity),'',true);
   b.className=slug(name);this.$('#apps').append(b);
  }
  this.$('form').onsubmit=async e=>{
   e.preventDefault();const field=this.$('input'),value=field.value;
   if(value.trim()&&this.on&&!this.phase&&await this.key('text:'+value)&&field.value===value)field.value='';
  };
  this.$('#tools').append(this.make('Refresh MQTT','',()=>this.press(this.mqttRefresh),'refresh'),
    this.make('ADB check','',()=>this.diagnostics(),'check'),
    this.make('Reboot device','',()=>this.confirm(true),'restart'));
  if(cfg.adb_provider==='eddie_tv')this.$('#tools').append(this.make('Install Agent 0.15.0','',()=>this.installAgent(),'agent'));
  for(const mode of ['Inspect','Preview','Apply','Restore'])this.$('#home'+mode).onclick=()=>this.launcher(mode.toLowerCase());
  this.$('#inspectAccess').onclick=()=>this.shortcutAccess('inspect');
  this.$('#remember').onclick=()=>this.shortcutAccess('remember');
  this.$('#forget').onclick=()=>this.shortcutAccess('forget');
  this.$('#cancel').onclick=()=>this.confirm(false);
  this.$('#yes').onclick=()=>this.reboot();
  this.$('details').ontoggle=()=>{if(!this.$('details').open)this.confirm(false);this.update()};
  this.$('#check').hidden=this.$('#restart').hidden=!cfg.adb_entity;
  this.update();
 }
 make(label,icon,fn,id,text=false){
  const b=document.createElement('button');b.type='button';b.title=label;b.setAttribute('aria-label',label);
  if(id)b.id=id;
  if(icon){const i=document.createElement('ha-icon');i.setAttribute('icon','mdi:'+icon);b.append(i)}
  if(!icon||text)b.append(document.createTextNode(label));
  b.onclick=fn;return b;
 }
 set hass(h){this.h=h;this.update()}
 connectedCallback(){this.update()}
 disconnectedCallback(){this.reset()}
 reset(){clearInterval(this.clock);clearTimeout(this.confirmTimer);this.phase='';this.op=(this.op||0)+1;this.cached=null;this.lastRows='';this.checking=false;this.trial=null;this.lastJournal='';this.confirm(false)}
 get on(){return this.h?.states[this.c.remote]?.state==='on'}
 get direct(){return this.c.adb_provider==='eddie_tv'}
 get info(){return this.h?.states[this.c.room_sensor]?.attributes.direct||{}}
 get adb(){if(this.direct)return {state:this.info.status==='online'?'idle':'unavailable'};return this.h?.states[this.c.adb_entity]}
 show(msg=''){const box=this.$('#notice');box.hidden=!msg;box.textContent=msg}
 async call(domain,service,data){
  const op=this.op;this.show();
  try{await this.h.callService(domain,service,data);return op===this.op}
  catch(e){if(op===this.op)this.show(e?.message||'Home Assistant could not send the command.');return false}
 }
 press(id){if(id&&pressable(this.h.states[id]))return this.call('button','press',{entity_id:id});this.show('Button unavailable. Check its entity ID and connection.');return false}
 launch(activity){return this.call('remote','turn_on',{entity_id:this.c.remote,activity})}
 key(command){
  const id=this.c.volume_entity;
  if(id&&command.startsWith('VOLUME_')){
   const data={entity_id:id};
   if(command==='VOLUME_MUTE'){
    const muted=this.h.states[id]?.attributes.is_volume_muted;
    if(typeof muted!=='boolean'){this.show('Audio device does not report mute state.');return false}
    data.is_volume_muted=!muted;
   }
   return this.call('media_player',command.toLowerCase(),data);
  }
  return this.call('remote','send_command',{entity_id:this.c.remote,command});
 }
 // Only repeat a wake-only BLE request, never a power toggle or a reboot.
 note(msg){
  if(!this.trial)return;
  const elapsed=Math.max(0,Date.now()-this.started)/1000;
  const lines=this.trial.lines;
  if(lines.length>=14)lines.splice(2,1);
  lines.push(elapsed.toFixed(1)+'s   '+msg);
  const el=this.$('#history');el.hidden=false;el.textContent=lines.join('\n');
 }
 wakeRoute(){
  const c=this.c,states=this.h.states,r=states[c.remote]?.state;
  if(r==='off')return 'network';
  if(r!=='unavailable')return null;
  if(c.wake_script)return available(states[c.wake_script])?'script':null;
  return pressable(states[c.wake_button])?'ble':null;
 }
 startWake(route){
  const u=this.discover().Uptime, m=this.h.states[u];
  const r=this.h.states[this.c.remote]?.state;
  this.trial={route,lines:['Last wake  ·  '+new Date(this.started).toLocaleTimeString()],
   baseline:m?.state,uptime:u,seen:false,
   canRetry:route==='ble'&&this.c.wake_retry!==false&&!!this.c.adb_entity&&
       this.adb?.state==='unavailable',
   decided:false,tries:1,ackedAt:0,remoteState:r,adbState:this.adb?.state};
  this.note('Remote '+(r||'missing')+' · ADB '+(this.adb?.state||'missing'));
  this.note({script:'Wake script requested',ble:'BLE request 1',network:'Android Remote network wake'}[route]);
 }
 observeWake(now){
  const w=this.trial, r=this.h.states[this.c.remote]?.state, a=this.adb?.state;
  const m=this.h.states[w.uptime];
  if(w.remoteState!==r){
   w.remoteState=r;this.note('Remote '+(r||'missing'));
   // Even a partial reconnection should suppress a second broadcast.
   if(r==='off'||r==='on')w.seen=true;
   if(r==='unknown'||!r)w.canRetry=false;
  }
  if(w.adbState!==a){w.adbState=a;this.note('ADB '+(a||'missing'))}
  if(available(this.adb)||this.on)w.seen=true;
  if(available(m)&&m.state!==w.baseline&&!w.mqtt){
   w.mqtt=true;w.seen=true;this.note('MQTT uptime updated');
  }
  if(w.route!=='ble')return;
  if(this.h.connected===false||!pressable(this.h.states[this.c.wake_button])||
     document.hidden||!this.isConnected)w.canRetry=false;
  if(w.decided||!this.sent||!w.ackedAt)return;
  const since=now-w.ackedAt;
  if(since<12000)return;
  w.decided=true;
  if(!w.canRetry||w.seen||since>17000||now-this.started>24000||
     a!=='unavailable'||r!=='unavailable'||this.launching){
   this.note('No BLE retry · '+(w.seen?'activity detected':this.c.wake_retry===false?'disabled':
    !this.c.adb_entity?'no ADB entity':a!=='unavailable'?'ADB status uncertain':since>17000||now-this.started>24000?'late timer':'connection, visibility or starting state changed'));return;
  }
  w.tries=2;
  const op=this.op;
  this.note('BLE request 2');
  this.press(this.c.wake_button).then(ok=>{
   if(op===this.op)this.note(ok?'HA accepted retry':'HA retry failed');
  });
 }
 begin(phase,route){
  this.confirm(false);this.phase=phase;this.started=Date.now();this.readyAt=0;this.sent=false;
  this.lost=false;this.adbLost=false;this.launching=false;
  if(phase==='wake')this.startWake(route);
  const op=++this.op;this.update();
  this.clock=setInterval(()=>this.update(),500);return op;
 }
 finish(msg=''){
  if(this.phase==='wake')this.note(msg||'Android Remote ready');
  clearInterval(this.clock);this.phase='';this.op++;this.show(msg);this.update();
 }
 async power(){
  if(this.phase||!this.h||this.pending())return;
  const on=this.on,c=this.c,route=this.wakeRoute();
  if(!on&&!route)return;
  const op=this.begin(on?'sleep':'wake',route);
  let ok;
  if(on)ok=await this.call('remote','turn_off',{entity_id:c.remote});
  else if(route==='script')ok=await this.call('script','turn_on',{entity_id:c.wake_script});
  else if(route==='ble')ok=await this.press(c.wake_button);
  else ok=await this.call('remote','turn_on',{entity_id:c.remote});
  if(op!==this.op)return;
  if(!ok){this.finish(this.$('#notice').textContent);return}
  if(!on){
   this.trial.ackedAt=Date.now();
   this.note(route==='script'?'HA started script':'HA accepted request');
  }
  this.sent=true;this.update();
 }
 confirm(open){
  clearTimeout(this.confirmTimer);
  const box=this.$('#confirm');if(!box)return;
  box.hidden=!open;
  if(open){this.$('#cancel').focus();this.confirmTimer=setTimeout(()=>this.confirm(false),15000)}
 }
 async reboot(){
  if(this.phase||this.pending()||this.$('#confirm').hidden||!available(this.adb)||!this.on)return;
  const op=this.begin('reboot');
  // Reboot can drop ADB before HA receives the reply. Never repeat this command.
  const ok=this.direct?await this.call('eddie_tv','restart',{entity_id:this.c.room_sensor,confirm:true}):await this.call(this.c.adb_provider||'androidtv','adb_command',{entity_id:this.c.adb_entity,command:'svc power reboot'});
  if(op!==this.op)return;
  if(!ok)this.show('ADB did not confirm the request. Waiting for reconnect. '+this.$('#notice').textContent);
  this.update();
 }
 advance(){
  if(!this.phase)return;
  const now=Date.now(),age=now-this.started;
  if(this.phase==='reboot'){
   if(!this.on)this.lost=true;
   if(!available(this.adb))this.adbLost=true;
   if(this.on&&this.lost&&(available(this.adb)||age>45000)){
    this.finish(available(this.adb)?'Remote and ADB reconnected.':'Remote reconnected. ADB is still offline.');return true;
   }
   if(age>120000){this.finish('Restart unconfirmed. Check MQTT uptime before trying again.');return true}
  }else if(this.phase==='sleep'){
   if(this.sent&&!this.on&&age>=4500){this.finish();return true}
   if(age>20000){this.finish('Sleep unconfirmed. Check the device before retrying.');return true}
  }else{
   // Do not issue a late request if a sleeping browser resumes after the deadline.
   if(age>=90000){
    this.finish(this.on?'Remote connected late. Tap Eddie TV to launch.':
     this.trial.seen?'Wake timed out. Some activity seen, but Android Remote is offline. Check wake history.':
     'Wake timed out. No response detected. Check wake history.');return true;
   }
   this.observeWake(now);
   if(!this.on)this.readyAt=0;
   if(this.on&&this.sent&&!this.launching){
    if(!this.readyAt)this.readyAt=now;
    if(now-this.readyAt>=2000){
     if(this.c.auto_launch===false||this.trial.route==='script'||this.h.states[this.c.remote].attributes.current_activity==='home.eddie.tv.pilot'){
      this.finish();return true;
     }
     this.note('Opening Eddie TV');this.launching=true;const op=this.op;
     this.launch(room).then(ok=>{if(this.op===op)this.finish(ok?'':'Awake. Tap Eddie TV to retry launching. '+this.$('#notice').textContent)});
    }
   }
  }
 }
 async launcher(mode){
  if(this.accessBusy||!this.direct||!this.h.user?.is_admin||!this.c.room_sensor)return;
  const name=this.c.name||'this room';
  const ask={
    preview:'Open Eddie Home on '+name+'? Playback may stop. Launcher settings stay unchanged.',
    apply:'Did Eddie open correctly on '+name+'? This disables Google TV Launcher for user 0. If Google setup recovery takes Home, it will also be disabled. Keep wireless debugging available. Restore Google before removing Eddie or its pairing. Continue?',
    restore:'Re-enable the saved Google launcher packages and open Google TV on '+name+'?'
  };
  if(mode!=='inspect'&&!window.confirm(ask[mode]))return;
  const out=this.$('#homeResult');
  this.accessBusy=true;out.textContent='Checking Home…';this.update();
  try{
   const r=await this.h.callWS({type:'call_service',domain:'eddie_tv',service:'launcher',service_data:{entity_id:this.c.room_sensor,mode,confirm:mode!=='inspect'},return_response:true});
   out.textContent=r.response?.result||'Check Home to verify the current launcher.';
  }catch(e){out.textContent=e.message||'Check Home before retrying.'}
  finally{this.accessBusy=false;this.update()}
 }
 async shortcutAccess(mode){
  if(this.accessBusy||!this.direct||!this.h.user?.is_admin||!this.c.room_sensor)return;
  if(mode!=='forget'&&(!this.on||this.info.status!=='online'))return;
  const room=this.c.name||'this room';
  if(mode==='remember'&&!window.confirm('Allow restricted settings for the entire Eddie TV Agent on '+room+'? This allows sensitive permissions such as Accessibility. Home Assistant will remember approval for newer verified Eddie builds with a fresh TV repair request. You can stop remembering at any time.'))return;
  if(mode==='forget'&&!window.confirm('Stop remembering approval for '+room+'? Existing permissions stay unchanged.'))return;
  const out=this.$('#accessResult');
  this.accessBusy=true;out.textContent='Checking shortcut access…';this.update();
  try{
   const r=await this.h.callWS({type:'call_service',domain:'eddie_tv',service:'shortcut_access',service_data:{entity_id:this.c.room_sensor,mode,confirm:mode!=='inspect'},return_response:true});
   out.textContent=r.response?.result||'Check Last control for the result.';
  }catch(e){out.textContent=e.message||'Could not verify shortcut access. Run Check access.'}
  finally{this.accessBusy=false;this.update()}
 }
 async installAgent(){
  if(this.installing||!this.on||!this.h.user?.is_admin||!window.confirm('Install the signed Eddie TV Agent 0.15.0 in '+this.c.name+'? The launcher may restart.'))return;
  const box=this.$('#result');this.installing=true;box.hidden=false;box.textContent='Transferring and checking Agent…';
  try{
   const r=await this.h.callWS({type:'call_service',domain:'eddie_tv',service:'install_agent',service_data:{entity_id:this.c.room_sensor,confirm:true},return_response:true});
   box.textContent=r.response?.result||'Check Agent version on TV';
  }catch(e){box.textContent=e.message||'Check the TV before retrying.'}
  finally{this.installing=false;this.update()}
 }
 async diagnostics(){
  if(this.checking||(!this.direct&&!available(this.adb)))return;
  const op=this.op,box=this.$('#result');this.checking=true;this.update();box.hidden=false;box.textContent='Checking…';
  try{
   const r=this.direct?await this.h.callWS({type:'call_service',domain:'eddie_tv',service:'check',service_data:{entity_id:this.c.room_sensor},return_response:true}):await this.h.callWS({type:'call_service',domain:this.c.adb_provider||'androidtv',service:'adb_command',
    service_data:{entity_id:this.c.adb_entity,command:check},return_response:true});
   box.textContent=Object.values(r.response?.response||r.response||{}).map(x=>typeof x==='string'?x:JSON.stringify(x)).join('\n')||'No output returned.';
  }catch(e){box.textContent=e?.message||'ADB check unavailable.'}
  finally{if(this.op===op||box.isConnected){this.checking=false;this.update()}}
 }
 // Bind only an unambiguous Eddie TV group. Re-evaluate after registry changes.
 discover(){
  if(this.c.room_sensor&&!this.c.mqtt_uptime)return {};
  const {states,entities={},devices={}}=this.h;
  const now=Date.now(),cache=this.cached;
  if(cache&&cache.entities===entities&&cache.devices===devices&&now-cache.time<10000)return cache.map;
  const map={},anchor=this.c.mqtt_uptime;
  const candidates=new Set();
  for(const [key,d] of Object.entries(devices)){
   if((d.identifiers||[]).some(([domain,id])=>domain==='mqtt'&&/^eddie_[a-f0-9]{12}$/i.test(id)))candidates.add(key);
  }
  const ids=Object.keys(states).filter(id=>/^(sensor|button)\./.test(id));
  const name=id=>slug(states[id]?.attributes.friendly_name);
  const anchors=ids.filter(id=>id.startsWith('sensor.')&&
    (id.endsWith('eddie_tv_xiaomi_uptime')||name(id).endsWith('eddie_tv_xiaomi_uptime')));
  const chosen=anchor||(anchors.length===1?anchors[0]:null);
  const device=anchor?entities[anchor]?.device_id:candidates.size===1?Array.from(candidates)[0]:
     candidates.size===0?entities[chosen]?.device_id:null;
  const prefix=chosen?.split('.')[1]?.replace(/_uptime$/,'');
  if(device||(!candidates.size&&chosen)||anchor){
   for(const label of metrics){
    const key=slug(label),domain=label==='Refresh diagnostics'?'button.':'sensor.';
    const matches=ids.filter(id=>id.startsWith(domain)&&(device?
      entities[id]?.device_id===device&&(id.endsWith('_'+key)||name(id).endsWith('_'+key)):
      id===domain+prefix+'_'+key));
    if(matches.length===1)map[label]=matches[0];
   }
  }
  if(anchor&&states[anchor])map.Uptime=anchor;
  this.cached={time:now,entities,devices,map};return map;
 }
 pending(){
  return !!this.h?.states[this.c?.room_sensor]?.attributes?.pending_presses;
 }
 journal(){
  const panel=this.$('#journal'),room=this.h.states[this.c.room_sensor]?.attributes;
  if(!room){panel.replaceChildren();return}
  const log=room.recent_wakes||[], pending=room.pending_presses||0;
  const signature=JSON.stringify([log,pending]);
  if(signature===this.lastJournal)return;
  this.lastJournal=signature;
  panel.replaceChildren();
  const add=(parent,tag,txt,cls='')=>{
   const e=document.createElement(tag);e.textContent=txt;e.className=cls;parent.append(e);return e;
  };
  const count=log.filter(a=>a.result==='connected').length;
  add(panel,'h3',log.length?'Remote reconnected · '+count+' of '+log.length:'Wake history');
  if(pending)add(panel,'p','Waiting for Android Remote · '+pending+' request'+(pending===1?'':'s'));
  if(!log.length){
   if(!pending)add(panel,'p','ESP32 button requests will appear here.');
   return;
  }
  const bars=add(panel,'div','','bars');
  bars.setAttribute('aria-hidden','true');
  for(let i=9;i>=0;i--){
   const r=log[i];add(bars,'span','',!r?'':r.result!=='connected'?'unknown':r.requests===1?'one':'many');
  }
  add(panel,'p',log.filter(x=>x.result==='connected'&&x.requests===1).length+
    ' after one request · '+log.filter(x=>x.result==='connected'&&x.requests>1).length+' after multiple requests');
  const ol=add(panel,'ol','');
  for(const r of log){
   const date=new Date(r.at), good=r.result==='connected';
   const li=add(ol,'li',date.toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}),good?'':'unknown');
   add(li,'span',r.requests+'× · '+(good?'Ready in '+r.seconds+'s':'Unconfirmed'));
  }
  add(panel,'p','Tracks ESP32 button requests and Android Remote. Display power is unverified.');
 }

 renderDiagnostics(){
  this.journal();
  const states=this.h.states,button=states[this.c.wake_button];
  const map=this.discover(),rows=[
   ['Android Remote',states[this.c.remote]?.state||'Missing'],
   ['ESP32 wake',pressable(button)?'Available':button?'Offline':this.c.wake_button?'Missing':'Not configured'],
   ['ADB',this.direct?(this.info.status||'waiting'):this.adb?.state||(this.c.adb_entity?'Missing':'Not set')],
   ['ADB integration',this.direct?'Eddie TV':this.c.adb_provider==='adb_mdns'?'ADB mDNS':this.c.adb_entity?'Home Assistant':'None']
  ];
  if(this.direct){
   const d=this.info;
   const panel=this.$('#shortcutPanel');
   panel.hidden=!this.h.user?.is_admin||!this.c.room_sensor;
   if(!panel.hidden){
    const enabled=d.shortcut_updates===true;
    const active=this.on&&d.status==='online';
    const busy=!!(this.phase||this.accessBusy||this.installing||this.checking);
    const description=d.shortcut_updates===undefined?'Update the Eddie TV integration to 0.15.0 and restart Home Assistant.':
     (enabled?'Remembered for verified Eddie updates. On the TV, enable Restore after updates.':'Allow once here, then turn on Eddie TV shortcut in Accessibility and Restore after updates in Home & remote.');
    const label=this.$('#approvalState');
    const hint=description+(active?'':' Wake the TV and check ADB.');
    if(label.textContent!==hint)label.textContent=hint;
    const version=states[map['Agent version']]?.state;
    const agentHint=this.$('#homeAgent');
    const message=['0.14.0','0.15.0'].includes(version)?'Agent '+version+' reported. Preview verifies the installed APK.':
      (version==='0.13.0'?'Agent 0.13.0 detected. ':'')+'Preview and Use Eddie require Agent 0.14.0 or 0.15.0. Place Eddie-TV-0.15.0.apk in /config/ and select Install Agent 0.15.0 below if needed.';
    if(agentHint.textContent!==message)agentHint.textContent=message;
    for(const key of ['Inspect','Preview','Apply','Restore'])this.$('#home'+key).disabled=busy||(['Preview','Apply'].includes(key)&&!this.on);
    this.$('#inspectAccess').disabled=busy||!active;
    this.$('#remember').disabled=busy||!active||d.shortcut_updates===undefined;
    this.$('#forget').hidden=!enabled;
    this.$('#forget').disabled=busy;
   }
   const install=this.$('#agent');
   if(install){
    install.hidden=!this.h.user?.is_admin||states[map['Agent version']]?.state==='0.15.0';
    install.disabled=!!this.phase||!this.on||this.installing||d.status!=='online';
   }
   const health=states[this.c.room_sensor]?.attributes?.health;
   if(health)for(const [label,value] of Object.entries(health)){
    if(!['Debug switch','Shortcut service','Last broker error'].includes(label))rows.push([label,value]);
   }
   rows.push(['Last verified port',d.port||'—'],['Verified',d.last_verified?new Date(d.last_verified).toLocaleTimeString():'—'],['MQTT controls',d.mqtt||'Waiting'],['Last control',d.last_action||'—']);
   if(d.status==='offline')rows.push(['Check',d.result||'Retry ADB check']);
  }
  this.mqttRefresh=map['Refresh diagnostics'];
  this.$('#refresh').disabled=!pressable(states[this.mqttRefresh]);
  this.$('#refresh').hidden=!this.mqttRefresh;
  if(!map.Uptime)rows.push(['MQTT diagnostics',this.c.room_sensor?'Choose uptime in room settings':'Set mqtt_uptime in YAML']);
  for(const [label,id] of Object.entries(map)){
   if(label==='Refresh diagnostics')continue;
   const s=states[id],u=s?.attributes.unit_of_measurement||'';
   let value=s?.state||'Missing';
   if(available(s)){
    if(u==='s'&&Number.isFinite(+value)){
     const n=Math.floor(+value);
     value=(n>=86400?Math.floor(n/86400)+'d ':'')+Math.floor(n/3600)%24+'h '+Math.floor(n/60)%60+'m '+n%60+'s';
    }else if(u)value+=' '+u;
   }
   rows.push([label,value]);
   if(label==='Uptime'&&s?.last_updated)rows.push(['Uptime state changed',new Date(s.last_updated).toLocaleTimeString()]);
  }
  const signature=JSON.stringify(rows);if(signature===this.lastRows)return;
  this.lastRows=signature;const dl=this.$('dl');dl.replaceChildren();
  for(const [label,value] of rows){
   const t=document.createElement('dt'),v=document.createElement('dd');
   t.textContent=label;v.textContent=value;dl.append(t,v);
  }
 }
 update(){
  if(!this.h||!this.c||!this.shadowRoot.querySelector('header'))return;
  if(this.advance())return;
  const s=this.h.states[this.c.remote],on=this.on,busy=!!this.phase;
  const b=this.$('#power'),status=this.$('#state'),active=s?.attributes.current_activity;
  const app=Object.hasOwn(labels,active)?labels[active]:active;
  const wake=this.wakeRoute();
  b.disabled=busy||this.pending()||(!on&&!wake);b.classList.toggle('awake',on);
  b.title=on?'Sleep device':'Wake device';b.setAttribute('aria-label',b.title);
  let state=on?(app||'Connected'):!s?'Remote entity missing':s.state==='unknown'?'Waiting for Android Remote':!wake?'Wake control offline':
    wake==='network'?'Standby · network wake':wake==='ble'?'Remote offline · Bluetooth wake':'Remote offline · wake script';
  if(this.phase==='wake'){
   const sec=Math.floor((Date.now()-this.started)/1000);
   state=this.launching?'Opening Eddie TV…':on?'Remote connected…':
     (this.trial.seen?'Waiting for Remote':this.trial.tries===2?'Wake retry':'Waking device')+' · '+sec+'s';
  }
  if(!busy&&this.pending())state='Wake already requested';
  if(this.phase==='sleep')state='Going to sleep…';
  if(this.phase==='reboot')state=this.lost||this.adbLost?'Waiting for reconnect…':'Restart requested…';
  status.classList.toggle('live',on&&!busy);if(status.textContent!==state)status.textContent=state;
  this.shadowRoot.querySelectorAll('#nav button,#pad button,#media button,#apps button,#send').forEach(el=>el.disabled=busy||!on);
  this.shadowRoot.querySelectorAll('#volume button').forEach(el=>el.disabled=busy||(this.c.volume_entity?!available(this.h.states[this.c.volume_entity]):!on));
  this.shadowRoot.querySelectorAll('#apps button').forEach(el=>el.classList.toggle('selected',on&&el.classList.contains(slug(app==='Prime Video'?'Prime':app))));
  this.$('#check').disabled=this.checking||busy||(!this.direct&&!available(this.adb));
  this.$('#restart').disabled=busy||this.pending()||!on||!available(this.adb)||this.checking;
  if(this.$('#restart').disabled)this.confirm(false);
  if(this.$('details').open)this.renderDiagnostics();
 }
}
customElements.define('eddie-tv-remote-07',EddieRemote);
const rooms=h=>Object.entries(h?.states||{}).filter(([id,s])=>id.startsWith('sensor.')&&s.attributes?.eddie_tv_room===true);
class Editor extends HTMLElement{
 setConfig(c){this.cfg=c;this.render()}
 set hass(h){this.h=h;this.render()}
 render(){
  if(!this.h||!this.cfg)return;
  const list=rooms(this.h).map(([id,s])=>[id,s.attributes.room]);
  const sig=JSON.stringify([list,this.cfg.entity]);if(sig===this.sig)return;
  this.sig=sig;
  const field=document.createElement('select');
  field.style.cssText='display:block;width:100%;min-height:44px;font:inherit;color:var(--primary-text-color);background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:6px;margin:8px 0';
  field.append(new Option('Choose an Eddie TV room',''));
  for(const [id,name] of list)field.append(new Option(name,id));
  field.value=this.cfg.entity||'';
  field.onchange=()=>{
   this.cfg={...this.cfg,entity:field.value};
   this.dispatchEvent(new CustomEvent('config-changed',{detail:{config:this.cfg},bubbles:true,composed:true}));
  };
  const label=document.createElement('label');label.textContent='Default room';label.append(field);
  this.replaceChildren(label);
 }
}
customElements.define('eddie-tv-room-editor',Editor);
class RoomCard extends HTMLElement{
 static getConfigElement(){return document.createElement('eddie-tv-room-editor')}
 static getStubConfig(hass){
  const list=rooms(hass);
  return {entity:list.length===1?list[0][0]:''};
 }
 constructor(){super();this.attachShadow({mode:'open'})}
 getCardSize(){return 15}
 getGridOptions(){return {columns:12,rows:'auto'}}
 setConfig(cfg){
  if(!this.cfg||cfg.entity!==this.cfg.entity)this.selected=cfg.entity||'';
  this.cfg=cfg;this.draw();
 }
 set hass(h){this.h=h;this.draw()}
 picker(host,id){
  const list=rooms(this.h).map(([key,s])=>[key,s.attributes.room||key])
   .sort((a,b)=>a[1].localeCompare(b[1]));
  if(!list.some(([key])=>key===id))list.unshift([id,id?'Room unavailable':'Choose a room']);
  const sig=JSON.stringify([id,list]);
  if(this.menu?.parentNode===host&&sig===this.menuSig)return;
  const field=document.createElement('select');
  field.id='roomPicker';field.setAttribute('aria-label','Control room');
  if(!this.inner)field.style.cssText='display:block;width:100%;min-height:44px;font:inherit;color:inherit;background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:10px;padding:8px;margin-bottom:12px';
  for(const [key,name] of list)field.append(new Option(name,key));
  field.value=id;
  field.onchange=()=>{
   if(this.menu!==field||!field.value||field.value===this.selected)return;
   this.selected=field.value;this.draw();this.menu.focus({preventScroll:true});
  };
  host.replaceChildren(field);this.menu=field;this.menuSig=sig;
 }
 draw(){
  if(!this.cfg||!this.h)return;
  const id=this.selected,state=this.h.states[id],a=state?.attributes;
  if(!id||!id.startsWith('sensor.')||a?.eddie_tv_room!==true||!a.bindings||!available(state)){
   if(this.sig!=='empty:'+id){
    this.sig='empty:'+id;this.inner=null;
    const box=document.createElement('ha-card');box.style.cssText='padding:20px;display:block';
    this.emptyPicker=document.createElement('div');
    box.append(this.emptyPicker,id?'Room unavailable. Select another room or check Eddie TV.':'Add rooms in Settings → Devices & services → Eddie TV.');
    this.shadowRoot.replaceChildren(box);
   }
   this.picker(this.emptyPicker,id);return;
  }
  const cfg={...a.bindings,room_sensor:id,name:a.room,adb_provider:a.adb_provider};
  if(cfg.adb_provider==='eddie_tv')cfg.adb_entity=id;else if(!['androidtv','adb_mdns'].includes(cfg.adb_provider))delete cfg.adb_entity;
  for(const key of ['apps','wake_retry'])if(key in this.cfg)cfg[key]=this.cfg[key];
  const next=JSON.stringify(cfg);
  if(next!==this.sig){
   this.sig='';this.inner=null;this.shadowRoot.replaceChildren();
   const inner=document.createElement('eddie-tv-remote-07');
   inner.setConfig(cfg);this.shadowRoot.append(inner);this.inner=inner;this.sig=next;
  }
  this.picker(this.inner.$('h2'),id);
  this.inner.hass=this.h;
 }
}
customElements.define(tag,RoomCard);
window.customCards=window.customCards||[];
window.customCards.push({type:tag,name:'Eddie TV',description:'Room remote with app shortcuts and wake history',preview:true});

})();
