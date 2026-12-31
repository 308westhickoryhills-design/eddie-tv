package home.eddie.tv.pilot;

import android.app.*;
import android.app.admin.DevicePolicyManager;
import android.content.*;
import android.content.pm.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import java.util.*;

/** Local D-pad interface. External links may only select a page. */
public class Tools extends Activity {
    static final int MINT=0xff7be7cd, LIGHT=0xfff0f5fb, MUTED=0xffb0c3d8, BG=0xff0c1622;
    LinearLayout page;
    boolean apps;
    String initialPackage;
    Button first;
    int dp(float x){return Math.round(getResources().getDisplayMetrics().density*x);}
    TextView text(String s,int size,int color){
        TextView t=new TextView(this);t.setText(s);t.setTextColor(color);t.setTextSize(size);
        t.setPadding(0,dp(3),0,dp(3));page.addView(t);return t;
    }
    void style(Button b,boolean focus){
        GradientDrawable d=new GradientDrawable();d.setCornerRadius(dp(10));
        d.setColor(focus?MINT:0xff1b3045);
        b.setBackground(d);b.setTextColor(focus?BG:b.isEnabled()?LIGHT:0xff93a5b4);
    }
    Button button(String name, View.OnClickListener click){
        Button b=new Button(this);b.setAllCaps(false);b.setTextSize(16);b.setText(name);
        b.setPadding(dp(10),dp(6),dp(10),dp(6));b.setOnClickListener(click);
        b.setOnFocusChangeListener((v,f)->style(b,f));style(b,false);
        b.setStateListAnimator(null);return b;
    }
    void add(LinearLayout row, Button b, int height){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,dp(height),1f);
        p.setMargins(dp(4),dp(4),dp(4),dp(4));row.addView(b,p);
    }
    LinearLayout row(){
        LinearLayout r=new LinearLayout(this);r.setOrientation(LinearLayout.HORIZONTAL);page.addView(r);return r;
    }
    @Override protected void onCreate(Bundle b){
        super.onCreate(b);
        apps=getIntent().getBooleanExtra("apps",false);
    }
    @Override protected void onResume(){
        super.onResume();
        draw();
    }
    void draw(){
        ScrollView frame=new ScrollView(this);frame.setBackgroundColor(BG);
        page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(40),dp(20),dp(40),dp(32));frame.addView(page);setContentView(frame);
        text("EDDIE TV    /    XIAOMI                                          0.13.0",15,MINT);
        text(this instanceof Center?"Home & remote":apps?"TV apps":"Device controls",27,LIGHT);
        first=null;
        if(!apps && !(this instanceof Center))
            text("Wireless debugging · "+Agent.wireless(this)+"     •     MQTT ID · "+Prefs.id(this),15,MINT);
        if(apps)showApps();else controls();
        if(first!=null)first.requestFocus();
    }
    void message(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
    void go(Intent i){
        try{startActivity(i);}catch(RuntimeException bad){message("Unavailable on this device");}
    }
    void showApps(){
        text("OK opens the app. Hold OK for Android app info. Back returns to the previous screen.",15,MUTED);
        PackageManager pm=getPackageManager();
        List<ResolveInfo> list=new ArrayList<>(pm.queryIntentActivities(
          new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER),0));
        Collections.sort(list,new ResolveInfo.DisplayNameComparator(pm));
        Set<String> packages=new HashSet<>();
        int count=0;
        LinearLayout line=null;
        for(ResolveInfo app:list){
            final String pkg=app.activityInfo.packageName;
            if(Center.hidden(this,pkg)||pkg.equals(getPackageName())||!app.activityInfo.exported||!packages.add(pkg))continue;
            if(count%4==0)line=row();
            final String title=app.loadLabel(pm).toString();
            Button b=button(title,v->{
                initialPackage=pkg;
                Intent i=pm.getLeanbackLaunchIntentForPackage(pkg);
                if(i!=null)go(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));else message("No longer available");
            });
            b.setMaxLines(2);
            try{
                android.graphics.drawable.Drawable icon=app.loadIcon(pm).mutate();
                icon.setBounds(0,0,dp(32),dp(32));b.setCompoundDrawables(null,icon,null,null);
                b.setCompoundDrawablePadding(dp(4));
            }catch(RuntimeException ignored){}
            b.setOnLongClickListener(v->{
                initialPackage=pkg;
                go(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.fromParts("package",pkg,null)));
                return true;
            });
            add(line,b,95);
            if(first==null||pkg.equals(initialPackage))first=b;
            count++;
        }
        if(count==0)text("No other leanback apps were found.",16,MUTED);
        while(count%4!=0){line.addView(new Space(this),new LinearLayout.LayoutParams(0,dp(95),1f));count++;}
    }
    private final KeyRoute localKeys=new KeyRoute();
    @Override public boolean dispatchKeyEvent(KeyEvent event){
        if(!(this instanceof Center)&&Shortcut.handle(this,event,localKeys))return true;
        return super.dispatchKeyEvent(event);
    }
    private TextView broker,route;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final Runnable update=new Runnable(){
        public void run(){
            if(broker==null||route==null)return;
            broker.setText("MQTT     "+Agent.state);
            route.setText("HA reboot     "+LocalCheck.gate.status(SystemClock.elapsedRealtime()));
            handler.postDelayed(this,600);
        }
    };
    @Override protected void onPause(){
        handler.removeCallbacks(update);
        if(route!=null)LocalCheck.gate.cancel("Canceled · left Device controls");
        super.onPause();
    }
    void controls(){
        DevicePolicyManager policy=getSystemService(DevicePolicyManager.class);
        ComponentName admin=new ComponentName(this,Admin.class);
        boolean feature=getPackageManager().hasSystemFeature(PackageManager.FEATURE_DEVICE_ADMIN);
        boolean owner=feature&&policy!=null&&policy.isDeviceOwnerApp(getPackageName());
        boolean active=feature&&policy!=null&&policy.isAdminActive(admin);
        text(owner?"Device Owner":"Standard mode",21,MINT);
        text("Android device administration     "+(feature?"Supported":"Unavailable")+
            "\nEddie administrator receiver     "+(active?"Active":"Inactive")+
            "\nAndroid setup completed     "+(Settings.Secure.getInt(getContentResolver(),"user_setup_complete",0)==1?"Yes":"No")+
            "\nVisible profiles including current user     "+getSystemService(UserManager.class).getUserProfiles().size(),16,LIGHT);
        broker=text("",16,MUTED);
        route=text("",15,MINT);
        handler.removeCallbacks(update);update.run();
        text(owner&&active?"Restart uses Android Device Owner.":"Reboot uses MQTT and the Media Room automation. Test the link first.",15,MUTED);
        LinearLayout r=row();
        first=button("TV apps",v->go(new Intent(this,Tools.class).putExtra("apps",true)));
        add(r,first,55);
        add(r,button("MQTT setup",v->go(new Intent(this,Setup.class))),55);
        add(r,button("Home & remote",v->go(new Intent(this,Center.class))),55);
        r=row();
        add(r,button("Android settings",v->go(new Intent(Settings.ACTION_SETTINGS))),52);
        add(r,button("Manage apps",v->go(new Intent(this,Manager.class))),52);
        Button restart=button("Reboot Xiaomi",v->{
            if(!owner&& !Agent.connected()){message("MQTT offline · check MQTT setup");return;}
            AlertDialog dialog=new AlertDialog.Builder(this)
              .setTitle("Restart this Xiaomi?")
              .setMessage((owner&&active?"Android":"Home Assistant via MQTT and ADB")+" will restart the box. Playback will stop. Stay on this page until the request reaches ADB.")
              .setNegativeButton("Cancel",null)
              .setPositiveButton("Restart",(d,w)->{
                  if(!owner||!active){message(Agent.check(true));return;}
                  if(!policy.isDeviceOwnerApp(getPackageName())||!policy.isAdminActive(admin)){message("Owner access changed");return;}
                  try{policy.reboot(admin);}catch(RuntimeException e){message("Android refused restart");}
              }).create();
            dialog.show();dialog.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();
        });
        add(r,restart,52);
        r=row();
        add(r,button("Test reboot link",v->message(Agent.check(false))),50);
        add(r,button("Diagnostics",v->go(new Intent(this,Main.class))),50);
    }
}
