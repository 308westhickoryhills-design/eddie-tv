package home.eddie.tv.pilot;

import android.app.AlertDialog;
import android.app.role.RoleManager;
import android.content.*;
import android.content.pm.*;
import android.os.*;
import android.provider.Settings;
import android.view.KeyEvent;
import android.widget.*;
import java.util.*;

public final class Center extends Tools {
    private final KeyRoute route=new KeyRoute();
    private final Handler ui=new Handler(Looper.getMainLooper());
    private TextView note,status;
    private long manualRepair=-1;
    void watchRepair(long token){manualRepair=token;}
    private String request="", lastIssue="";
    private final Runnable refresh=new Runnable(){
        @Override public void run(){
            if(status!=null){
                String state=Shortcut.connected?
                    (Shortcut.filterSeen?"Service connected · D-pad received":"Service connected · try D-pad")+"     /     "+Shortcut.report:
                    ShortcutGuard.detail(Center.this);
                if(!state.contentEquals(status.getText())){
                    status.setTextColor(Shortcut.connected?MINT:0xffffcd82);
                    status.setText(state);
                }
            }
            // Only open the review dialog for a repair started on this visible page.
            if(manualRepair>=0&&hasWindowFocus()&&!isFinishing()&&!isDestroyed()
                    &&!ShortcutGuard.grant.waiting(SystemClock.elapsedRealtime())){
                long token=manualRepair;
                manualRepair=-1;
                if(ShortcutGuard.needsReview(token))ShortcutGuard.show(Center.this);
            }
            ui.postDelayed(this,700);
        }
    };
    @Override protected void onResume(){super.onResume();ui.removeCallbacks(refresh);refresh.run();}
    @Override protected void onActivityResult(int id,int result,Intent data){
        super.onActivityResult(id,result,data);
        if(id==17)request=result==RESULT_OK?"Android approved request":"Android did not grant request";
    }
    private String roleStatus(){
        try{
            RoleManager roles=getSystemService(RoleManager.class);
            if(roles==null||!roles.isRoleAvailable(RoleManager.ROLE_HOME))return "Unavailable";
            return roles.isRoleHeld(RoleManager.ROLE_HOME)?"Granted":"Not held";
        }catch(RuntimeException e){return "Cannot read";}
    }
    void unsupported(String why){
        lastIssue=why;
        note.setText(why+" · waiting for a supported button");
    }
    private final Runnable expire=()->{
        stopLearning();
        note.setText(lastIssue.isEmpty()?"No TV key reached Eddie. If Xiaomi TV+ opens, try TV+ redirect.":lastIssue);
    };
    static boolean hidden(Context c,String id){
        return Shelf.canHide(id)&&Shortcut.local(c).getStringSet("hidden",Collections.emptySet()).contains(id);
    }
    static void manage(Tools from){
        PackageManager pm=from.getPackageManager();
        List<ResolveInfo> apps=new ArrayList<>(pm.queryIntentActivities(
            new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER),0));
        Collections.sort(apps,new ResolveInfo.DisplayNameComparator(pm));
        ArrayList<String> names=new ArrayList<>(),ids=new ArrayList<>();
        for(ResolveInfo r:apps){
            String id=r.activityInfo.packageName;
            if(id.equals(from.getPackageName())||!r.activityInfo.exported||ids.contains(id)||!Shelf.canHide(id))continue;
            ids.add(id);names.add(Shelf.visibilityLabel(id,r.loadLabel(pm).toString()));
        }
        SharedPreferences prefs=Shortcut.local(from);
        Set<String> hiding=new HashSet<>(prefs.getStringSet("hidden",Collections.emptySet()));
        boolean[] checked=new boolean[ids.size()];
        for(int i=0;i<checked.length;i++)checked[i]=hiding.contains(ids.get(i));
        new AlertDialog.Builder(from).setTitle("Check apps to hide in Eddie TV")
          .setMultiChoiceItems(names.toArray(new String[0]),checked,(d,i,on)->{
              if(on)hiding.add(ids.get(i));else hiding.remove(ids.get(i));
          }).setPositiveButton("Save",(d,i)->{
              prefs.edit().putStringSet("hidden",new HashSet<>(hiding)).apply();
              from.message("Visibility saved. Apps remain installed.");
              from.draw();
          }).setNegativeButton("Cancel",null).show();
    }
    private String resolve(){
        Intent i=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
        ResolveInfo r=getPackageManager().resolveActivity(i,PackageManager.MATCH_DEFAULT_ONLY);
        if(r==null||r.activityInfo==null||"android".equals(r.activityInfo.packageName))return "";
        return new ComponentName(r.activityInfo.packageName,r.activityInfo.name).flattenToShortString();
    }
    private void chooser(){
        for(String action:new String[]{Settings.ACTION_HOME_SETTINGS,Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS}){
            try{startActivity(new Intent(action));return;}catch(RuntimeException ignored){}
        }
        message("No Home picker on this firmware. Use the ADB instructions if supported.");
    }
    private void choose(){
        try{
            request="";
            ComponentName home=new ComponentName(this,Home.class);
            String current=resolve();
            if(!current.isEmpty()&&!current.startsWith(getPackageName()+"/")){
                Shortcut.local(this).edit().putString("previous",current).apply();
            }
            getPackageManager().setComponentEnabledSetting(home,
                PackageManager.COMPONENT_ENABLED_STATE_ENABLED,PackageManager.DONT_KILL_APP);
            draw();
            RoleManager role=getSystemService(RoleManager.class);
            if(role!=null&&role.isRoleAvailable(RoleManager.ROLE_HOME)){
                if(role.isRoleHeld(RoleManager.ROLE_HOME)){message("Eddie TV already holds Home.");return;}
                startActivityForResult(role.createRequestRoleIntent(RoleManager.ROLE_HOME),17);
            }else chooser();
        }catch(RuntimeException denied){chooser();}
    }
    private void hideCandidate(){
        String current=resolve();
        if(!current.startsWith(Startup.GOOGLE+"/")){
            message("Restore Google TV as Home first.");return;
        }
        try{
            getPackageManager().setComponentEnabledSetting(new ComponentName(this,Home.class),
                PackageManager.COMPONENT_ENABLED_STATE_DISABLED,PackageManager.DONT_KILL_APP);
            draw();
        }catch(RuntimeException e){message("Android denied this change.");}
    }
    private void accessibility(){
        new AlertDialog.Builder(this).setTitle("Use the remote shortcut across apps?")
          .setMessage("Android can deliver key events to Eddie TV shortcut. It can also open Eddie on Home or TiviMate on Xiaomi TV+ window changes if you turn those options on. No screen retrieval or typing history. Turn the service off in Accessibility at any time.")
          .setNegativeButton("Cancel",null)
          .setPositiveButton("Open settings",(d,w)->go(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))).show();
    }
    private void toggle(String id){
        boolean home=id.equals(Shortcut.HOME);
        SharedPreferences prefs=Shortcut.local(this);
        if(Shortcut.enabled(this,id)){
            prefs.edit().putBoolean(id,false).apply();Shortcut.updateFilter();draw();return;
        }
        if(!Shortcut.connected){message("Enable Eddie TV shortcut in Accessibility first.");return;}
        if(!home&&getPackageManager().getLeanbackLaunchIntentForPackage(Shortcut.TARGET)==null){
            message("No TiviMate launcher is available.");return;
        }
        AlertDialog dialog=new AlertDialog.Builder(this)
            .setTitle(home?"Route the Home button to Eddie TV?":"Redirect Xiaomi TV+ to TiviMate?")
            .setMessage(home?
             "Uses Accessibility for Home keys Android delivers. Applies to all remotes and can replace long-press Home. Does not change the default launcher or boot behavior. Turn off here to restore normal Home.":
             "When Xiaomi TV+ opens from any source, Eddie can respond to its window changes and open TiviMate. You may see Xiaomi TV+ briefly. Leave it installed. Turn off here to use Xiaomi TV+ again.")
            .setNegativeButton("Cancel",null).setPositiveButton("Turn on",(d,w)->{
                prefs.edit().putBoolean(id,true).apply();Shortcut.updateFilter();draw();
            }).create();
        dialog.show();dialog.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();
    }
    private void rebootOption(){
        SharedPreferences prefs=Shortcut.local(this);
        if(Shortcut.enabled(this,Startup.ON)){
            Shortcut.cancelIfActive("Off");
            prefs.edit().putBoolean(Startup.ON,false).putString(Startup.STATUS,"Off").apply();
            draw();return;
        }
        if(!Shortcut.connected){message("Enable Eddie TV shortcut under Accessibility first.");return;}
        int boot=Shortcut.bootNumber(this);
        if(boot<0){message("No Android boot counter. Startup stays off.");return;}
        AlertDialog d=new AlertDialog.Builder(this).setTitle("Open Eddie TV after a restart?")
            .setMessage("For up to two minutes after a reboot, the shortcut service checks for Google TV window events. It can open Eddie TV once. Google stays the default. No screen text is read. Use a remote button to cancel during startup.")
            .setNegativeButton("Cancel",null)
            .setPositiveButton("Turn on",(dialog,w)->{
                prefs.edit().putBoolean(Startup.ON,true).putInt(Startup.SEEN,boot)
                    .putString(Startup.STATUS,"Ready for next reboot").apply();
                draw();
            }).create();
        d.show();d.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();
    }
    @Override void controls(){
        SharedPreferences p=Shortcut.local(this);
        String current=resolve(), previous=p.getString("previous","");
        int component=getPackageManager().getComponentEnabledSetting(new ComponentName(this,Home.class));
        boolean candidate=component==PackageManager.COMPONENT_ENABLED_STATE_ENABLED||
              component==PackageManager.COMPONENT_ENABLED_STATE_DEFAULT;
        if(Home.isDefault(this))text("Native Eddie Home active · Home and reboot redirects paused",16,MINT);
        text("Home role     "+roleStatus()+"      /      "+(candidate?"Candidate enabled":"Candidate off")+
           (request.isEmpty()?"":"     /     "+request),15,MINT);
        text("Resolved Home     "+(current.isEmpty()?"No default reported":current),14,LIGHT);
        if(!previous.isEmpty())text("Saved previous Home     "+previous,14,MUTED);
        LinearLayout a=row();
        first=button(candidate?"Request Eddie Home":"Enable Eddie Home",v->choose());
        add(a,first,50);
        add(a,button("Home settings",v->chooser()),50);
        add(a,button("Remove Home option",v->hideCandidate()),50);
        status=text("",15,MINT);
        note=text("TiviMate     /     "+p.getString("key_title","No shortcut saved"),14,LIGHT);
        LinearLayout b=row();
        add(b,button("Test TiviMate",v->{if(!Shortcut.open(this))message("TiviMate unavailable");}),50);
        add(b,button("Accessibility",v->accessibility()),50);
        add(b,button("Learn TV button",v->learn()),50);
        add(b,button("Clear shortcut",v->{
            stopLearning();
            p.edit().remove("shortcut").remove("key_title").apply();
            note.setText("Shortcut cleared. Turn off the service in Accessibility if finished.");
        }),50);
        LinearLayout repair=row();
        add(repair,button("Restore after updates · "+(ShortcutGuard.opted(this)?"On":"Off"),v->ShortcutGuard.options(this)),48);
        add(repair,button("Check TV shortcut",v->{
            if(Shortcut.connected)message("Eddie TV shortcut connected");
            else ShortcutGuard.show(this);
        }),48);
        add(repair,button("App info",v->ShortcutGuard.appInfo(this)),48);
        text("Optional workarounds    /    Require Eddie TV shortcut in Accessibility",14,MUTED);
        LinearLayout options=row();
        add(options,button("Home shortcut · "+(Shortcut.enabled(this,Shortcut.HOME)?"On":"Off"),v->toggle(Shortcut.HOME)),48);
        add(options,button("TV+ redirect · "+(Shortcut.enabled(this,Shortcut.PLUS)?"On":"Off"),v->toggle(Shortcut.PLUS)),48);
        add(options,button("Check status",v->draw()),48);
        LinearLayout bootRow=row();
        add(bootRow,button("Open after reboot · "+(Shortcut.enabled(this,Startup.ON)?"On":"Off"),v->rebootOption()),49);
        add(bootRow,button("Startup result",v->new AlertDialog.Builder(this).setTitle("Open after reboot")
           .setMessage(p.getString(Startup.STATUS,"Off")+"\nAndroid boot "+Shortcut.bootNumber(this)+
             "    /    Last handled "+p.getInt(Startup.SEEN,-1)+"\nCheck Resolved Home for the current launcher.")
           .setPositiveButton("OK",null).show()),49);
        LinearLayout c=row();
        add(c,button("Manage apps",v->go(new Intent(this,Manager.class))),50);
        add(c,button("Android apps",v->go(new Intent(Settings.ACTION_MANAGE_APPLICATIONS_SETTINGS))),50);
        add(c,button("System settings",v->go(new Intent(Settings.ACTION_SETTINGS))),50);
    }
    private void learn(){

        stopLearning();
        lastIssue="";
        note.setText("Press the TV button once within 15 seconds. Back cancels.");
        Shortcut.learning=this;
        ui.postDelayed(expire,15000);
    }
    void found(String key,String name,String device){
        stopLearning();
        String label=name.replace("KEYCODE_","")+"  •  "+device;
        note.setText("Detected "+label);
        ui.post(()->{
            if(isFinishing()||isDestroyed()||!hasWindowFocus())return;
            AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Open TiviMate with this button?")
              .setMessage(label+"\nSave only for the physical TV button. Works in Eddie TV. Use Accessibility for other apps.")
              .setNegativeButton("Cancel",null)
              .setPositiveButton("Save",(d,w)->{
                 Shortcut.local(this).edit().putString("shortcut",key).putString("key_title",label).apply();
                 note.setText("Saved   •   "+label+"    →    TiviMate");
              }).create();
            dialog.show();dialog.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();
        });
    }
    private void stopLearning(){
        if(Shortcut.learning==this)Shortcut.learning=null;
        ui.removeCallbacks(expire);
    }
    @Override public boolean dispatchKeyEvent(KeyEvent event){
        if(Shortcut.learning==this&&event.getKeyCode()==KeyEvent.KEYCODE_BACK){
            if(event.getAction()==KeyEvent.ACTION_UP){stopLearning();note.setText("Learning canceled.");}
            return true;
        }
        return Shortcut.handle(this,event,route)||super.dispatchKeyEvent(event);
    }
    @Override protected void onPause(){manualRepair=-1;ui.removeCallbacks(refresh);stopLearning();super.onPause();}
}
