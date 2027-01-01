"""Run the ESPHome package's real lambdas with simulated NVS, radio and button."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from custom_components.eddie_tv.discovery import bluetooth, ready_value

pkg = yaml.safe_load((ROOT / "esphome/eddie-tv-wake.yaml").read_text())
boot, ready = pkg["esphome"]["on_boot"]
assert boot["priority"] > 1000 and ready["priority"] < 0
assert pkg["xiaomi_ble_wake"]["duration"] == "8s"
assert pkg["xiaomi_ble_wake"]["connectable"] is False
assert pkg["button"][0]["name"] == "Wake device 1"
assert pkg["text"][0]["name"] == "Eddie wake target"
assert pkg["text"][0]["optimistic"] is False
script = next(s for s in pkg["script"] if s["id"] == "wake_once")
assert script["mode"] == "single"
wake = script["then"][0]["if"]
assert wake["then"][1]["delay"] == "10s"
tv, remotes = bluetooth(
    "10:00:00:00:00:11\nBonded devices:\n C0:00:00:00:00:23 [ LE ] Xiaomi RC\n"
)
value = tv + "|" + remotes[0]
next_value = tv + "|C0:00:00:00:00:24"

# No device identifiers or network traffic. Test that HA and the device agree
# on the exact acknowledgement even after simulated flash reloads.
fixture = r"""
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <string>
#define id(x) x
using Record = std::array<uint64_t,2>;
Record nv{};
bool saved=false, writable=true, eddie_in_transition=false;
std::string eddie_active_pair;
unsigned eddie_wake_count=0;
struct Pref {
 bool load(Record *p) { if(!saved) return false; *p=nv; return true; }
 bool save(Record *p) { if(!writable) return false; nv=*p; saved=true; return true; }
};
struct Store {
 template<class T> Pref make_preference(uint32_t key,bool persist) {
   assert(persist && key==0x45545631u); return {};
 }
 bool sync(){return true;}
} storage, *global_preferences=&storage;
struct Entity { std::string state; void publish_state(std::string x){state=x;} } eddie_status, eddie_target, eddie_last;
struct Script { bool busy=false; int runs=0; bool is_running(){return busy;} void execute(){runs++;} } eddie_restart,wake_once;
struct Radio {bool active=true; bool is_active(){return active;} bool is_failed(){return false;}} eddie_radio;
struct BLE {
 uint64_t tv=0,remote=0; unsigned calls=0;
 static std::string mac(uint64_t n){
   char buf[18]; const char *digits="0123456789ABCDEF";
   for(int i=16;i>=0;i--){
     if(i%3==2)buf[i]=':';
     else {buf[i]=digits[n&15];n>>=4;}
   }
   buf[17]=0;return buf;
 }
 void set_tv_mac(uint64_t v){tv=v;}
 void set_remote_mac(uint64_t v){remote=v;}
 std::string tv_mac_str(){return mac(tv);}
 std::string remote_mac_str(){return mac(remote);}
 bool is_failed(){return false;}
 bool is_configured(){return tv&&remote;}
 void wake(){calls++;}
} eddie_ble;
void load_nv(){@load@}
void report(){@report@}
void configure(std::string x){@set@}
bool can_wake(){@can@}
void press(){@press@}
void finish(){@finish@}
void reboot(){
 eddie_in_transition=false;eddie_active_pair.clear();eddie_wake_count=0;
 eddie_ble=BLE{}; load_nv(); report();
}
int main(){
 const std::string value="@value@", other="@other@";
 reboot();assert(eddie_target.state=="Unassigned" && !can_wake());
 configure("short");configure(value+"x");configure(value.substr(0,17)+"|"+value.substr(0,17));
 configure("00:00:00:00:00:00|"+value.substr(18));
 configure("02:00:00:00:00:00|"+value.substr(18));
 configure("GG"+value.substr(2));configure(value.substr(0,17)+","+value.substr(18));
 assert(!saved && !eddie_restart.runs);
 writable=false;configure(value);assert(eddie_target.state=="Storage error"&&!saved);
 writable=true;configure(value);configure(other);
 assert(eddie_in_transition && !can_wake() && eddie_restart.runs==1);
 reboot();assert(eddie_target.state=="@ack@"&&can_wake());
 configure(value);assert(eddie_restart.runs==1);
 wake_once.busy=true;press();assert(eddie_last.state=="Unconfirmed");assert(eddie_ble.calls==1&&eddie_status.state=="Wake requested");
 configure(other);assert(eddie_restart.runs==1);finish();wake_once.busy=false;
 assert(eddie_status.state.find("Ready")==0 && eddie_wake_count==1);
 configure(other);assert(eddie_restart.runs==2 && !can_wake());
 reboot();assert(eddie_target.state=="@ack2@"&&can_wake());
 eddie_radio.active=false;reboot();assert(!can_wake()&&eddie_target.state=="BLE setup failed");
 eddie_radio.active=true;reboot();assert(can_wake());
 eddie_ble.remote++;report();assert(!can_wake()&&eddie_target.state=="BLE setup failed");
 nv[0]=nv[1];reboot();assert(!can_wake());
}
"""
for name, code in {
    "load": boot["then"][0]["lambda"],
    "report": ready["then"][-1]["lambda"],
    "set": pkg["text"][0]["set_action"][0]["lambda"],
    "can": wake["condition"]["lambda"],
    "press": wake["then"][0]["lambda"],
    "finish": wake["then"][2]["lambda"],
    "value": value,
    "other": next_value,
    "ack": ready_value(value),
    "ack2": ready_value(next_value),
}.items():
    fixture = fixture.replace("@" + name + "@", code)
with tempfile.TemporaryDirectory() as folder:
    exe = str(Path(folder) / "wake_test")
    subprocess.run(
        [os.getenv("CXX", "c++"), "-std=c++17", "-x", "c++", "-", "-o", exe],
        input=fixture,
        text=True,
        check=True,
    )
    subprocess.run([exe], check=True)
print(
    "PASS programmable wake, persistence, reassignment, HA acknowledgement and failure handling"
)

# Run the actual multi-slot lambdas using the same simulated radio.
multi = yaml.safe_load((ROOT / "esphome/eddie-tv-wake-3.yaml").read_text())
boot, ready = multi["esphome"]["on_boot"]
assert [b["name"] for b in multi["button"]] == [f"Wake device {n}" for n in (1, 2, 3)]
shared = (
    fixture.split("Record nv")[0]
    + r"""
#include <algorithm>
#include <cstring>
#include <map>
enum { ESP_RST_SW=3 };
int reason=0, active_slot=0;
bool busy=false,pending=false;
int esp_reset_reason(){return reason;}
std::array<std::string,3> pairs;
template<class T> struct Pref {
 uint32_t k;
 inline static std::map<uint32_t,T> data;
 bool load(T *p){if(!data.count(k))return false;*p=data[k];return true;}
 bool save(T *p){data[k]=*p;return true;}
};
struct Store {
 template<class T> Pref<T> make_preference(uint32_t k,bool){return {k};}
 bool sync(){return true;}
} storage, *global_preferences=&storage;
struct Entity {std::string state;void publish_state(std::string x){state=x;}};
Entity buffer[9], *eddie_status1=buffer,*eddie_status2=buffer+1,*eddie_status3=buffer+2,
 *eddie_target1=buffer+3,*eddie_target2=buffer+4,*eddie_target3=buffer+5,
 *eddie_last1=buffer+6,*eddie_last2=buffer+7,*eddie_last3=buffer+8;
void press(int);
struct Script {
 int runs=0;
 bool is_running(){return false;}
 void execute(){runs++;}
 void execute(int i){press(i);}
} eddie_restart,wake_once;
"""
    + "struct Radio"
    + fixture.split("struct Radio")[1].split("void load_nv")[0]
    + r"""
void load_nv(){@load@}
void report(){@report@}
void configure(int i,std::string x){@set@}
void press(int i){@press@}
void boot(int why=ESP_RST_SW){
 reason=why;active_slot=0;pairs={};busy=pending=false;
 eddie_ble=BLE{};load_nv();report();
}
int main(){
 boot();press(2);assert(!eddie_ble.calls && !busy);
 configure(0,"@value@");boot();assert(eddie_target1->state=="@ack@");
 configure(1,"@other@");boot();assert(eddie_target2->state=="@ack2@");
 configure(2,"10:00:00:00:00:13|C0:00:00:00:00:25");boot();
 assert(active_slot==2 && !eddie_ble.calls);
 press(0);assert(busy && !eddie_ble.calls);boot();
 assert(active_slot==0 && eddie_ble.calls==1 && pairs[0]=="@value@");
 boot();assert(!eddie_ble.calls);
 press(1);boot(1);assert(!eddie_ble.calls && active_slot==1);
 press(1);assert(eddie_ble.calls==1 && pairs[1]=="@other@");
 press(2);boot();assert(eddie_ble.calls==1 && eddie_ble.tv==0x100000000013ULL);
 boot();assert(!eddie_ble.calls);
}
"""
)
for name, code in {
    "load": boot["then"][0]["lambda"],
    "report": ready["then"][-1]["lambda"],
    "set": multi["script"][0]["then"][0]["lambda"],
    "press": multi["script"][-1]["then"][0]["lambda"],
    "value": value,
    "other": next_value,
    "ack": ready_value(value),
    "ack2": ready_value(next_value),
}.items():
    shared = shared.replace("@" + name + "@", code)
with tempfile.TemporaryDirectory() as folder:
    exe = str(Path(folder) / "shared_test")
    subprocess.run(
        [os.getenv("CXX", "c++"), "-std=c++17", "-x", "c++", "-", "-o", exe],
        input=shared,
        text=True,
        check=True,
    )
    subprocess.run([exe], check=True)
print(
    "PASS shared ESP32 slots, acknowledgements, switching, no replay after restart or power loss"
)
