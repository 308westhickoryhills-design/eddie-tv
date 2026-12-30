package home.eddie.tv.pilot;

import android.app.AlertDialog;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;
import java.util.*;

/** TV-only app inventory, local layout and a short-lived, on-screen ADB request. */
public final class Manager extends Tools {
    static final ControlGate gate=new ControlGate();
    static final int PANEL=0xff142739,LOW=0xff1e3649,AMBER=0xffffc789;
    static final String[] TABS={"All","Favorites","Hidden","Optional","Disabled"};
    final Handler ui=new Handler(Looper.getMainLooper());
    final ArrayList<Entry> catalog=new ArrayList<>();
    final ArrayList<View> choices=new ArrayList<>();
    final View[] tabs=new View[TABS.length];
    FrameLayout root,detail;
    ScrollView list;
    TextView status,health;
    View selectedView;
    String selected="";
    int filter;
    float unit;
    SharedPreferences options,favorites;
    Shelf shelf;
    boolean home;
    static class Entry {
        String pkg,label,version;
        boolean enabled,hidden,favorite,system;
        int flag,index;
        ApplicationInfo info;
    }
    static SharedPreferences records(Context c){return c.getSharedPreferences("manager_history",0);}
    static int flag(Context c,String id){
        try{return c.getPackageManager().getApplicationEnabledSetting(id);}
        catch(RuntimeException ex){return -1;}
    }
    static boolean isFavorite(Context c,String pkg){
        String saved=c.getSharedPreferences("favorites",0).getString("order",null);
        return saved!=null&&Arrays.asList(saved.split(",",-1)).contains(pkg);
    }
    static ApplicationInfo info(Context c,String pkg)throws Exception{
        return c.getPackageManager().getApplicationInfo(pkg,PackageManager.MATCH_DISABLED_COMPONENTS);
    }
    static String claim(Context c,int uid){
        synchronized(gate){
            gate.tick(SystemClock.elapsedRealtime());
            if(uid!=2000||gate.state!=ControlGate.WAIT)return "NO_APPROVAL";
            String id=gate.pkg;
            boolean ok=id.isEmpty();
            if(!ok&&ControlGate.index(id)>=0){
                long token=Binder.clearCallingIdentity();
                try{
                    int current=flag(c,id),original=records(c).getInt(id,-1);
                    boolean enabled=info(c,id).enabled;
                    ok=current==gate.previous&&ControlGate.canChange(id,current,enabled,original,isFavorite(c,id),Home.isDefault(c))
                        &&gate.goal==(enabled?3:original);
                    if(ok&&enabled)ok=records(c).edit().putInt(id,current).commit();
                }catch(Exception unavailable){ok=false;}
                finally{Binder.restoreCallingIdentity(token);}
            }
            return gate.take(uid,SystemClock.elapsedRealtime(),ok);
        }
    }
    void inventory(){
        PackageManager pm=getPackageManager();
        catalog.clear();home=Home.isDefault(this);
        Set<String> names=new LinkedHashSet<>(),visible=new LinkedHashSet<>();
        Intent lean=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER);
        for(ResolveInfo r:pm.queryIntentActivities(lean,PackageManager.MATCH_DISABLED_COMPONENTS)){
            if(r.activityInfo.exported&&!r.activityInfo.packageName.equals(getPackageName()))names.add(r.activityInfo.packageName);
        }
        Collections.addAll(names,ControlGate.IDS);
        for(String id:names){
            try{
                ApplicationInfo a=info(this,id);
                Entry e=new Entry();e.pkg=id;e.index=ControlGate.index(id);e.info=a;
                e.enabled=a.enabled;e.flag=flag(this,id);e.hidden=Center.hidden(this,id);
                e.system=(a.flags&(ApplicationInfo.FLAG_SYSTEM|ApplicationInfo.FLAG_UPDATED_SYSTEM_APP))!=0;
                e.label=Shelf.visibilityLabel(id,String.valueOf(a.loadLabel(pm)));
                if(e.index>=0)e.label=ControlGate.NAMES[e.index];
                e.version=pm.getPackageInfo(id,PackageManager.MATCH_DISABLED_COMPONENTS).versionName;
                catalog.add(e);
                if(e.enabled&&!e.hidden&&pm.getLeanbackLaunchIntentForPackage(id)!=null)visible.add(id);
            }catch(Exception unavailable){/* Includes missing packages and inaccessible profiles. */}
        }
        Collections.sort(catalog,(x,y)->x.label.compareToIgnoreCase(y.label));
        shelf=new Shelf(favorites.getString("order",null),visible);
        for(Entry e:catalog)e.favorite=Arrays.asList(shelf.slots).contains(e.pkg);
    }
    boolean accept(Entry e,int tab){
        switch(tab){
            case 1:return e.favorite;
            case 2:return e.hidden;
            case 3:return e.index>=0;
            case 4:return !e.enabled;
            default:return true;
        }
    }
    int px(int n){return Math.round(n*unit);}
    void put(FrameLayout parent,View v,int x,int y,int w,int h){
        FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(px(w),px(h));
        p.leftMargin=px(x);p.topMargin=px(y);parent.addView(v,p);
    }
    GradientDrawable box(int fill,int edge){
        GradientDrawable bg=new GradientDrawable();bg.setCornerRadius(px(10));bg.setColor(fill);
        if(edge!=0)bg.setStroke(Math.max(1,px(1)),edge);
        return bg;
    }
    TextView label(String text,int size,int color){
        TextView v=new TextView(this);v.setText(text);v.setTextColor(color);
        v.setTextSize(TypedValue.COMPLEX_UNIT_PX,px(size));v.setGravity(Gravity.CENTER_VERTICAL);
        v.setSingleLine();v.setEllipsize(TextUtils.TruncateAt.END);v.setIncludeFontPadding(false);
        return v;
    }
    void paint(TextView v,boolean on,boolean active){
        v.setBackground(box(on?MINT:active?0xff244a55:LOW,on?LIGHT:active?MINT:0));
        v.setTextColor(on?BG:active?MINT:LIGHT);
    }
    TextView key(String name,View.OnClickListener action){
        TextView v=label(name,14,LIGHT);v.setGravity(Gravity.CENTER);v.setId(View.generateViewId());
        v.setTypeface(Typeface.DEFAULT_BOLD);v.setFocusable(true);v.setOnClickListener(action);
        v.setOnFocusChangeListener((a,on)->paint(v,on,false));paint(v,false,false);
        return v;
    }
    void act(String title,String body,String yes,Runnable action){
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle(title).setMessage(body)
            .setPositiveButton(yes,(d,w)->action.run()).setNegativeButton("Cancel",null).create();
        dialog.show();dialog.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();
    }
    void layoutOptions(){
        if(blocked())return;
        String date=records(this).getString("date","");
        String[] items=date.isEmpty()?new String[]{"Save current layout","Hide multiple apps"}:
            new String[]{"Save current layout","Hide multiple apps","Restore layout · "+date};
        new AlertDialog.Builder(this).setTitle("Favorites & hidden apps").setItems(items,(d,w)->{
            if(w==1){Center.manage(this);return;}
            if(w==0){
                act("Save layout?",date.isEmpty()?"Save your favorites and hidden apps on this box.":"Replace the layout saved "+date+"?",
                    "Save",()->{
                        SharedPreferences.Editor change=records(this).edit().putString("date",java.text.DateFormat.getDateTimeInstance(
                            java.text.DateFormat.MEDIUM,java.text.DateFormat.SHORT).format(new Date()))
                            .putStringSet("hidden",new HashSet<>(options.getStringSet("hidden",Collections.emptySet())))
                            .putString("order",favorites.getString("order",shelf.save()));
                        message(change.commit()?"Layout saved":"Could not save layout");
                    });
            }else{
                act("Restore layout?","Replace favorites and visibility with the saved layout. Disabled apps stay disabled.","Restore",()->{
                    SharedPreferences r=records(this);
                    favorites.edit().putString("order",r.getString("order",null)).apply();
                    options.edit().putStringSet("hidden",new HashSet<>(r.getStringSet("hidden",Collections.emptySet()))).apply();
                    filter=0;draw();message("Layout restored");
                });
            }
        }).setNegativeButton("Close",null).show();
    }
    void pin(Entry e){
        if(blocked())return;
        if(e.favorite){
            int pos=Arrays.asList(shelf.slots).indexOf(e.pkg);
            shelf.set(pos,"");saveOrder();return;
        }
        String[] slots=new String[Shelf.COUNT];
        for(int i=0;i<slots.length;i++){
            slots[i]=(i+1)+"     Empty";
            for(Entry app:catalog)if(shelf.slots[i].equals(app.pkg))slots[i]=(i+1)+"     "+app.label;
        }
        new AlertDialog.Builder(this).setTitle("Choose a slot for "+e.label).setItems(slots,(d,i)->{
            shelf.set(i,e.pkg);saveOrder();
        }).setNegativeButton("Cancel",null).show();
    }
    void saveOrder(){favorites.edit().putString("order",shelf.save()).apply();draw();}
    void toggleHidden(Entry e){
        if(blocked()||!Shelf.canHide(e.pkg))return;
        Set<String> set=new HashSet<>(options.getStringSet("hidden",Collections.emptySet()));
        if(e.hidden)set.remove(e.pkg);else set.add(e.pkg);
        options.edit().putStringSet("hidden",set).apply();draw();
    }
    void show(Entry e){
        if(detail==null)return;
        detail.removeAllViews();
        ImageView icon=new ImageView(this);
        try{icon.setImageDrawable(e.info.loadIcon(getPackageManager()));}catch(Exception ignored){}
        put(detail,icon,19,18,54,54);
        TextView name=label(e.label,22,LIGHT);name.setTypeface(Typeface.DEFAULT_BOLD);
        put(detail,name,87,14,401,32);
        put(detail,label((e.system?"Preinstalled":"Installed")+"   ·   "+(e.version==null?"Version unknown":"v"+e.version),13,MUTED),88,46,400,24);
        put(detail,label(e.pkg,13,MUTED),20,81,464,21);
        String state=!e.enabled?"Disabled":e.hidden?"Hidden in Eddie":e.favorite?"Favorite":"Visible";
        put(detail,label(state+"    /    "+(e.index<0?"Android changes protected":"Optional app"),14,e.enabled?MINT:AMBER),20,109,460,24);
        String why=e.index<0?"You can manage this tile in Eddie. System changes are unavailable here.":ControlGate.DETAILS[e.index];
        if(e.pkg.equals(KeyRoute.TV_PLUS))why="Keep Xiaomi TV+ enabled for the TV button redirect to TiviMate. Hiding the tile is fine.";
        if(e.pkg.equals("com.android.tv.settings")||e.pkg.equals("com.android.settings"))why="The cog always opens Android Settings, even when this tile is hidden.";
        boolean change=ControlGate.canChange(e.pkg,e.flag,e.enabled,records(this).getInt(e.pkg,-1),isFavorite(this,e.pkg)||e.favorite,home);
        if(e.index>=0&&!change){
            why=!e.enabled?"No saved Eddie change to restore. Check Android app info.":!home?"Confirm Eddie is the native launcher before disabling apps.":"Remove this app from Favorites before disabling it.";
        }
        TextView desc=label(why,14,MUTED);desc.setSingleLine(false);desc.setMaxLines(3);desc.setGravity(Gravity.TOP);
        put(detail,desc,20,140,460,63);
        choices.clear();
        if(e.enabled&&Shelf.canHide(e.pkg))choices.add(key(e.hidden?"Show in Eddie":"Hide in Eddie",v->toggleHidden(e)));
        if(e.enabled&&!e.hidden&&getPackageManager().getLeanbackLaunchIntentForPackage(e.pkg)!=null)
            choices.add(key(e.favorite?"Unpin favorite":"Add to favorites",v->pin(e)));
        if(e.enabled&&getPackageManager().getLeanbackLaunchIntentForPackage(e.pkg)!=null)
            choices.add(key("Launch",v->{if(!blocked()){Intent i=getPackageManager().getLeanbackLaunchIntentForPackage(e.pkg);
                if(i!=null)go(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));}}));
        choices.add(key("Android app info",v->{if(!blocked())go(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.fromParts("package",e.pkg,null)));}));
        if(change)choices.add(key(e.enabled?"Disable for this user":"Restore app",v->{
            if(blocked())return;
            act((e.enabled?"Disable ":"Restore ")+e.label+"?",e.pkg+"\n\n"+(e.enabled?
                ControlGate.DETAILS[e.index]+" The app will be unavailable across Android for user 0. Its data stays on the box. Restore it from Disabled.":
                "Restore the previous Android enabled setting. Eddie’s tile visibility stays as saved."),
                e.enabled?"Disable":"Restore",()->request(e));
        }));
        for(int i=0;i<choices.size();i++){
            View b=choices.get(i);
            put(detail,b,20+(i%2)*237,203+(i/2)*47,226,39);
            if(i%2==0&&selectedView!=null)b.setNextFocusLeftId(selectedView.getId());
        }
        if(selectedView!=null)selectedView.setNextFocusRightId(choices.get(0).getId());
    }
    boolean blocked(){if(!gate.busy())return false;message("Wait for the current request");return true;}
    void request(Entry e){
        Agent agent=Agent.instance;Link link=agent==null?null:agent.active;
        if(link==null||!link.ready()){message("MQTT offline. Check MQTT setup.");return;}
        String id=e==null?"":e.pkg;
        if(!gate.begin(id,e==null?0:e.flag,e==null||e.enabled,records(this).getInt(id,-1),
                e!=null&&(e.favorite||isFavorite(this,id)),home,SystemClock.elapsedRealtime())){
            message("Unavailable. Reopen Manage apps to refresh.");return;
        }
        final int serial=gate.code;
        new Thread(()->{if(!link.requestManager())gate.cancel(serial,"Could not reach the broker.");},"EddieAppCheck").start();
        poll();
    }
    private void poll(){
        ui.removeCallbacks(watch);
        boolean refresh=false;
        synchronized(gate){
            long now=SystemClock.elapsedRealtime();gate.tick(now);
            if(gate.state==ControlGate.SENT){
                try{
                    if(gate.observe(flag(this,gate.pkg),info(this,gate.pkg).enabled,now)){
                        if(gate.goal!=3)records(this).edit().remove(gate.pkg).apply();
                        refresh=true;
                    }
                }catch(Exception ignored){}
            }
            if(status!=null){status.setText(gate.note);status.setTextColor(gate.state==ControlGate.FAILED?AMBER:MINT);}
        }
        if(refresh){filter=0;draw();return;}
        if(health!=null)health.setText((home?"Native Home":"Check Home")+"   ·   "+(Shortcut.connected?"Remote ready":"Remote offline")+"   ·   "+(Agent.connected()?"MQTT online":"MQTT offline"));
        ui.postDelayed(watch,gate.busy()?400:1800);
    }
    final Runnable watch=this::poll;
    @Override protected void onPause(){
        ui.removeCallbacksAndMessages(null);
        synchronized(gate){gate.cancel(gate.code,"Canceled before ADB received the request.");}
        super.onPause();
    }
    @Override public void onBackPressed(){
        if(choices.contains(getCurrentFocus())&&selectedView!=null){selectedView.requestFocus();return;}
        finish();
    }
    @Override void draw(){
        options=Shortcut.local(this);favorites=getSharedPreferences("favorites",0);
        inventory();
        android.util.DisplayMetrics dm=getResources().getDisplayMetrics();
        unit=Math.min(dm.widthPixels/960f,dm.heightPixels/540f);
        root=new FrameLayout(this);root.setBackgroundColor(BG);
        FrameLayout frame=new FrameLayout(this);
        FrameLayout.LayoutParams dims=new FrameLayout.LayoutParams(px(960),px(540));dims.gravity=Gravity.CENTER;
        root.addView(frame,dims);
        TextView title=label("Manage apps",26,LIGHT);title.setTypeface(Typeface.DEFAULT_BOLD);
        put(frame,title,32,19,240,40);
        health=label("",13,MUTED);put(frame,health,255,21,392,36);
        TextView test=key("Test link",v->{if(!blocked())request(null);});
        TextView layouts=key("Layout",v->layoutOptions());
        put(frame,test,656,20,120,37);put(frame,layouts,788,20,140,37);
        test.setNextFocusRightId(layouts.getId());layouts.setNextFocusLeftId(test.getId());
        for(int i=0;i<tabs.length;i++){
            int n=0;for(Entry e:catalog)if(accept(e,i))n++;
            final int slot=i;
            TextView tab=key(TABS[i]+"   "+n,v->{filter=slot;draw();});
            paint(tab,false,slot==filter);tab.setOnFocusChangeListener((v,on)->paint(tab,on,slot==filter));
            put(frame,tab,32+i*181,73,172,36);tabs[i]=tab;
            tab.setNextFocusUpId(i==4?layouts.getId():test.getId());
        }
        test.setNextFocusDownId(tabs[3].getId());layouts.setNextFocusDownId(tabs[4].getId());
        list=new ScrollView(this);list.setFocusable(false);list.setSmoothScrollingEnabled(false);
        LinearLayout rows=new LinearLayout(this);rows.setOrientation(LinearLayout.VERTICAL);
        list.addView(rows,-1,-2);put(frame,list,32,126,371,349);
        detail=new FrameLayout(this);detail.setBackground(box(PANEL,0xff274255));
        put(frame,detail,419,126,509,349);
        status=label("",14,MINT);put(frame,status,32,484,890,36);
        selectedView=null;choices.clear();Entry active=null;
        for(Entry e:catalog){
            if(!accept(e,filter))continue;
            TextView b=key(e.label,v->{if(!choices.isEmpty())choices.get(0).requestFocus();});
            b.setText((!e.enabled?"○   ":e.hidden?"–   ":e.favorite?"★   ":"")+e.label);
            b.setPadding(px(14),0,px(12),0);b.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
            try{
                android.graphics.drawable.Drawable icon=e.info.loadIcon(getPackageManager()).mutate();
                icon.setBounds(0,0,px(28),px(28));b.setCompoundDrawables(icon,null,null,null);
                b.setCompoundDrawablePadding(px(12));
            }catch(Exception ignored){}
            b.setOnFocusChangeListener((v,on)->{
                if(on){
                    if(selectedView!=null&&selectedView!=v)paint((TextView)selectedView,false,false);
                    selected=e.pkg;selectedView=v;show(e);for(View tab:tabs)tab.setNextFocusDownId(v.getId());
                }
                paint(b,on,v==selectedView);
            });
            LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,px(44));p.bottomMargin=px(6);
            rows.addView(b,p);
            if(active==null||e.pkg.equals(selected)){active=e;selectedView=b;}
            if(rows.getChildCount()==1)b.setNextFocusUpId(tabs[filter].getId());
        }
        if(active==null){
            put(detail,label("No apps in this view.",17,MUTED),26,22,450,40);
        }else{
            selected=active.pkg;show(active);
            for(View tab:tabs)tab.setNextFocusDownId(selectedView.getId());
        }
        setContentView(root);
        if(selectedView!=null){
            selectedView.requestFocus();View target=selectedView;
            list.post(()->{if(target.hasFocus())list.scrollTo(0,Math.max(0,target.getTop()-px(100)));});
        }else tabs[filter].requestFocus();
        poll();
    }
}
