package home.eddie.tv.pilot;
import android.app.*;
import android.app.admin.DevicePolicyManager;
import android.os.*;
import android.content.*;
import android.content.pm.*;
import android.media.*;
import android.widget.*;
import android.view.*;
import java.net.*;
import java.io.*;
import java.util.*;
import org.json.*;

public class Main extends Activity {
 TextView status,details,agentState; Button share; ServerSocket listener; volatile int generation;
 String snapshot;
 TextView label(String s,int n,int color,LinearLayout parent){
  TextView t=new TextView(this); t.setText(s);t.setTextSize(n);t.setTextColor(color);parent.addView(t);return t;
 }
 public void onCreate(Bundle b){
  super.onCreate(b);
  LinearLayout v=new LinearLayout(this);v.setOrientation(1);v.setBackgroundColor(0xff101c28);
  int pad=(int)(24*getResources().getDisplayMetrics().density);v.setPadding(pad*2,pad,pad*2,pad);
  label("EDDIE TV    /    ANDROID TV     •     0.15.0",21,0xff7bedd2,v);
  agentState=label("",15,0xffa8cafe,v);
  status=label("Reading this device…",15,0xffffcd82,v);
  LinearLayout buttons=new LinearLayout(this);v.addView(buttons);
  Button room=new Button(this);room.setText("Eddie TV");buttons.addView(room);
  room.setOnClickListener(x->startActivity(new Intent(this,Room.class)));
  Button refresh=new Button(this);refresh.setText("Refresh");buttons.addView(refresh);
  Button apps=new Button(this);apps.setText("TV apps");buttons.addView(apps);
  apps.setOnClickListener(x->startActivity(new Intent(this,Tools.class).putExtra("apps",true)));
  Button control=new Button(this);control.setText("Controls");buttons.addView(control);
  control.setOnClickListener(x->startActivity(new Intent(this,Tools.class)));
  Button mqtt=new Button(this);mqtt.setText("MQTT setup");buttons.addView(mqtt);
  mqtt.setOnClickListener(x->startActivity(new Intent(this,Setup.class)));
  share=new Button(this);share.setText("Share");buttons.addView(share);
  scroll=new ScrollView(this);scroll.setFocusable(true);v.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
  details=new TextView(this);details.setTextSize(16);details.setTextColor(0xffe2ecf6);scroll.addView(details);
  setContentView(v);refresh.setOnClickListener(x->read());share.setOnClickListener(x->{if(listener!=null)stop("Report sharing off");else startShare();});
  read();room.requestFocus();
 }
 ScrollView scroll;
 String describe(Display.Mode mode){
   return Signal.mode(mode.getPhysicalWidth(),mode.getPhysicalHeight(),mode.getRefreshRate());
 }
 void read(){
  stop("Report sharing off   •   Down to scroll");share.setEnabled(false);
  try{
   JSONObject j=new JSONObject();PackageManager pm=getPackageManager();
   j.put("model",Build.MODEL).put("device",Build.DEVICE).put("android",Build.VERSION.RELEASE).put("build",Build.VERSION.INCREMENTAL).put("patch",Build.VERSION.SECURITY_PATCH);
   j.put("device_admin_feature",pm.hasSystemFeature(PackageManager.FEATURE_DEVICE_ADMIN));
   j.put("this_app_is_owner",getSystemService(DevicePolicyManager.class).isDeviceOwnerApp(getPackageName()));
   ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();getSystemService(ActivityManager.class).getMemoryInfo(m);
   j.put("available_ram_MiB",m.availMem>>20).put("free_data_MiB",getFilesDir().getUsableSpace()>>20);
   Display display=getDisplay();
   j.put("display_mode",describe(display.getMode()));
   Set<String> modes=new LinkedHashSet<>();
   boolean full=false,uhd=false;
   for(Display.Mode mode:display.getSupportedModes()){
    modes.add(describe(mode));
    full|=mode.getPhysicalWidth()==1920 && mode.getPhysicalHeight()==1080;
    uhd|=mode.getPhysicalWidth()==3840 && mode.getPhysicalHeight()==2160;
   }
   j.put("agent_version","0.15.0").put("supported_modes",new JSONArray(modes));
   j.put("lists_1080",full).put("lists_2160",uhd);
   try(MediaDrm drm=new MediaDrm(UUID.fromString("edef8ba9-79d6-4ace-a3c8-27dcd51d21ed"))){
    try{j.put("widevine",drm.getPropertyString("securityLevel"));}catch(RuntimeException ex){j.put("widevine","Unavailable");}
    try{
     int raw=drm.getConnectedHdcpLevel();
     j.put("hdcp_connected",Signal.hdcp(raw)).put("hdcp_connected_raw",raw);
    }catch(RuntimeException ex){j.put("hdcp_connected","Unavailable");}
    try{
     int raw=drm.getMaxHdcpLevel();
     j.put("hdcp_max",Signal.hdcp(raw)).put("hdcp_max_raw",raw);
    }catch(RuntimeException ex){j.put("hdcp_max","Unavailable");}
   }catch(Exception e){j.put("drm_note",e.getClass().getSimpleName());}
   StringBuilder s=new StringBuilder();
   s.append("Android display     ").append(j.getString("display_mode"))
    .append("\nWidevine     ").append(j.optString("widevine","Unavailable"))
    .append("\nHDCP connected     ").append(j.optString("hdcp_connected","Unavailable"))
    .append("    (raw ").append(j.optString("hdcp_connected_raw","n/a")).append(")")
    .append("\nHDCP maximum     ").append(j.optString("hdcp_max","Unavailable"))
    .append("    (raw ").append(j.optString("hdcp_max_raw","n/a")).append(")")
    .append("\nAndroid lists     1920 x 1080: ").append(full?"Yes":"No").append("     3840 x 2160: ").append(uhd?"Yes":"No")
    .append("\nCheck your display’s information menu for the actual input signal.\n")
    .append("\nDISPLAY MODES     /     Reported by Android\n");
   for(String mode:modes)s.append(mode).append("\n");
   s.append("\nSYSTEM\n");
   for(String key:new String[]{"model","device","android","build","patch","device_admin_feature","this_app_is_owner","available_ram_MiB","free_data_MiB","drm_note"}){
    if(j.has(key))s.append(key.replace('_',' ')).append("     ").append(j.get(key)).append("\n");
   }
   JSONObject apps=new JSONObject();s.append("\nTV APPS     /     Launch targets\n");
   Intent i=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER);
   for(ResolveInfo r:pm.queryIntentActivities(i,0)){
    String pkg=r.activityInfo.packageName, name=r.loadLabel(pm).toString();
    if(apps.has(pkg))continue;
    apps.put(pkg,name);s.append(name).append("     ").append(pkg).append("\n");
   }
   j.put("apps",apps);snapshot=j.toString();details.setText(s);scroll.scrollTo(0,0);share.setEnabled(true);
  }catch(Exception e){status.setText("Read failed • "+e.getClass().getSimpleName());}
 }
 void stop(String message){
  generation++;try{if(listener!=null)listener.close();}catch(IOException ignored){}
  listener=null;status.setText(message);share.setText("Share");
 }
 final Runnable showAgent=new Runnable(){
  public void run(){agentState.setText("MQTT     "+Agent.state);agentState.postDelayed(this,1500);}
 };
 protected void onResume(){super.onResume();showAgent.run();}
 protected void onPause(){agentState.removeCallbacks(showAgent);stop("Report sharing off");super.onPause();}
 void startShare(){
  final int g=++generation;final String body=snapshot;
  final String pin=String.valueOf(10000000+new java.security.SecureRandom().nextInt(90000000));
  status.setText("Starting…");
  new Thread(()->{
   String result="Connection closed";
   try(ServerSocket server=new ServerSocket()){
    InetAddress ip=null;
    for(NetworkInterface n:Collections.list(NetworkInterface.getNetworkInterfaces()))
     for(InetAddress a:Collections.list(n.getInetAddresses()))if(a instanceof Inet4Address && a.isSiteLocalAddress() && !n.isVirtual() && n.isUp() && !n.isPointToPoint())ip=a;
    if(ip==null)throw new IOException("Connect to your local network");
    server.bind(new InetSocketAddress(ip,8787));server.setSoTimeout(120000);
    final String url="http://"+ip.getHostAddress()+":8787/report";
    runOnUiThread(()->{
     if(g!=generation){try{server.close();}catch(Exception ignored){}return;}
     listener=server;share.setText("Stop sharing");status.setText(url+"    •    PIN "+pin+"    •    2 min, trusted LAN only");
     status.postDelayed(()->{if(g==generation)stop("Expired");},120000);
    });
    for(int attempts=0;attempts<5 && g==generation;attempts++){
     try(Socket client=server.accept()){
      client.setSoTimeout(2000);
      boolean ok=Gate.allowed(client.getInputStream(),pin);
      if(g!=generation)return;
      client.getOutputStream().write(Gate.response(ok,body));
      if(ok){result="Sent once • sharing off";break;}
      result="Access denied • start again";
     }catch(SocketTimeoutException timeout){break;}
    }
   }catch(IOException e){result="Share unavailable • "+e.getMessage();}
   final String msg=result;runOnUiThread(()->{if(g==generation)stop(msg);});
  }).start();
 }
}
