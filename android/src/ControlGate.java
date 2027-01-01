package home.eddie.tv.pilot;

/** No command strings cross MQTT. Each validated token names one fixed HA branch. */
final class ControlGate {
    static final String TOPIC="eddie_tv/media_room/apps_request", PAYLOAD="CHECK_APP_APPROVAL";
    static final String[] IDS={"com.mitv.tvhome.atv","com.mitv.gallery","com.google.android.play.games","com.instagram.airwave"};
    static final String[] NAMES={"PatchWall","Gallery","Play Games","Instagram"};
    static final String[] DETAILS={
        "The device’s alternate home screen. Its own recommendations and shortcuts may stop.",
        "The device’s photo viewer. Photo and slideshow shortcuts may stop.",
        "Games that use Play Games sign-in or achievements may be affected.",
        "Instagram’s TV app. Its shortcut and app links may stop."};
    static final int WAIT=1, SENT=2, PASS=3, DONE=4, FAILED=5;
    static final long TTL=20000;
    int state,previous,code,goal;
    long start;
    String pkg="",note="Test link checks Home Assistant without changing apps.";
    static int index(String pkg){
        for(int i=0;i<IDS.length;i++)if(IDS[i].equals(pkg))return i;
        return -1;
    }
    // Android package enabled setting values DEFAULT 0, ENABLED 1 and DISABLED_USER 3.
    static boolean canChange(String id,int current,boolean enabled,int original,boolean favorite,boolean nativeHome){
        if(index(id)<0)return false;
        if(!enabled)return current==3&&(original==0||original==1);
        return nativeHome&&!favorite&&(current==0||current==1);
    }
    synchronized boolean busy(){return state==WAIT||state==SENT;}
    synchronized boolean begin(String id,int current,boolean enabled,int original,boolean favorite,boolean nativeHome,long now){
        if(busy()||(!id.isEmpty()&&!canChange(id,current,enabled,original,favorite,nativeHome)))return false;
        pkg=id;previous=current;goal=enabled?3:original;code++;start=now;state=WAIT;
        note="Waiting for Home Assistant…";return true;
    }
    synchronized void tick(long now){
        if(busy()&&(now<start||now-start>=TTL)){
            note=state==SENT?"Change unverified. Reopen Manage apps to check.":"Timed out. Check MQTT and the HA automation.";
            state=FAILED;
        }
    }
    synchronized void cancel(int request,String why){
        if(code==request&&state==WAIT){state=FAILED;note=why;}
    }
    synchronized String take(int uid,long now,boolean permitted){
        tick(now);
        if(uid!=2000||state!=WAIT)return "NO_APPROVAL";
        if(!permitted){cancel(code,"State changed. Open Manage apps again.");return "NO_APPROVAL";}
        if(pkg.isEmpty()){state=PASS;note="Test passed. MQTT and ADB reached this device.";return "ETV_APPS_TEST";}
        state=SENT;note="ADB received the request. Checking Android…";
        return "ETV_APP_"+index(pkg)+(goal==3?"_OFF":goal==1?"_ON":"_DEFAULT");
    }
    synchronized boolean observe(int flag,boolean enabled,long now){
        tick(now);
        if(state!=SENT||flag!=goal||enabled!=(goal!=3))return false;
        state=DONE;
        note=NAMES[index(pkg)]+(enabled?" restored.":" disabled for this user.");
        return true;
    }
}
