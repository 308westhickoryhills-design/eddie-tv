"""Run with python Test.py from this folder. Needs PyYAML, Playwright and Chromium. No network."""
import os,pathlib,yaml
from playwright.sync_api import sync_playwright
cfg=yaml.safe_load(pathlib.Path('Card.yaml').read_text())
remote,ble,adb=cfg['remote'],cfg['wake_button'],cfg['adb_entity']
assert remote=='remote.test_room_remote' and ble=='button.test_node_wake_xiaomi_ble' and adb=='media_player.test_room_box'
with sync_playwright() as lib:
    br=lib.chromium.launch(executable_path=os.getenv('CHROME'))
    p=br.new_page(viewport={'width':420,'height':1200})
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.set_content('<body style="background:#e5e8ef;margin:10px"><eddie-tv-remote-07></eddie-tv-remote-07></body>')
    ev=p.evaluate
    ev("""()=>{customElements.define('eddie-tv',class extends HTMLElement{});customElements.define('ha-icon',class extends HTMLElement{connectedCallback(){this.textContent=({power:'⏻','chevron-up':'▲','chevron-down':'▼','chevron-left':'◀','chevron-right':'▶',home:'⌂',menu:'☰','arrow-left':'←',rewind:'◀◀','play-pause':'▶Ⅱ',stop:'■','fast-forward':'▶▶','volume-minus':'−','volume-plus':'+','volume-mute':'×',television:'▣',youtube:'▶',spotify:'◉'})[this.getAttribute('icon').slice(4)]||''}})}""")
    if os.getenv("ICON_PATHS"):
        import json
        ev('''paths=>{customElements.get("ha-icon").prototype.paint=function(){
            const icon=paths[this.getAttribute('icon')];
            if(icon)this.innerHTML='<svg style="display:block;width:var(--mdc-icon-size);height:var(--mdc-icon-size)" viewBox="0 0 24 24"><path fill="currentColor" d="'+icon+'"></path></svg>'
        }}''',json.loads(pathlib.Path(os.environ['ICON_PATHS']).read_text()))
    for i in range(2):p.add_script_tag(path='../custom_components/eddie_tv/www/room.js')
    ev("""(cfg)=>{
    const card=document.querySelector('eddie-tv-remote-07');
    window.cfg=cfg;window.card=card;window.calls=[];window.now=Date.now();Date.now=()=>now;
    window.h={states:{},entities:{},devices:{},callService:async(d,s,v)=>{calls.push([d,s,v]);if(window.fail)throw Error('simulated failure')},callWS:async(v)=>({response:{box:'Test OK'}})};
    window.state=(id,state,attributes={})=>{h.states[id]={state,attributes};card.hass=h};
    window.remote=(s,app)=>state(cfg.remote,s,{current_activity:app});
    window.$=s=>card.shadowRoot.querySelector(s);
    window.tap=s=>$(s).click();window.jump=t=>{now+=t;card.update()};
    card.setConfig(cfg);remote('unavailable');state(cfg.wake_button,'unknown');state(cfg.adb_entity,'unavailable');
    }""",cfg)
    def ok(js):
        assert ev(js),js
    ok("calls.length===0 && !$('#power').disabled && $('#ok').disabled && $('#restart').disabled")
    ev("tap('#power'); tap('#power');jump(3200)")
    assert ev("calls")==[['button','press',{'entity_id':ble}]]
    ev("remote('off');jump(3000);remote('on');jump(1000);remote('unavailable');jump(1800)")
    ok("calls.length===1")
    ev("remote('on');jump(2001)")
    assert ev('calls[1]')==['remote','turn_on',{'entity_id':remote,'activity':'eddietv://launch/room'}]
    ev("jump(5000);remote('on','com.netflix.ninja');state(cfg.adb_entity,'playing')")
    ok("calls.length===2 && !$('#ok').disabled && $('#state').textContent==='Netflix'")
    if os.getenv("ICON_PATHS"):ev("card.shadowRoot.querySelectorAll('ha-icon').forEach(i=>i.paint())")
    for w in [280,320,390,540]:
        p.set_viewport_size({'width':w,'height':1300})
        ok("$('ha-card').scrollWidth<=$('ha-card').clientWidth+1")
        if w==390:p.locator('eddie-tv-remote-07').screenshot(path='preview.png')
    ev("tap('#ok');$('input').value='hello test';tap('#send')")
    ok("calls[2][2].command==='DPAD_CENTER' && calls[3][2].command==='text:hello test' && !$('input').value")
    ev("for(let b of card.shadowRoot.querySelectorAll('#apps button'))b.click()")
    ok("calls.slice(4).length===12 && calls.slice(4).every(c=>c[0]==='remote'&& c[1]==='turn_on' && c[2].activity)")
    ev("calls=[];tap('#power');tap('#power');remote('off');jump(5000)")
    assert ev('calls')==[['remote','turn_off',{'entity_id':remote}]]
    ev("state(cfg.wake_button,'unavailable')")
    ok("!$('#power').disabled && $('#state').textContent.includes('network wake')")
    ev("state(cfg.adb_entity,'unavailable');calls=[];tap('#power');tap('#power')")
    ev("remote('unavailable');state(cfg.wake_button,'unknown');jump(12500);jump(80000)")
    assert ev('calls')==[['remote','turn_on',{'entity_id':remote}]]
    ev("calls=[];remote('off');tap('#power')")
    ev("jump(12500);jump(80000)")
    assert ev('calls')==[['remote','turn_on',{'entity_id':remote}]]
    ok("$('#history').textContent.includes('network wake') && !$('#history').textContent.includes('BLE')")
    ev("calls=[];remote('unknown');tap('#power')")
    ok("$('#power').disabled && calls.length===0")
    ev("state(cfg.wake_button,'unavailable');remote('unavailable');tap('#power')")
    ok("$('#power').disabled && calls.length===0")
    ev("state(cfg.wake_button,'unknown');remote('unavailable');tap('#power');jump(91000)")
    ok("$('#notice').textContent.includes('timed out')&&!$('#power').disabled")
    ev("window.fail=true;tap('#power')")
    ok("$('#notice').textContent.includes('failure')&&!$('#power').disabled")
    ev("window.fail=false;state(cfg.adb_entity,'idle');remote('on');calls=[];$('details').open=true;state('sensor.eddie_tv_xiaomi_uptime','425',{unit_of_measurement:'s'});state('button.eddie_tv_xiaomi_refresh_diagnostics','unknown');jump(11000)")
    ok("$('dl').textContent.includes('7m 5s') && !$('#refresh').disabled")
    ev("tap('#refresh');tap('#check')")
    ok("$('#result').textContent==='Test OK' && calls[0][2].entity_id==='button.eddie_tv_xiaomi_refresh_diagnostics'")
    ev("calls=[];tap('#restart');tap('#cancel');tap('#yes')")
    ok("calls.length===0")
    ev("tap('#restart');tap('#yes');tap('#yes');jump(1000)")
    assert ev('calls')==[['androidtv','adb_command',{'entity_id':adb,'command':'svc power reboot'}]]
    ev("remote('unavailable');state(cfg.adb_entity,'unavailable');jump(15000);remote('on');state(cfg.adb_entity,'playing');jump(3500)")
    ok("!card.phase && calls.length===1")
    ev("calls=[];remote('unavailable');tap('#power')")
    ev("remote('on','home.eddie.tv.pilot');jump(2500);jump(2500)")
    ok("calls.length===1 && !card.phase")
    ev("card.setConfig({...cfg,auto_launch:false});remote('off');tap('#power')")
    ev("remote('on');jump(3000);jump(3000)")
    ok("calls.length===2&&!card.phase")
    ev("card.setConfig({...cfg,wake_script:'script.eddie_tv_media_room_wake'});state('script.eddie_tv_media_room_wake','off');remote('unavailable');tap('#power')")
    ev("remote('on');jump(3000);jump(3000)")
    ok("calls.length===3 && calls[2][0]==='script' && calls[2][1]==='turn_on'")
    ev("card.setConfig(cfg);state('sensor.other_eddie_tv_xiaomi_uptime','14');$('details').open=true;jump(20000)")
    ok("$('dl').textContent.includes('Set mqtt_uptime')")
    ev("card.setConfig({...cfg,mqtt_uptime:'sensor.eddie_tv_xiaomi_uptime'});$('details').open=true;jump(20000)")
    ok("$('dl').textContent.includes('7m 5s')")
    ev("remote('unavailable');tap('#power');card.remove();remote('on');jump(5000)")
    ok("!card.phase && calls.length===4")
    # One lost wake. No extra press before 12 s or beyond the one retry.
    ev("""()=>{document.body.append(card);card.setConfig(cfg);calls=[];state(cfg.adb_entity,'unavailable');remote('unavailable');tap('#power')}""")
    ev("jump(11999);tap('#power')")
    ok("calls.length===1")
    ev("jump(1);tap('#power');jump(15000);jump(15000)")
    assert ev('calls')==[['button','press',{'entity_id':ble}]]*2
    ev("remote('on');jump(2200);jump(2000)")
    ok("!card.phase && calls.length===3 && calls[2][2].activity==='eddietv://launch/room' && $('#history').textContent.includes('BLE request 2')")
    # Distinct suppression cases. The change may be transient and still suppress retry.
    for change in ["state(cfg.adb_entity,'idle');state(cfg.adb_entity,'unavailable')",
                   "remote('off');remote('unavailable')", "h.connected=false",
                   "state(cfg.wake_button,'unavailable')","jump(20000)",
                   "remote('on');remote('unavailable')",
                   "state('sensor.eddie_tv_xiaomi_uptime','8100')"]:
        ev("""()=>{h.connected=true;card.setConfig({...cfg,mqtt_uptime:'sensor.eddie_tv_xiaomi_uptime'});
        calls=[];remote('unavailable');state(cfg.wake_button,'unknown');state(cfg.adb_entity,'unavailable');tap('#power')}""")
        ev(change+";jump(12500);jump(20000)")
        assert len(ev('calls'))==1,change
    ev("jump(91000)")
    ok("$('#notice').textContent.includes('Some activity seen')")
    for option in ["wake_retry:false","wake_script:'script.eddie_tv_media_room_wake'"]:
        ev("card.setConfig({...cfg,"+option+"});calls=[];remote('unavailable');tap('#power')")
        ev("jump(12100);jump(20000);jump(60000)")
        ok("calls.length===1 && !card.phase")
    ev("card.setConfig(cfg);calls=[];remote('unavailable');tap('#power')")
    ev("jump(12050);jump(62000);remote('on');jump(2001)")
    ok("calls.length===3 && calls[2][1]==='turn_on' && !card.phase")
    ev("card.setConfig(cfg);calls=[];remote('unavailable');tap('#power')")
    ev("jump(12100);jump(15000);jump(65000)")
    ok("calls.length===2 && !card.phase && $('#notice').textContent.includes('timed out')")
    ev("remote('on');state(cfg.adb_entity,'idle');calls=[];tap('#power');jump(12500);jump(9000)")
    ok("calls.length===1 && calls[0][1]==='turn_off'")
    ev("calls=[];tap('#restart');tap('#yes');jump(12500);jump(115000)")
    ok("calls.length===1 && calls[0][2].command==='svc power reboot'")
    # Test the actual bundled card, editor, optional ADB and history UI.
    ev("""()=>{
      window.roomId='sensor.eddie_tv_media_room_connection';
      window.link={room:'Media Room',eddie_tv_room:true,adb_provider:'androidtv',
        bindings:{...cfg,mqtt_uptime:'sensor.eddie_tv_xiaomi_uptime'},
        recent_wakes:[{at:'2026-12-27T19:10:00',requests:1,result:'connected',seconds:8.2},
        {at:'2026-12-27T17:25:00',requests:2,result:'connected',seconds:18.7},
        {at:'2026-12-26T20:25:00',requests:2,result:'unconfirmed',seconds:90}]};
      card.remove();calls=[];h.states[roomId]={state:'connected',attributes:link};
      window.shell=document.createElement('eddie-tv-room');document.body.append(shell);
      window.stub=shell.constructor.getStubConfig(h);shell.setConfig(stub);
      window.edit=shell.constructor.getConfigElement();edit.hass=h;edit.setConfig(stub);
      edit.addEventListener('config-changed',event=>window.selected=event.detail.config.entity);
      window.paint=()=>{shell.hass=h;window.live=shell.inner};
      window.q=k=>live.shadowRoot.querySelector(k);window.hit=k=>q(k).click();
      h.states[link.bindings.mqtt_uptime]={state:'8100',attributes:{unit_of_measurement:'s'}};
      h.states[cfg.remote]={state:'on',attributes:{current_activity:'com.netflix.ninja'}};
      h.states[cfg.adb_entity]={state:'idle',attributes:{}};
      paint();q('details').open=true;paint()
    }""")
    ok("stub.entity===roomId && edit.querySelector('select').value===roomId && calls.length===0")
    ok("q('#journal h3').textContent.includes('2 of 3') && q('#journal li.unknown').textContent.includes('Unconfirmed')")
    ok("window.customCards.filter(x=>x.type==='eddie-tv-room').length===1")
    for w in (280,320,390,540):
        p.set_viewport_size({'width':w,'height':1900})
        ok("q('ha-card').scrollWidth<=q('ha-card').clientWidth+1")
        if w==390:
            if os.getenv('ICON_PATHS'):ev("live.shadowRoot.querySelectorAll('ha-icon').forEach(i=>i.paint())")
            p.locator('eddie-tv-room').screenshot(path='diagnostics.png')
    ev("""h.states['sensor.bed']={state:'standby',attributes:{...link,room:'Bedroom'}};
         edit.hass=h;edit.querySelector('select').value='sensor.bed';
         edit.querySelector('select').dispatchEvent(new Event('change'))""")
    ok("selected==='sensor.bed' && !shell.constructor.getStubConfig(h).entity")
    ev("hit('#ok');paint()")
    ok("calls.length===1 && calls[0][2].entity_id===cfg.remote")
    ev("""calls=[];link.adb_provider='adb_mdns';h.callWS=async v=>{window.request=v;return {response:{response:{box:'Found it'}}}};
        paint();hit('#check')""")
    ok("request.domain==='adb_mdns' && q('#result').textContent==='Found it'")
    ev("hit('#restart');hit('#yes');hit('#yes')")
    ok("calls.length===1 && calls[0][0]==='adb_mdns' && calls[0][2].command==='svc power reboot'")
    ev("calls=[];link.adb_provider=null;paint()")
    ok("q('#restart').hidden && q('#check').hidden")
    ev("""link.adb_provider='androidtv';h.states[cfg.remote].state='unavailable';h.states[cfg.adb_entity].state='unavailable';
       paint();hit('#power')""")
    ev("""link.pending_presses=1;paint();now+=12500;paint()""")
    ok("calls.length===2 && calls.every(x=>x[0]==='button')")
    ev("h.states[roomId].state='unavailable';paint();now+=12000;paint()")
    ok("!live && calls.length===2 && !shell.shadowRoot.querySelector('button')")
    ev("h.states[roomId].state='waking';paint();hit('#power')")
    ok("calls.length===2 && q('#power').disabled")
    ev("link.pending_presses=0;paint();hit('#power')")
    ok("calls.length===3")
    ev("""calls=[];link.adb_provider='eddie_tv';link.direct={status:'offline',mqtt:'Subscribed'};h.states[cfg.remote].state='on';h.states[roomId].state='connected';paint();hit('#check')""")
    ok("request.domain==='eddie_tv' && request.service==='check' && request.service_data.entity_id===roomId && !request.service_data.command")
    ev("link.direct={status:'online',port:41234,mqtt:'Subscribed'};paint()")
    ev("h.user={is_admin:true};q('details').open=true;link.health={'Room health':'Monitoring'};paint();window.confirm=()=>false;hit('#agent')")
    ok("request.service==='check' && !q('#agent').hidden && q('dl').textContent.includes('Monitoring')")
    ev("h.states['sensor.eddie_tv_xiaomi_agent_version']={state:'0.13.0',attributes:{}};live.cached=null;paint()")
    ok("q('#homeAgent').textContent.includes('0.13.0 detected') && !q('#agent').hidden")
    ev("hit('#homeApply')")
    ok("request.service==='check'")
    ev("hit('#homeInspect')")
    ok("request.service==='launcher' && request.service_data.mode==='inspect' && request.service_data.entity_id===roomId")
    ev("window.confirm=()=>true;hit('#homePreview')")
    ok("request.service_data.mode==='preview' && request.service_data.confirm")
    ev("window.confirm=()=>false;hit('#check')")
    ev("link.direct.shortcut_updates=false;h.user.is_admin=false;paint()")
    ok("q('#shortcutPanel').hidden")
    ev("h.user.is_admin=true;paint();hit('#remember')")
    ok("request.service==='check' && !q('#shortcutPanel').hidden && q('#forget').hidden")
    ev("window.confirm=()=>true;hit('#remember')")
    ok("request.service==='shortcut_access' && request.service_data.entity_id===roomId && request.service_data.mode==='remember' && request.service_data.confirm")
    ev("link.direct.shortcut_updates=true;paint();hit('#inspectAccess')")
    ok("request.service_data.mode==='inspect' && !request.service_data.confirm && !q('#forget').hidden")
    ev("link.direct.status='offline';paint();hit('#forget')")
    ok("request.service_data.mode==='forget' && request.service_data.confirm && q('#remember').disabled")
    ev("link.direct.status='online';paint();hit('#agent')")
    ok("request.service==='install_agent' && request.service_data.entity_id===roomId && request.service_data.confirm")
    ev("hit('#restart');hit('#yes');hit('#yes')")
    ok("calls.length===1 && calls[0][0]==='eddie_tv' && calls[0][1]==='restart' && calls[0][2].confirm===true && calls[0][2].entity_id===roomId")
    # Change targets on the live card without changing the dashboard configuration.
    ev("""()=>{
      calls=[];link.adb_provider='androidtv';paint();
      window.pick=id=>{const m=shell.menu;m.value=id;m.dispatchEvent(new Event('change'));paint()};
      h.states['sensor.bed'].attributes={room:'Bedroom',eddie_tv_room:true,
        bindings:{remote:'remote.bed',wake_button:'button.bed'},adb_provider:'eddie_tv',direct:{status:'online'}};
      h.states['remote.bed']={state:'on',attributes:{}};
      h.states['button.bed']={state:'unknown',attributes:{}};
      paint();hit('#restart');q('input').value='private';pick('sensor.bed');
    }""")
    ok("calls.length===0 && q('#roomPicker').value==='sensor.bed' && !q('input').value && q('#confirm').hidden")
    for w in (280,390):
        p.set_viewport_size({'width':w,'height':1200})
        ok("q('ha-card').scrollWidth<=q('ha-card').clientWidth+1")
    ev("shell.setConfig(stub);paint();hit('#ok');hit('#check')")
    ok("calls[0][2].entity_id==='remote.bed' && request.service_data.entity_id==='sensor.bed'")
    ev("hit('#restart');hit('#yes')")
    ok("calls[1][1]==='restart' && calls[1][2].entity_id==='sensor.bed'")
    ev("pick(roomId);h.states['remote.bed'].state='off';pick('sensor.bed');hit('#power')")
    assert ev('calls.pop()')==['remote','turn_on',{'entity_id':'remote.bed'}]
    ev("pick(roomId);h.states['remote.bed'].state='unavailable';pick('sensor.bed');hit('#power')")
    ok("calls.length===3 && calls[2][2].entity_id==='button.bed'")
    ev("window.oldRemote=live;pick(roomId);now+=13000;paint();hit('#ok')")
    ok("!oldRemote.phase && calls.length===4 && calls[3][2].entity_id===cfg.remote")
    ev("pick('sensor.bed');delete h.states['sensor.bed'];paint()")
    ok("!live && shell.menu.value==='sensor.bed' && calls.length===4")
    ev("pick(roomId)")
    ok("live.c.remote===cfg.remote && shell.menu.value===roomId")
    ev("shell.remove()")
    ev("calls=[];card.setConfig({...cfg,wake_button:undefined});remote('off');tap('#power');jump(14000)")
    assert ev("calls")==[['remote','turn_on',{'entity_id':remote}]]
    assert not errors,errors
    print('Mock browser checks passed')
    br.close()
