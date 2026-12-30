package home.eddie.tv.pilot;

import android.accessibilityservice.AccessibilityService;
import android.content.*;
import android.accessibilityservice.AccessibilityServiceInfo;
import android.app.KeyguardManager;
import android.os.PowerManager;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.os.SystemClock;
import android.view.*;
import android.view.accessibility.AccessibilityEvent;
import android.widget.Toast;

/** Optional local filter. No screen queries, logs, networking or command channel. */
public final class Shortcut extends AccessibilityService {
    static final String TARGET=KeyRoute.TIVIMATE;
    static volatile boolean connected;
    static Center learning;
    final KeyRoute route=new KeyRoute();

    static SharedPreferences local(Context c){
        return c.getSharedPreferences("home_options",MODE_PRIVATE);
    }
    static final String HOME="override_home", PLUS="redirect_tvplus";
    static Shortcut live;
    static boolean filterSeen;
    static String report="No fallback used";
    final KeyRoute homes=new KeyRoute();
    private final Startup startup=new Startup();
    private final Handler timer=new Handler(Looper.getMainLooper());
    private final Runnable expired=()->cancelStartup("Skipped · no Google TV signal in 120s");
    private boolean listening;
    private final BroadcastReceiver screenOff=new BroadcastReceiver(){
        public void onReceive(Context c, Intent intent){
            if(Intent.ACTION_SCREEN_OFF.equals(intent.getAction()))cancelStartup("Skipped · screen off");
        }
    };
    static int bootNumber(Context c){
        try{return Settings.Global.getInt(c.getContentResolver(),Settings.Global.BOOT_COUNT,-1);}
        catch(RuntimeException unsupported){return -1;}
    }
    void summary(String s){local(this).edit().putString(Startup.STATUS,s).apply();}
    private void startWindow(){
        if(!enabled(this,Startup.ON)||startup.armed())return;
        if(Home.isDefault(this)){summary("Native Eddie Home · no redirect needed");return;}
        SharedPreferences prefs=local(this);
        int n=bootNumber(this),last=prefs.getInt(Startup.SEEN,-1);
        long now=SystemClock.elapsedRealtime();
        if(n<0){summary("Skipped · boot counter unavailable");return;}
        if(last==n)return;
        // Claim this boot before any side effect. A service rebind cannot re-arm it.
        prefs.edit().putInt(Startup.SEEN,n).apply();
        if(!Startup.eligible(true,last,n,now)){summary("Skipped · outside startup window");return;}
        startup.begin();
        try{
            registerReceiver(screenOff,new IntentFilter(Intent.ACTION_SCREEN_OFF));
            listening=true;
        }catch(RuntimeException error){
            startup.stop();summary("Skipped · screen guard unavailable");return;
        }
        summary("Waiting for Google TV");
        timer.postDelayed(expired,Startup.LIMIT-now);
    }
    private void releaseWindow(){
        timer.removeCallbacks(expired);
        if(listening){
            try{unregisterReceiver(screenOff);}catch(IllegalArgumentException ignored){}
            listening=false;
        }
    }
    private void cancelStartup(String why){
        if(!startup.stop())return;
        releaseWindow();summary(why);updateFilter();
    }
    static void cancelIfActive(String why){
        if(live!=null)live.cancelStartup(why);
    }
    private void googleEvent(AccessibilityEvent event){
        if(!startup.armed()||!enabled(this,Startup.ON))return;
        long now=SystemClock.elapsedRealtime();
        if(now>=Startup.LIMIT){expired.run();return;}
        int type=event.getEventType();
        if(type!=AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED&&
           type!=AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED)return;
        if(!startup.accept(String.valueOf(event.getPackageName()),String.valueOf(event.getClassName()),
            type==AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED,usable(),now,
            SystemClock.uptimeMillis()-event.getEventTime()))return;
        releaseWindow();updateFilter();
        long stamp=SystemClock.elapsedRealtime();
        summary("Launch requested · "+stamp/1000+"s after boot");
        try{
            startActivity(new Intent(this,Room.class).putExtra("startup_stamp",stamp)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP));
        }catch(RuntimeException denied){summary("Android refused startup");}
    }
    @Override protected void onServiceConnected(){
        super.onServiceConnected();
        live=this;connected=true;filterSeen=false;
        ShortcutGuard.connected(this);
        Agent.refreshShortcuts();
        startWindow();
        updateFilter();
    }
    static boolean enabled(Context c,String key){return local(c).getBoolean(key,false);}
    static void updateFilter(){
        if(live==null)return;
        try{
            AccessibilityServiceInfo info=live.getServiceInfo();
            if(info==null)return;
            info.flags|=AccessibilityServiceInfo.FLAG_REQUEST_FILTER_KEY_EVENTS;
            boolean atBoot=live.startup.armed(),tv=enabled(live,PLUS);
            info.packageNames=atBoot?(tv?new String[]{KeyRoute.TV_PLUS,Startup.GOOGLE}:
                new String[]{Startup.GOOGLE}):new String[]{KeyRoute.TV_PLUS};
            info.eventTypes=atBoot?(AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED|
                AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED):tv?AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED:0;
            live.setServiceInfo(info);
        }catch(RuntimeException denied){report="Android refused a service update";}
    }
    private void disconnected(){
        if(startup.stop())summary("Skipped · shortcut service disconnected");
        releaseWindow();
        if(live==this){connected=false;filterSeen=false;live=null;Agent.refreshShortcuts();}
    }
    private boolean usable(){
        PowerManager power=getSystemService(PowerManager.class);
        KeyguardManager lock=getSystemService(KeyguardManager.class);
        return power!=null&&power.isInteractive()&&lock!=null&&!lock.isKeyguardLocked();
    }
    @Override public boolean onUnbind(Intent i){disconnected();return super.onUnbind(i);}
    @Override public void onDestroy(){disconnected();super.onDestroy();}
    @Override public void onAccessibilityEvent(AccessibilityEvent event){
        if(event==null)return;
        if(startup.armed()&&Startup.GOOGLE.contentEquals(String.valueOf(event.getPackageName()))){
            googleEvent(event);return;
        }
        if(event.getEventType()!=AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED||
           !KeyRoute.TV_PLUS.contentEquals(String.valueOf(event.getPackageName()))||
           !enabled(this,PLUS)||!usable())return;
        cancelStartup("Skipped · Xiaomi TV+ opened");
        if(route.redirect(true, String.valueOf(event.getPackageName()), SystemClock.elapsedRealtime())){
            report=open(this)?"TV+ seen · TiviMate requested":"TV+ seen · TiviMate unavailable";
        }
    }
    @Override public void onInterrupt(){}

    static boolean open(Context c){
        try{
            Intent i=c.getPackageManager().getLeanbackLaunchIntentForPackage(TARGET);
            if(i==null)return false;
            c.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            return true;
        }catch(RuntimeException unavailable){return false;}
    }
    static boolean handle(Context c, KeyEvent e, KeyRoute seq){
        int code=e.getKeyCode();
        if(!KeyRoute.allowed(code)){
            if(learning!=null&&learning.hasWindowFocus()&&e.getAction()==KeyEvent.ACTION_DOWN&&
               e.getRepeatCount()==0&&code!=KeyEvent.KEYCODE_BACK){
                learning.unsupported("Key delivered, outside the TV shortcut list");
            }
            return false;
        }
        InputDevice device=e.getDevice();
        if(device==null||device.isVirtual()){
            if(learning!=null&&learning.hasWindowFocus())learning.unsupported("Virtual input. Try the physical remote");
            return false;
        }
        String key=KeyRoute.token(code,e.getScanCode(),device.getDescriptor());
        if(key.isEmpty())return false;
        boolean up=e.getAction()==KeyEvent.ACTION_UP;
        if(seq.takeTail(key,e.getDownTime(),up,e.getRepeatCount()))return true;
        if(e.getAction()!=KeyEvent.ACTION_DOWN||e.getRepeatCount()!=0||!e.hasNoModifiers())return false;
        Center screen=learning;
        if(screen!=null&&screen.hasWindowFocus()){
            screen.found(key,KeyEvent.keyCodeToString(code),device.getName());
        }else{
            if(!key.equals(local(c).getString("shortcut","")))return false;
            if(!open(c)){
                Toast.makeText(c,"TiviMate unavailable",Toast.LENGTH_SHORT).show();
                return false;
            }
        }
        seq.claim(key,e.getDownTime());
        return true;
    }
    @Override protected boolean onKeyEvent(KeyEvent e){
        if(startup.armed()&&e.getAction()==KeyEvent.ACTION_DOWN)
            cancelStartup("Skipped · remote used");
        if(e.getKeyCode()==KeyEvent.KEYCODE_DPAD_CENTER||e.getKeyCode()==KeyEvent.KEYCODE_DPAD_DOWN||
                e.getKeyCode()==KeyEvent.KEYCODE_DPAD_UP||e.getKeyCode()==KeyEvent.KEYCODE_ENTER)filterSeen=true;
        if(e.getKeyCode()==KeyEvent.KEYCODE_HOME){
            String key="home/"+e.getDeviceId();
            boolean up=e.getAction()==KeyEvent.ACTION_UP;
            if(homes.takeTail(key,e.getDownTime(),up,e.getRepeatCount()))return true;
            if(Home.isDefault(this))return false;
            if(!KeyRoute.home(enabled(this,HOME),e.getKeyCode(),
                    e.getAction()==KeyEvent.ACTION_DOWN&&e.getRepeatCount()==0,!e.hasNoModifiers())||!usable())return false;
            try{
                startActivity(new Intent(this,Room.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|
                    Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP));
                homes.claim(key,e.getDownTime());
                report="Home key seen · Eddie TV requested";
                return true;
            }catch(RuntimeException failure){report="Android refused Home shortcut";return false;}
        }
        return handle(this,e,route);
    }
}
