package home.eddie.tv.pilot;
import android.content.*;
import android.app.*;
import android.os.SystemClock;
import android.provider.Settings;
import android.widget.Toast;

final class ShortcutGuard {
    private static final String OPT="recover_on_upgrade", BUILD="shortcut_build";
    static final ShortcutGate grant=new ShortcutGate();
    private static long current=-1;
    private static boolean updated;
    private static boolean requested;
    private static volatile String issue="";
    static synchronized String feedback(int uid, String reason){
        if(uid!=2000||Shortcut.connected||!grant.waiting(SystemClock.elapsedRealtime()))return "NO_APPROVAL";
        issue=reason;grant.cancel();return "ETV_NOTED";
    }
    static boolean opted(Context c){return Shortcut.enabled(c,OPT);}
    static long version(Context c){
        if(current<0)try{
            android.content.pm.PackageInfo info=c.getPackageManager().getPackageInfo(c.getPackageName(),0);
            current=info.getLongVersionCode();
            updated=info.lastUpdateTime>info.firstInstallTime;
        }
        catch(Exception ignored){return -1;}
        return current;
    }
    static boolean expected(Context c){
        SharedPreferences p=Shortcut.local(c);
        version(c);
        return updated||opted(c)||p.getBoolean(Shortcut.HOME,false)||p.getBoolean(Shortcut.PLUS,false)
            ||p.getBoolean(Startup.ON,false)||!p.getString("shortcut","").isEmpty()
            ||p.getBoolean("shortcut_seen",false);
    }
    static boolean listed(Context c){
        try{
            String value=Settings.Secure.getString(c.getContentResolver(),Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
            ComponentName own=new ComponentName(c,Shortcut.class);
            if(value!=null)for(String s:value.split(":"))
                if(own.equals(ComponentName.unflattenFromString(s)))return true;
        }catch(RuntimeException ignored){}
        return false;
    }
    static void connected(Context c){
        requested=false;issue="";grant.cancel();
        SharedPreferences.Editor e=Shortcut.local(c).edit().putBoolean("shortcut_seen",true);
        long build=version(c);
        if(opted(c)&&build>0)e.putLong(BUILD,build);
        e.apply();
    }
    static void setOpt(Context c,boolean on){
        grant.cancel();
        Shortcut.local(c).edit().putBoolean(OPT,on).putLong(BUILD,on?version(c):0).apply();
    }
    static void options(Center c){
        boolean on=opted(c);
        if(!on&&!Shortcut.connected){c.message("Connect Eddie TV shortcut in Accessibility first.");return;}
        new AlertDialog.Builder(c).setTitle(on?"Stop automatic repair?":"Restore after Eddie TV updates?")
            .setMessage(on?"You can still use the shortcut and repair it manually.":
                "After a newer Eddie TV build, allow one request to Home Assistant to restore Eddie TV shortcut if Android turned it off. It handles remote keys and can open TiviMate. Android may still require your approval. Turn this option off before disabling the shortcut yourself.")
            .setNegativeButton("Cancel",null).setPositiveButton(on?"Turn off":"Allow after updates",(d,w)->{
                if(!on&&!Shortcut.connected)return;
                setOpt(c,!on);c.draw();
            }).show();
    }
    static void attempt(Context c,boolean manual){
        if(Shortcut.connected)return;
        if(grant.waiting(SystemClock.elapsedRealtime())){
            if(manual)Toast.makeText(c,grant.progress(SystemClock.elapsedRealtime()),Toast.LENGTH_SHORT).show();
            return;
        }
        long v=version(c);
        SharedPreferences p=Shortcut.local(c);
        if(!manual&&!ShortcutGate.upgrade(opted(c),p.getLong(BUILD,0),v,false))return;
        Agent service=Agent.instance;
        Link link=service==null?null:service.active;
        if(link==null||!link.ready()){
            if(manual)Toast.makeText(c,"MQTT offline. Use Open Accessibility.",Toast.LENGTH_LONG).show();
            return;
        }
        // Record before publishing so an unconfirmed request cannot be repeated on restart.
        if(v>0&&opted(c)&&!p.edit().putLong(BUILD,v).commit()){
            issue="storage";return;
        }
        if(!grant.begin(SystemClock.elapsedRealtime()))return;
        issue="";requested=true;
        long token=grant.token();
        if(manual&&c instanceof Center)((Center)c).watchRepair(token);
        if(manual)Toast.makeText(c,"Checking TV shortcut with Home Assistant…",Toast.LENGTH_SHORT).show();
        new Thread(()->{
            if(!link.requestShortcut())sendFailed(token);
        },"EddieShortcut").start();
    }
    static synchronized void sendFailed(long token){
        if(grant.sendFailed(token,SystemClock.elapsedRealtime()))issue="send";
    }
    static String detail(Context c){
        String pending=grant.progress(SystemClock.elapsedRealtime());
        if(!pending.isEmpty())return pending;
        if("policy".equals(issue))return "Android approval needed · Select Check TV shortcut for instructions";
        if("storage".equals(issue))return "Could not save repair request · Check free storage";
        if("send".equals(issue))return "MQTT send failed · Check MQTT setup and retry";
        if("listed".equals(issue)||listed(c))return "Enabled but disconnected · In Accessibility, turn Eddie TV shortcut off and on";
        if(!Agent.connected())return "MQTT offline · Open Accessibility or check MQTT setup";
        if(requested)return "No connection after 20s · Check Last control in HA or open Accessibility";
        return "Local mode · Select Check TV shortcut or Accessibility";
    }
    static String label(Context c){
        if(grant.waiting(SystemClock.elapsedRealtime()))return "Checking Eddie TV shortcut with Home Assistant…";
        if("policy".equals(issue))return "Android needs approval   ·   Review Eddie TV access";
        if("listed".equals(issue))return "Shortcut enabled but disconnected   ·   Open Accessibility";
        if(!Agent.connected())return "TV shortcut disconnected   ·   MQTT offline   ·   Open settings";
        if("send".equals(issue))return "MQTT send failed · Check MQTT setup";
        if("storage".equals(issue))return "Repair not sent · Check free storage";
        if(requested)return "TV shortcut still disconnected   ·   Open Accessibility";
        return listed(c)?"TV shortcut enabled but disconnected   ·   Check settings":
            "Eddie TV shortcut is off   ·   Restore TV button";
    }
    static boolean needsReview(long token){
        return !Shortcut.connected&&"policy".equals(issue)&&grant.token()==token;
    }
    static void appInfo(Activity a){
        try{a.startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
            android.net.Uri.fromParts("package",a.getPackageName(),null)));}
        catch(RuntimeException noInfo){
            Toast.makeText(a,"Open Android Settings → Apps → Eddie TV Agent",Toast.LENGTH_LONG).show();
        }
    }
    static void show(Activity a){
        if("policy".equals(issue)){
            new AlertDialog.Builder(a).setTitle("Android needs your approval")
              .setMessage("Home Assistant could not confirm Android approval. In App info for Eddie TV Agent, look for More → Allow restricted settings. Review access for this app only. Then enable Eddie TV shortcut in Accessibility. If the option is missing, check Last control in Home Assistant.")
              .setNegativeButton("Cancel",null)
              .setPositiveButton("App info",(d,w)->appInfo(a))
              .setNeutralButton("Accessibility",(d,w)->openSettings(a)).show();
            return;
        }
        new AlertDialog.Builder(a).setTitle("TV button needs attention")
          .setMessage("The TiviMate shortcut is disconnected. Repair once asks Home Assistant to restore only Eddie TV shortcut. If Android needs approval, open Accessibility and enable Eddie TV shortcut. If it is already on, switch it off and back on.")
          .setNegativeButton("Cancel",null)
          .setNeutralButton("Open Accessibility",(d,w)->openSettings(a))
          .setPositiveButton("Repair once",(d,w)->attempt(a,true)).show();
    }
    static void openSettings(Activity a){
            try{a.startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));}
            catch(RuntimeException e){try{a.startActivity(new Intent(Settings.ACTION_SETTINGS));}
                catch(RuntimeException noSettings){Toast.makeText(a,"Open Android Settings → Accessibility",Toast.LENGTH_LONG).show();}}

    }
}
