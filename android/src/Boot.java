package home.eddie.tv.pilot;
import android.content.*;
public class Boot extends BroadcastReceiver{
    public void onReceive(Context c,Intent i){
        String action=i.getAction();
        SharedPreferences p=Prefs.get(c);
        if((Intent.ACTION_BOOT_COMPLETED.equals(action)||Intent.ACTION_MY_PACKAGE_REPLACED.equals(action))
            && p.getBoolean("enabled",false)&&p.getBoolean("boot",false)){
            try{Agent.start(c);}catch(RuntimeException ex){Agent.state="Open MQTT setup to reconnect";}
        }
    }
}
