package home.eddie.tv.pilot;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.Bundle;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;
import java.util.*;

/** Shared by the in-app room and the opt-in Android Home activity. */
public class Room extends Activity {
    static final int NIGHT=0xff09141f, WHITE=0xfff3f9fa, AQUA=0xff8decd4, GRAY=0xffb7c9d6;
    final LinkedHashMap<String,ResolveInfo> apps=new LinkedHashMap<>();
    View[] buttons;
    FrameLayout content;
    ScrollView scroll;
    View controlsButton;
    boolean layoutOk;
    static volatile boolean homeFocused;
    SharedPreferences prefs;
    FrameLayout root;
    Shelf shelf;
    int cursor;
    float scale;
    int px(float design){return Math.round(scale*design);}
    void place(View v,int x,int y,int w,int h){
        FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(px(w),px(h));
        p.leftMargin=px(x);p.topMargin=px(y);content.addView(v,p);
    }
    TextView caption(String s,int size,int color,boolean bold){
        TextView t=new TextView(this);
        t.setText(s);t.setTextColor(color);t.setTextSize(TypedValue.COMPLEX_UNIT_PX,px(size));
        t.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",Typeface.NORMAL));
        t.setSingleLine(true);t.setEllipsize(TextUtils.TruncateAt.END);t.setGravity(Gravity.CENTER_VERTICAL);
        t.setIncludeFontPadding(false);return t;
    }
    String label(String pkg){
        ResolveInfo info=apps.get(pkg);
        return info==null?"Add app":info.loadLabel(getPackageManager()).toString();
    }
    void style(View tile,ImageView icon,TextView title,boolean focused){
        GradientDrawable ring=new GradientDrawable();
        ring.setCornerRadius(px(16));
        ring.setColor(Color.TRANSPARENT);
        if(focused)ring.setStroke(px(5),AQUA);
        icon.setBackground(ring);
        int inset=px(8);
        icon.setPadding(inset,inset,inset,inset);
        title.setTextColor(focused?AQUA:WHITE);
        title.setShadowLayer(px(4),0,px(2),Color.BLACK);
        tile.animate().scaleX(focused?1.04f:1f).scaleY(focused?1.04f:1f).setDuration(105).start();
    }
    View makeItem(String name,String pkg,boolean favorite,View.OnClickListener click){
        LinearLayout item=new LinearLayout(this);
        item.setOrientation(LinearLayout.VERTICAL);
        item.setClipChildren(false);
        item.setGravity(Gravity.CENTER);item.setFocusable(true);item.setClickable(true);
        item.setContentDescription(name);item.setId(View.generateViewId());item.setOnClickListener(click);
        TextView title=caption(name,favorite?27:25,WHITE,true);
        title.setGravity(Gravity.CENTER);
        ImageView icon=new ImageView(this);
        ResolveInfo info=apps.get(pkg);
        Drawable art=null;
        if(info!=null){
            PackageManager pm=getPackageManager();
            try{art=info.activityInfo.loadBanner(pm);}catch(RuntimeException ignored){}
            if(art==null)try{art=info.loadIcon(pm);}catch(RuntimeException ignored){}
        }
        if(art==null)icon.setImageResource(android.R.drawable.ic_input_add);
        else icon.setImageDrawable(art);
        icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
        boolean wide=art!=null&&art.getIntrinsicWidth()>art.getIntrinsicHeight();
        int size=favorite?156:148;
        item.addView(icon,px(wide?212:size),px(wide?126:size));
        item.addView(title,px(212),px(40));
        style(item,icon,title,false);
        item.setOnFocusChangeListener((v,focused)->{
            style(v,icon,title,focused);
            if(focused){
                if(v.getTag() instanceof Integer)cursor=(Integer)v.getTag();
                if(cursor<5&&controlsButton!=null)controlsButton.setNextFocusDownId(v.getId());
                if(cursor<5&&warning!=null)warning.setNextFocusDownId(v.getId());
                scroll.post(()->align(v));
            }
        });
        return item;
    }
    void align(View item){
        if(!item.hasFocus()||item.getParent()!=content||scroll.getHeight()==0)return;
        int y=scroll.getScrollY();
        if(item.getTop()<px(425))y=0;
        else if(item.getTop()-px(69)<y)y=item.getTop()-px(69);
        else y=Math.max(y,item.getBottom()+px(36)-scroll.getHeight());
        scroll.scrollTo(0,Math.max(0,y));
    }
    void addTile(int i,String pkg){
        boolean favorite=i<Shelf.COUNT;
        View item=makeItem(label(pkg),pkg,favorite,v->{
            if(favorite&&pkg.isEmpty())pick(i);
            else launch(pkg);
        });
        item.setTag(i);
        if(favorite)item.setOnLongClickListener(v->{pick(i);return true;});
        else item.setOnLongClickListener(v->{
            try{startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                android.net.Uri.fromParts("package",pkg,null)));}
            catch(RuntimeException ex){Toast.makeText(this,"App info unavailable",Toast.LENGTH_SHORT).show();}
            return true;
        });
        place(item,70+i%5*232,favorite?248:490+(i/5-1)*208,212,favorite?196:188);
        buttons[i]=item;
    }
    private View cog(){
        View gear=new View(this){
            final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
            final Path outline=new Path();
            {
                outline.setFillType(Path.FillType.EVEN_ODD);
                for(int i=0;i<8;i++){
                    for(int k=0;k<4;k++){
                        double a=Math.toRadians(i*45+(k==0?-14:k==1?-9:k==2?9:14));
                        float r=k==0||k==3?11.2f:15f;
                        float x=30+(float)Math.cos(a)*r,y=30+(float)Math.sin(a)*r;
                        if(i==0&&k==0)outline.moveTo(x,y);else outline.lineTo(x,y);
                    }
                }
                outline.close();outline.addCircle(30,30,5.3f,Path.Direction.CW);
            }
            @Override protected void onDraw(Canvas c){
                c.save();c.scale(getWidth()/60f,getHeight()/60f);
                pen.setStyle(Paint.Style.FILL);
                pen.setColor(isFocused()?AQUA:0xc9122638);c.drawCircle(30,30,28,pen);
                pen.setColor(isFocused()?WHITE:0x558decd4);
                pen.setStyle(Paint.Style.STROKE);pen.setStrokeWidth(isFocused()?2:1);c.drawCircle(30,30,28,pen);
                pen.setStyle(Paint.Style.FILL);pen.setColor(isFocused()?NIGHT:WHITE);
                c.drawPath(outline,pen);c.restore();
            }
        };
        gear.setId(View.generateViewId());gear.setFocusable(true);
        gear.setContentDescription("Device controls");
        gear.setOnClickListener(v->startActivity(new Intent(this,Tools.class)));
        gear.setOnFocusChangeListener((v,focused)->{
            v.invalidate();
            if(focused)scroll.scrollTo(0,0);
        });
        return gear;
    }
    TextView warning;
    private boolean visibleRoom;
    private long resumedAt;
    private void addWarning(){
        warning=caption("",20,0xffffd196,true);
        warning.setId(View.generateViewId());
        warning.setGravity(Gravity.CENTER);
        warning.setFocusable(true);warning.setClickable(true);
        warning.setVisibility(View.GONE);
        warning.setOnClickListener(v->ShortcutGuard.show(this));
        warning.setOnFocusChangeListener((v,f)->{
            warningStyle(f);
            if(f)scroll.scrollTo(0,0);
        });
        warningStyle(false);
        place(warning,70,161,665,44);
        warning.setNextFocusUpId(controlsButton.getId());
        warning.setNextFocusRightId(controlsButton.getId());
        warning.setNextFocusLeftId(warning.getId());
        controlsButton.setNextFocusLeftId(controlsButton.getId());
    }
    void warningStyle(boolean focused){
        GradientDrawable bg=new GradientDrawable();
        bg.setCornerRadius(px(11));bg.setColor(focused?AQUA:0xff432f22);
        bg.setStroke(px(2),focused?WHITE:0xffbc8650);
        warning.setBackground(bg);warning.setTextColor(focused?NIGHT:0xffffd196);
    }
    final Runnable checkShortcut=new Runnable(){
        @Override public void run(){
            if(!visibleRoom||isFinishing()||isDestroyed()||fallback||buttons==null||warning==null)return;
            long age=android.os.SystemClock.elapsedRealtime()-resumedAt;
            boolean missing=!Shortcut.connected&&ShortcutGuard.expected(Room.this);
            boolean show=missing&&age>=5000;
            if(show){
                if(age>=12000&&hasWindowFocus())ShortcutGuard.attempt(Room.this,false);
                String label=ShortcutGuard.label(Room.this);
                if(!label.contentEquals(warning.getText()))warning.setText(label);
            }
            if(show!=(warning.getVisibility()==View.VISIBLE)){
                boolean move=warning.hasFocus();
                for(int i=0;i<5;i++)buttons[i].setNextFocusUpId(show?warning.getId():controlsButton.getId());
                controlsButton.setNextFocusLeftId(show?warning.getId():controlsButton.getId());
                warning.setVisibility(show?View.VISIBLE:View.GONE);
                if(move)buttons[Math.min(4,cursor)].requestFocus();
                if(!show&&Shortcut.connected)Toast.makeText(Room.this,"Eddie TV shortcut connected",Toast.LENGTH_SHORT).show();
            }
            if(show)warning.setNextFocusDownId(buttons[Math.min(4,cursor)].getId());
            root.postDelayed(this,missing?1000:3000);
        }
    };
    @Override protected void onPause(){
        visibleRoom=false;root.removeCallbacks(checkShortcut);super.onPause();
    }
    void directions(){
        for(int i=0;i<buttons.length;i++){
            View b=buttons[i];
            int up=Shelf.vertical(i,buttons.length,false);
            b.setNextFocusUpId(up<0?controlsButton.getId():buttons[up].getId());
            b.setNextFocusDownId(buttons[Shelf.vertical(i,buttons.length,true)].getId());
            b.setNextFocusLeftId(buttons[i%5==0?i:i-1].getId());
            b.setNextFocusRightId(buttons[i%5==4||i+1==buttons.length?i:i+1].getId());
        }
        controlsButton.setNextFocusDownId(buttons[4].getId());
    }
    void load(){
        PackageManager pm=getPackageManager();
        apps.clear();
        List<ResolveInfo> entries=new ArrayList<>(pm.queryIntentActivities(
            new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER),0));
        Collections.sort(entries,new ResolveInfo.DisplayNameComparator(pm));
        for(ResolveInfo r:entries){
            String pkg=r.activityInfo.packageName;
            if(r.activityInfo.exported&&!pkg.equals(getPackageName())&&!Center.hidden(this,pkg)&&!apps.containsKey(pkg))apps.put(pkg,r);
        }
        shelf=new Shelf(prefs.getString("order",null),apps.keySet());
    }
    void pick(int pos){
        final ArrayList<String> names=new ArrayList<>(),packages=new ArrayList<>();
        for(String pkg:apps.keySet()){
            int idx=Arrays.asList(shelf.slots).indexOf(pkg);
            names.add(label(pkg)+(idx<0?"":idx==pos?"   •   current":"   •   swap with "+(idx+1)));
            packages.add(pkg);
        }
        names.add("Clear this position");packages.add("");
        new AlertDialog.Builder(this).setTitle("Favorite "+(pos+1)+" of 5")
            .setItems(names.toArray(new String[0]),(d,index)->{
                shelf.set(pos,packages.get(index));prefs.edit().putString("order",shelf.save()).apply();
                cursor=pos;render();
            }).setNegativeButton("Cancel",null).show();
    }
    void launch(String pkg){
        try{
            Intent i=getPackageManager().getLeanbackLaunchIntentForPackage(pkg);
            if(i!=null){startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));return;}
        }catch(RuntimeException ignored){}
        Toast.makeText(this,"Could not open "+label(pkg),Toast.LENGTH_SHORT).show();
    }
    int renderedWidth,renderedHeight;
    boolean fallback;
    final Runnable resize=()->{
        if(isFinishing() || isDestroyed() || fallback)return;
        int w=root.getWidth(),h=root.getHeight();
        if(w>0 && h>0 && (w!=renderedWidth||h!=renderedHeight))render();
    };
    void showGrid(){
        if(fallback||isFinishing()||isDestroyed())return;
        fallback=true;
        Toast.makeText(this,"Opening TV apps instead",Toast.LENGTH_SHORT).show();
        startActivity(new Intent(this,Tools.class).putExtra("apps",true));
        finish();
    }
    void checkLayout(){
        if(isFinishing()||isDestroyed()||fallback||!hasWindowFocus())return;
        if(buttons==null)return;
        for(View button:buttons){
            if(button==null||button.getWidth()<1||button.getHeight()<1||!button.isShown()){
                showGrid();return;
            }
        }
        layoutOk=true;
        if(this instanceof Home)homeFocused=hasWindowFocus();
    }
    void render(){
        if(fallback)return;
        int w=root.getWidth(),h=root.getHeight();
        if(w<=0||h<=0){
            android.util.DisplayMetrics metrics=getResources().getDisplayMetrics();
            w=metrics.widthPixels;h=metrics.heightPixels;
        }
        if(w<=0||h<=0){w=1280;h=720;}
        renderedWidth=w;renderedHeight=h;
        scale=Math.min(w/1280f,h/720f);
        // Populate before the first measure pass. Only post later size changes.
        layoutOk=false;
        if(this instanceof Home)homeFocused=false;
        root.removeAllViews();
        scroll=new ScrollView(this);
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setVerticalFadingEdgeEnabled(false);
        scroll.setSmoothScrollingEnabled(false);
        scroll.setFocusable(false);
        root.addView(scroll,-1,-1);
        content=new FrameLayout(this);
        List<String> other=shelf.rest(apps.keySet());
        int rows=(other.size()+4)/5;
        scroll.addView(content,new ScrollView.LayoutParams(-1,px(Math.max(720,490+208*rows+28))));
        place(new Lake(this),0,0,1280,720);
        TextView logo=caption("EDDIE TV",20,AQUA,true);logo.setLetterSpacing(.18f);place(logo,70,30,230,35);
        TextClock clock=new TextClock(this);clock.setGravity(Gravity.RIGHT|Gravity.CENTER_VERTICAL);
        clock.setTextSize(TypedValue.COMPLEX_UNIT_PX,px(22));clock.setTextColor(WHITE);
        clock.setFormat12Hour("h:mm a");clock.setFormat24Hour("HH:mm");place(clock,941,38,185,39);
        place(caption("Eddie TV",56,WHITE,true),68,78,640,82);
        controlsButton=cog();place(controlsButton,1149,27,60,60);
        TextView section=caption("FAVORITES",17,AQUA,true);section.setLetterSpacing(.13f);place(section,72,211,300,37);
        TextView all=caption("ALL APPS",17,AQUA,true);all.setLetterSpacing(.13f);place(all,72,450,300,36);
        if(other.isEmpty())place(caption("All visible apps are in Favorites.",20,GRAY,false),72,490,850,42);
        buttons=new View[5+other.size()];
        for(int i=0;i<buttons.length;i++)addTile(i,i<5?shelf.slots[i]:other.get(i-5));
        directions();
        addWarning();
        root.removeCallbacks(checkShortcut);root.post(checkShortcut);
        if(cursor>=buttons.length)cursor=0;
        buttons[cursor].requestFocus();
        root.postDelayed(this::checkLayout,1200);
    }
    protected void onCreate(Bundle state){
        super.onCreate(state);
        prefs=getSharedPreferences("favorites",MODE_PRIVATE);
        root=new FrameLayout(this);root.setBackgroundColor(NIGHT);
        root.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{
            if(r-l!=or-ol||b-t!=ob-ot){v.removeCallbacks(resize);v.post(resize);}
        });
        setContentView(root);
    }
    protected void onResume(){
        super.onResume();
        visibleRoom=true;resumedAt=android.os.SystemClock.elapsedRealtime();
        try{load();render();}
        catch(RuntimeException error){
            android.util.Log.e("EddieTV","Room setup failed",error);
            showGrid();
        }
    }
    @Override protected void onNewIntent(Intent intent){
        super.onNewIntent(intent);setIntent(intent);
        cursor=0;
        if(root!=null&&buttons!=null)render();
    }
    @Override public void onWindowFocusChanged(boolean focus){
        super.onWindowFocusChanged(focus);
        if(this instanceof Home)homeFocused=focus&&layoutOk;
        if(focus){
            Shortcut.cancelIfActive("Eddie already open");
            long stamp=this instanceof Home?-1:getIntent().getLongExtra("startup_stamp",-1);
            getIntent().removeExtra("startup_stamp");
            long now=android.os.SystemClock.elapsedRealtime();
            if(stamp>=0&&now>=stamp&&now-stamp<15000&&Shortcut.enabled(this,Startup.ON))
                Shortcut.local(this).edit().putString(Startup.STATUS,"Eddie focused · "+now/1000+"s after boot").apply();
        }
        if(focus && root!=null)root.postDelayed(this::checkLayout,1200);
    }
    private final KeyRoute localKeys=new KeyRoute();
    @Override public boolean dispatchKeyEvent(KeyEvent event){
        int key=event.getKeyCode();
        if(event.getAction()==KeyEvent.ACTION_DOWN&&buttons!=null&&event.hasNoModifiers()){
            View f=getCurrentFocus();
            if(f!=null&&f.getParent()==content){
                int id=key==KeyEvent.KEYCODE_DPAD_UP?f.getNextFocusUpId():
                       key==KeyEvent.KEYCODE_DPAD_DOWN?f.getNextFocusDownId():
                       key==KeyEvent.KEYCODE_DPAD_LEFT?f.getNextFocusLeftId():
                       key==KeyEvent.KEYCODE_DPAD_RIGHT?f.getNextFocusRightId():0;
                if(id>0){View next=content.findViewById(id);if(next!=null){next.requestFocus();return true;}}
            }
        }
        return Shortcut.handle(this,event,localKeys)||super.dispatchKeyEvent(event);
    }
    @Override public void onBackPressed(){
        if(buttons!=null&&buttons.length>0&&!buttons[0].hasFocus()){
            buttons[0].requestFocus();scroll.scrollTo(0,0);return;
        }
        if(Shelf.leaveOnBack(this instanceof Home,Shortcut.enabled(this,Shortcut.HOME),
                Shortcut.enabled(this,Startup.ON),Home.isDefault(this)))finish();
    }
}
