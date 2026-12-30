package home.eddie.tv.pilot;
import org.json.JSONObject;
public class Probe {
 public static void main(String[] args)throws Exception{
   Link l=new Link("probe","tcp://127.0.0.1:18887","pilot","probe","homeassistant",new Link.Host(){
    public void status(String s){System.out.println(s);}
    public JSONObject sample()throws Exception{
     return new JSONObject().put("launcher","Eddie TV").put("shortcuts","Connected").put("reboot","Locked").put("pressure","Normal").put("ram",605).put("display","1920 x 1080").put("owner","Standard").put("storage",23000)
       .put("build","demo").put("uptime",100).put("apps",1).put("inventory",new JSONObject().put("com.netflix.ninja","Netflix"));
    }
   });
   Thread t=new Thread(l);t.start();
   int input;while((input=System.in.read())!=-1){
       if(!(input==83?l.requestShortcut():input==65?l.requestManager():l.requestCheck()))throw new AssertionError("offline");
   }
   l.stop();t.join(20000);if(t.isAlive())System.exit(1);
 }
}
