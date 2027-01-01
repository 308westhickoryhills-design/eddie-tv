package home.eddie.tv.pilot;

/** A successful MQTT delivery alone cannot reboot the TV. Grants live only in RAM. */
final class RestartGate {
    static final long WINDOW=20000;
    static final String TOPIC="eddie_tv/media_room/restart_request";
    static final String PAYLOAD="CHECK_LOCAL_APPROVAL";
    private boolean restart,pending;
    private long requested;
    private String result="No test yet";
    synchronized boolean open(boolean doRestart,long now){
        expire(now);
        if(pending)return false;
        pending=true;requested=now;restart=doRestart;
        result="Waiting for Home Assistant…";
        return true;
    }
    private void expire(long now){
        if(pending&&(now<requested||now-requested>=WINDOW)){
            pending=false;result="Timed out · check the HA automation and ADB";
        }
    }
    synchronized void cancel(String reason){
        if(pending){pending=false;result=reason;}
    }
    synchronized boolean pending(long now){expire(now);return pending;}
    synchronized String status(long now){expire(now);return result;}
    synchronized String claim(int uid,long now){
        if(uid!=2000||!pending(now))return "NO_APPROVAL";
        pending=false;
        result=restart?"ADB received approval · awaiting restart":"Test passed · MQTT and ADB reached this device";
        return restart?"ETV_RESTART_ONCE":"ETV_TEST_OK";
    }
}
