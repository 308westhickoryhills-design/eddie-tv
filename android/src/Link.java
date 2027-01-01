package home.eddie.tv.pilot;
import java.util.*;
import java.nio.charset.StandardCharsets;
import org.json.*;
import org.eclipse.paho.client.mqttv3.*;
import org.eclipse.paho.client.mqttv3.persist.MemoryPersistence;

/** Transport has no Android dependencies. Only a fixed refresh request is accepted. */
final class Link implements Runnable {
    interface Host {
        JSONObject sample() throws Exception;
        void status(String s);
    }
    final String id,root,uri,user,password,prefix;
    final Host host;
    String manufacturer="Eddie TV",model="Android TV";
    volatile String lastDrop="None";
    static String reason(Throwable t){
        if(t==null)return "Connection closed";
        String message=t instanceof MqttException?"MQTT "+((MqttException)t).getReasonCode():t.getClass().getSimpleName();
        return message+(t.getCause()==null?"":" / "+t.getCause().getClass().getSimpleName());
    }
    volatile boolean stopped,discover,refresh;
    Link(String id,String uri,String user,String password,String prefix,Host host) {
        this.id=id; this.uri=uri; this.user=user; this.password=password; this.prefix=prefix;
        this.host=host; root="eddie_tv/"+id+"/";
    }
    private volatile MqttClient client;
    boolean ready(){MqttClient c=client;return !stopped&&c!=null&&c.isConnected();}
    boolean requestCheck(){return postApproval(RestartGate.TOPIC,RestartGate.PAYLOAD);}
    boolean requestShortcut(){return postApproval("eddie_tv/media_room/shortcut_request","CHECK_SHORTCUT_APPROVAL");}
    boolean requestManager(){return postApproval(ControlGate.TOPIC,ControlGate.PAYLOAD);}
    private boolean postApproval(String topic,String body){
        MqttClient c=client;
        if(stopped||c==null||!c.isConnected())return false;
        try{
            // Non-retained, QoS 0, no application retry. The shell checks for local confirmation.
            c.publish(root+topic.substring(topic.lastIndexOf('/')+1),body.getBytes(StandardCharsets.UTF_8),0,false);
            return true;
        }catch(Exception failed){return false;}
    }
    void stop(){stopped=true;}
    void send(MqttClient c,String topic,String payload,boolean retain)throws Exception{
        c.publish(topic,payload.getBytes(StandardCharsets.UTF_8),1,retain);
    }
    void announce(MqttClient c)throws Exception{
        JSONObject device=new JSONObject().put("identifiers",new JSONArray().put("eddie_"+id))
         .put("name","Eddie TV "+id.substring(Math.max(0,id.length()-6))).put("manufacturer",manufacturer).put("model",model).put("sw_version","0.15.0");
        String[][] entities={
          {"wireless","Wireless debugging",""},{"drop","Last MQTT error",""},{"agent","Agent version",""},{"launcher","Default launcher",""},{"shortcuts","Remote shortcuts",""},{"session","MQTT session","s"},{"reconnects","MQTT reconnects",""},
          {"pressure","Memory status",""},{"reboot","Reboot access",""},
          {"ram","Available RAM","MiB"},{"storage","Free storage","MiB"},{"uptime","Uptime","s"},
          {"display","Display mode",""},{"apps","TV app count",""},{"owner","Agent owner status",""},
          {"build","Firmware",""},{"refresh","Refresh diagnostics","button"}};
        for(String[] e:entities){
            String k=e[0],domain="button".equals(e[2])?"button":"sensor";
            JSONObject o=new JSONObject().put("name",e[1]).put("unique_id","eddie_"+id+"_"+k)
              .put("device",device).put("availability_topic",root+"availability").put("entity_category","diagnostic");
            if(domain.equals("button")) {
                o.remove("entity_category");o.put("command_topic",root+"refresh").put("payload_press","REFRESH").put("retain",false);
            } else {
                o.put("state_topic",root+"state").put("value_template","{{ value_json."+k+" }}").put("expire_after",180);
                if(!e[2].isEmpty())o.put("unit_of_measurement",e[2]);
                if(k.equals("apps"))o.put("json_attributes_topic",root+"apps");
            }
            send(c,prefix+"/"+domain+"/eddie_"+id+"/"+k+"/config",o.toString(),true);
        }
    }
    void pause(int seconds){
        for(int i=0;i<seconds*4&&!stopped;i++)try{Thread.sleep(250);}catch(InterruptedException ex){stopped=true;}
    }
    public void run(){
        int delay=2, successfulConnections=0;
        while(!stopped){
            MqttClient c=null;
            try{
                host.status("Connecting to broker…");
                c=new MqttClient(uri,"eddie_"+id,new MemoryPersistence());
                c.setTimeToWait(12000);
                MqttConnectOptions cfg=new MqttConnectOptions();
                cfg.setMqttVersion(MqttConnectOptions.MQTT_VERSION_3_1_1);
                cfg.setKeepAliveInterval(30);cfg.setConnectionTimeout(8);cfg.setCleanSession(true);
                cfg.setWill(root+"availability","offline".getBytes(StandardCharsets.UTF_8),1,true);
                if(!user.isEmpty()){cfg.setUserName(user);cfg.setPassword(password.toCharArray());}
                c.setCallback(new MqttCallback(){
                    public void deliveryComplete(IMqttDeliveryToken t){}
                    public void connectionLost(Throwable t){if(!stopped)lastDrop=reason(t);}
                    public void messageArrived(String topic,MqttMessage m){
                        if(m.getPayload().length>16)return;
                        if(topic.equals(prefix+"/status") && m.toString().equals("online"))discover=true;
                        if(topic.equals(root+"refresh")&&!m.isRetained()&&m.toString().equals("REFRESH"))refresh=true;
                    }
                });
                c.connect(cfg);
                if(stopped)break;
                c.subscribe(new String[]{prefix+"/status",root+"refresh"},new int[]{1,1});
                client=c;
                final long connectedAt=System.nanoTime();
                final int reconnects=successfulConnections++;
                discover=true;
                long next=0,gate=0;
                while(!stopped && c.isConnected()){
                    long now=System.nanoTime()/1000000L;
                    if(now>=gate && (discover||refresh||now>=next)){
                        boolean announceNow=discover;discover=false;refresh=false;
                        if(announceNow)announce(c);
                        JSONObject state=host.sample();
                        state.put("drop",lastDrop).put("agent","0.15.0").put("session",(System.nanoTime()-connectedAt)/1000000000L).put("reconnects",reconnects);
                        Object inventory=state.remove("inventory");
                        send(c,root+"availability","online",true);
                        send(c,root+"state",state.toString(),false);
                        send(c,root+"apps",new JSONObject().put("packages",inventory).toString(),false);
                        next=now+60000;gate=now+3000;delay=2;
                        host.status("Connected • updated "+new java.text.SimpleDateFormat("HH:mm:ss",Locale.US).format(new Date()));
                    }
                    pause(1);
                }
                if(!stopped)host.status("Broker disconnected • retrying");
            }catch(Exception e){
                String reason=reason(e);if(!stopped)lastDrop=reason;
                if(!stopped)host.status(reason+" • retry in "+delay+" s");
            }finally{
                client=null;
                if(c!=null){
                    try{if(c.isConnected()){send(c,root+"availability","offline",true);c.disconnect(1000);}}catch(Exception ignored){}
                    try{c.disconnectForcibly(100,500,false);}catch(Exception ignored){}
                    try{c.close(true);}catch(Exception ignored){}
                }
            }
            if(!stopped){pause(delay);delay=Math.min(60,delay*2);}
        }
    }
}
