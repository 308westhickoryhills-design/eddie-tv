package home.eddie.tv.pilot;
import android.app.*;
import android.os.*;
import android.content.*;
import android.widget.*;
import android.text.InputType;
import android.view.*;

public class Setup extends Activity {
    LinearLayout column;
    SharedPreferences prefs;
    TextView state,error;
    EditText host,port,user,password,prefix;
    CheckBox tls,boot,inventory;
    final Handler handler=new Handler(Looper.getMainLooper());
    final Runnable tick=new Runnable(){public void run(){state.setText(Agent.state+"    •    "+Prefs.id(Setup.this));handler.postDelayed(this,1000);}};
    int dp(int v){return Math.round(getResources().getDisplayMetrics().density*v);}
    TextView label(String s,int size,int color){
        TextView t=new TextView(this);t.setTextSize(size);t.setTextColor(color);t.setText(s);column.addView(t);return t;
    }
    EditText field(String title,String value,int type){
        LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);
        TextView t=new TextView(this);t.setText(title);t.setTextSize(16);row.addView(t,new LinearLayout.LayoutParams(dp(180),-2));
        EditText e=new EditText(this);e.setSingleLine(true);e.setInputType(type);e.setText(value);e.setTextSize(17);e.setSaveEnabled(false);
        e.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        row.addView(e,new LinearLayout.LayoutParams(0,-2,1));column.addView(row);return e;
    }
    CheckBox check(String title,String key){
        CheckBox c=new CheckBox(this);c.setText(title);c.setChecked(prefs.getBoolean(key,false));column.addView(c);return c;
    }
    Button button(LinearLayout row,String s,View.OnClickListener action){
        Button b=new Button(this);b.setText(s);b.setOnClickListener(action);row.addView(b);return b;
    }
    protected void onCreate(Bundle bundle){
        super.onCreate(bundle);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        prefs=Prefs.get(this);
        ScrollView view=new ScrollView(this);view.setBackgroundColor(0xff101c28);column=new LinearLayout(this);column.setOrientation(1);
        column.setPadding(dp(38),dp(18),dp(38),dp(28));view.addView(column);setContentView(view);
        label("EDDIE TV    /    MQTT     •     0.15.0",20,0xff7bedd2);
        state=label(Agent.state,16,0xffffd38f);
        label("Use a dedicated broker login. Enter the password with the TV keyboard.",14,0xffc1d2e6);
        int text=InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
        host=field("Broker host",prefs.getString("host",""),text);
        port=field("Port",""+prefs.getInt("port",1883),InputType.TYPE_CLASS_NUMBER);
        tls=check("TLS • requires a trusted certificate matching the host","tls");
        tls.setOnCheckedChangeListener((v,checked)->{
            String s=port.getText().toString();
            if(s.equals("1883")||s.equals("8883"))port.setText(checked?"8883":"1883");
        });
        user=field("Username",prefs.getString("user",""),text);
        password=field("Password","",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        password.setHint(prefs.contains("secret")?"Blank keeps saved password for same login":"Required");
        boot=check("Connect on boot and after app updates","boot");
        inventory=check("Include TV app names and package IDs in MQTT","inventory");
        prefix=field("Discovery prefix",prefs.getString("prefix","homeassistant"),text);
        error=label("",15,0xffffac93);
        LinearLayout row=new LinearLayout(this);column.addView(row);
        Button connect=button(row,"Save & connect",v->save());
        button(row,"Disconnect",v->disconnect(false));
        button(row,"Forget login",v->new AlertDialog.Builder(this).setMessage("Stop MQTT and erase this broker login?")
          .setNegativeButton("Cancel",null).setPositiveButton("Forget",(d,w)->disconnect(true)).show());
        label("Down to reach controls. Disconnect stops reconnects until you save again. No reboot, shell or remote installation commands are accepted.",14,0xffc1d2e6);
        if(prefs.contains("secret"))connect.requestFocus();else host.requestFocus();
    }
    protected void onResume(){super.onResume();tick.run();}
    protected void onPause(){handler.removeCallbacks(tick);super.onPause();}
    void disconnect(boolean forget){
        prefs.edit().putBoolean("enabled",false).apply();stopService(new Intent(this,Agent.class));
        if(forget){prefs.edit().remove("secret").remove("user").apply();user.setText("");password.setText("");password.setHint("Required");}
        error.setText(forget?"Login erased":"MQTT stopped");
    }
    void warn(String s){error.setText(s);Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
    void save(){
        String h=host.getText().toString().trim(),u=user.getText().toString().trim(),pre=prefix.getText().toString().trim();
        int n;
        try{n=Integer.parseInt(port.getText().toString());}catch(Exception ex){n=0;}
        if(n<1||n>65535||!h.matches("[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}")){warn("Enter a hostname or IPv4 address and valid port");return;}
        if(!pre.matches("[A-Za-z0-9_-]+")){warn("Use a single discovery prefix");return;}
        boolean secure=tls.isChecked();
        if(u.isEmpty()){warn("Enter the dedicated MQTT username");return;}
        String pass=password.getText().toString();
        boolean same=h.equals(prefs.getString("host",""))&&u.equals(prefs.getString("user",""))&&n==prefs.getInt("port",0)&&secure==prefs.getBoolean("tls",false);
        if(pass.isEmpty()&&(!same||!prefs.contains("secret"))){warn("Enter the broker password for this connection");return;}
        final int number=n;
        Runnable start=()->{
            try{
                String secret=pass.isEmpty()?prefs.getString("secret",""):Prefs.encrypt(pass);
                Prefs.id(this);
                prefs.edit().putString("host",h).putString("user",u).putInt("port",number).putString("secret",secret)
                  .putBoolean("tls",secure).putBoolean("enabled",true).putBoolean("inventory",inventory.isChecked())
                  .putBoolean("boot",boot.isChecked()).putString("prefix",pre).apply();
                password.setText("");password.setHint("Blank keeps saved password for same login");error.setText("");
                Agent.start(this);column.getChildAt(0).post(()->((ScrollView)column.getParent()).smoothScrollTo(0,0));
                host.requestFocus();
            }catch(Exception e){warn("Could not start • "+e.getClass().getSimpleName());}
        };
        if(secure)start.run();
        else new AlertDialog.Builder(this).setTitle("Unencrypted MQTT")
            .setMessage("The login and telemetry will travel in clear text to "+h+". Only continue on a trusted private LAN with a dedicated login.")
            .setNegativeButton("Cancel",null).setPositiveButton("Connect",(d,w)->start.run()).show();
    }
}
