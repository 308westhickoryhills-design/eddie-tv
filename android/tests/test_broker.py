# Run inside pilot with freshly compiled Java classes on CLASSPATH.
import asyncio,json,subprocess,tempfile
from pwdlib import PasswordHash
from amqtt.broker import Broker
import paho.mqtt.client as mqtt
events=[]
async def wait(predicate):
    for n in range(180):
        if predicate():return
        await asyncio.sleep(.1)
    raise TimeoutError(str([a for a,b in events][-15:]))
async def run():
    credentials=tempfile.NamedTemporaryFile(mode="w")
    credentials.write("pilot:"+PasswordHash.recommended().hash("probe")+"\n")
    credentials.flush()
    conf={'listeners':{'default':{'type':'tcp','bind':'127.0.0.1:18887'}},'plugins':{'amqtt.plugins.authentication.FileAuthPlugin':{'password_file':credentials.name}}}
    async def boot():
        broker=Broker(conf);await broker.start()
        c=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        c.on_connect=lambda client,*args:client.subscribe('#',1)
        c.on_message=lambda x,y,msg:events.append((msg.topic,msg.payload.decode()))
        c.username_pw_set('pilot','probe')
        c.connect('127.0.0.1',18887);c.loop_start()
        await wait(c.is_connected);await asyncio.sleep(.3)
        return broker,c
    broker,c=await boot()
    base='eddie_tv/probe/'
    def count(name):return sum(k==base+name for k,v in events)
    def configs():return {k:json.loads(v) for k,v in events if k.endswith('/config')}
    proc=subprocess.Popen(['java','home.eddie.tv.pilot.Probe'],stdin=subprocess.PIPE)
    try:
        await wait(lambda:count('apps')>0)
        assert len(configs())==17 and (base+'availability','online') in events
        assert len({o['unique_id'] for o in configs().values()})==17
        state=json.loads(next(v for k,v in events if k==base+'state'))
        assert state['agent']=='0.13.0' and state['drop']=='None' and state['reconnects']==0 and state['session']>=0 and state['reboot']=='Locked'
        assert [x['payload_press'] for x in configs().values() if 'command_topic' in x]==['REFRESH']
        assert all(x['device']['sw_version']=='0.13.0' for x in configs().values())
        assert state["launcher"]=="Eddie TV" and state["shortcuts"]=="Connected"
        assert {"Default launcher","Remote shortcuts"}<={v["name"] for v in configs().values()}
        assert state['ram']==605 and 'inventory' not in state
        assert json.loads(next(v for k,v in events if k==base+'apps'))['packages']['com.netflix.ninja']=='Netflix'
        print("PASS discovery, distinct IDs, online, state and inventory",flush=True)
        c.publish(base+'refresh','REBOOT');await asyncio.sleep(3.5);assert count('state')==1
        c.publish(base+'refresh','REFRESH');await wait(lambda:count('state')==2)
        print("PASS ignored unknown command and accepted refresh",flush=True)
        topic='eddie_tv/probe/restart_request'
        assert not any(k==topic for k,v in events)
        app_topic="eddie_tv/probe/apps_request"
        assert not any(k==app_topic for k,v in events)
        shortcut='eddie_tv/probe/shortcut_request'
        assert not any(k==shortcut for k,v in events)
        proc.stdin.write(b'S');proc.stdin.flush()
        await wait(lambda:(shortcut,'CHECK_SHORTCUT_APPROVAL') in events)
        proc.stdin.write(b'A');proc.stdin.flush()
        await wait(lambda:(app_topic,"CHECK_APP_APPROVAL") in events)
        assert not any(k==topic for k,v in events)
        proc.stdin.write(b'X');proc.stdin.flush()
        await wait(lambda:(topic,"CHECK_LOCAL_APPROVAL") in events)
        c.unsubscribe('#');await asyncio.sleep(.3);c.subscribe('#',1);await asyncio.sleep(.65)
        assert sum(k==shortcut for k,v in events)==1
        print("PASS shortcut request and no retained delivery",flush=True)
        assert sum(k==topic for k,v in events)==1
        assert sum(k==app_topic for k,v in events)==1
        print("PASS app request, separate topic, no retained delivery and two new diagnostic sensors",flush=True)
        print("PASS outgoing reboot check only on demand, no retained delivery",flush=True)
        events.clear();c.publish('homeassistant/status','online')
        await wait(lambda:count('state') and len(configs())==17)
        print("PASS HA birth reannouncement",flush=True)
        c.disconnect();c.loop_stop();await broker.shutdown();await asyncio.sleep(2)
        events.clear();broker,c=await boot()
        c.publish('homeassistant/status','online')
        await wait(lambda:count('state') and len(configs())==17)
        state=json.loads(next(v for k,v in events if k==base+'state'))
        assert state['reconnects']>=1
        print("PASS broker restart, reconnect and resubscribe",flush=True)
        proc.stdin.close();await wait(lambda:(base+'availability','offline') in events)
        await wait(lambda:proc.poll()!=None);assert proc.returncode==0
        print('PASS clean offline',flush=True)
        events.clear()
        proc=subprocess.Popen(['java','home.eddie.tv.pilot.Probe'],stdin=subprocess.PIPE)
        await wait(lambda:count('state')>0)
        proc.kill()
        await wait(lambda:(base+'availability','offline') in events)
        print('PASS last will after abrupt termination',flush=True)
    finally:
        if proc.poll()==None:proc.kill()
        c.disconnect();c.loop_stop();await broker.shutdown()
asyncio.run(run())
