package home.eddie.tv.pilot;
import android.app.*;
import android.app.admin.DevicePolicyManager;
import android.os.*;
import android.content.*;
import android.content.pm.*;
import android.hardware.display.DisplayManager;
import android.view.Display;
import org.json.JSONObject;
import java.util.concurrent.*;

public class Agent extends Service {
    // One transport at a time, even if the settings screen restarts the session.
    static final ExecutorService queue=Executors.newSingleThreadExecutor();
    static volatile String state="Stopped";
    volatile int revision;
    volatile Link active;
    static volatile Agent instance;
    static void refreshShortcuts(){
        Agent service=instance;
        Link link=service==null?null:service.active;
        if(link!=null)link.refresh=true;
    }
    static boolean connected(){
        Agent service=instance;
        Link link=service==null?null:service.active;
        return link!=null&&link.ready();
    }
    static String check(boolean reboot){
        Agent service=instance;
        Link link=service==null?null:service.active;
        if(link==null||!link.ready())return "MQTT offline · check MQTT setup";
        if(!LocalCheck.gate.open(reboot,SystemClock.elapsedRealtime()))return "Already waiting for ADB";
        new Thread(()->{
            if(!link.requestCheck())LocalCheck.gate.cancel("MQTT send failed · try again");
        },"EddieRequest").start();
        return reboot?"Restart requested":"Testing MQTT and ADB";
    }
    static void start(Context c){c.startForegroundService(new Intent(c,Agent.class));}
    @Override public IBinder onBind(Intent i){return null;}
    @Override public void onCreate(){
        super.onCreate();instance=this;
        getSystemService(NotificationManager.class).createNotificationChannel(
          new NotificationChannel("agent","Eddie TV status",NotificationManager.IMPORTANCE_LOW));
        startForeground(37,new Notification.Builder(this,"agent").setSmallIcon(android.R.drawable.stat_notify_sync)
          .setContentTitle("Eddie TV Agent").setContentText("Local MQTT monitoring enabled")
          .setOngoing(true).setContentIntent(PendingIntent.getActivity(this,0,new Intent(this,Setup.class),PendingIntent.FLAG_IMMUTABLE)).build());
    }
    public int onStartCommand(Intent i,int flags,int startId){
        final int rev=++revision;
        if(active!=null)active.stop();
        final SharedPreferences p=Prefs.get(this);
        if(!p.getBoolean("enabled",false)){stopSelf();return START_NOT_STICKY;}
        state="Starting…";
        queue.execute(()->{
            if(rev!=revision)return;
            try {
                boolean tls=p.getBoolean("tls",false);
                String uri=(tls?"ssl://":"tcp://")+p.getString("host","")+":"+p.getInt("port",1883);
                Link next=new Link(Prefs.id(this),uri,p.getString("user",""),Prefs.decrypt(p.getString("secret","")),p.getString("prefix","homeassistant"),
                    new Link.Host(){
                        public void status(String s){if(revision==rev)state=s;}
                        public JSONObject sample()throws Exception{return snapshot();}
                    });
                next.manufacturer=android.os.Build.MANUFACTURER; next.model=android.os.Build.MODEL;
                active=next;
                if(revision==rev)next.run();
            }catch(Exception e){if(rev==revision)state="Check stored credentials • "+e.getClass().getSimpleName();}
        });
        return START_STICKY;
    }
    public void onDestroy(){
        if(instance==this)instance=null;
        revision++;if(active!=null)active.stop();state="Stopped";super.onDestroy();
    }
    static String wireless(Context context){
        try{
            int mode=android.provider.Settings.Global.getInt(context.getContentResolver(),"adb_wifi_enabled",-1);
            return mode==1?"On":mode==0?"Off":"Unknown";
        }catch(RuntimeException e){return "Unknown";}
    }
    JSONObject snapshot()throws Exception{
        JSONObject j=new JSONObject().put("wireless",wireless(this));
        ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();getSystemService(ActivityManager.class).getMemoryInfo(m);
        j.put("ram",m.availMem>>20).put("storage",getFilesDir().getUsableSpace()>>20)
          .put("uptime",SystemClock.elapsedRealtime()/1000).put("build",Build.VERSION.INCREMENTAL);
        j.put("owner",getSystemService(DevicePolicyManager.class).isDeviceOwnerApp(getPackageName())?"Owner":"Standard");
        j.put("launcher",Home.isDefault(this)?"Eddie TV":"Other or unresolved");
        j.put("shortcuts",Shortcut.connected?"Connected":"Disconnected");
        j.put("pressure",m.lowMemory?"Low":"Normal");
        DevicePolicyManager policy=getSystemService(DevicePolicyManager.class);
        boolean allowed=policy!=null&&policy.isDeviceOwnerApp(getPackageName())&&policy.isAdminActive(new ComponentName(this,Admin.class));
        j.put("reboot",allowed?"Local confirmation":"HA via ADB · confirm on TV");
        String display="Unavailable";
        try{Display.Mode mode=getSystemService(DisplayManager.class).getDisplay(Display.DEFAULT_DISPLAY).getMode();
          display=Signal.mode(mode.getPhysicalWidth(),mode.getPhysicalHeight(),mode.getRefreshRate());
        }catch(RuntimeException ignored){}
        j.put("display",display);
        JSONObject apps=new JSONObject();PackageManager pm=getPackageManager();
        for(ResolveInfo info:pm.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER),0))
            apps.put(info.activityInfo.packageName,info.loadLabel(pm).toString());
        j.put("apps",apps.length());
        j.put("inventory",Prefs.get(this).getBoolean("inventory",false)?apps:new JSONObject());
        return j;
    }
}
