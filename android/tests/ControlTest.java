package home.eddie.tv.pilot;

public final class ControlTest {
    static void check(boolean b){if(!b)throw new AssertionError();}
    static void deny(ControlGate g,long now){check(g.take(2000,now,true).equals("NO_APPROVAL"));}
    public static void main(String[] args){
        ControlGate g=new ControlGate();
        deny(g,20);
        for(String id:new String[]{"home.eddie.tv.pilot","com.mitv.tvhome.mitvplus","com.netflix.ninja","com.android.tv.settings","com.google.android.apps.tv.launcherx","com.google.android.tungsten.setupwraith","ar.tvplayer.tv","android","com.mitv.gallery.extra"}){
            check(!g.begin(id,0,true,-1,false,true,0));
            check(!g.begin(id,3,false,0,false,true,0));
        }
        String[] known={"com.mitv.tvhome.atv","com.mitv.gallery","com.google.android.play.games","com.instagram.airwave"};
        check(java.util.Arrays.equals(known,ControlGate.IDS));
        for(int i=0;i<known.length;i++){
            String id=known[i];
            check(!g.begin(id,0,true,-1,true,true,0));
            check(!g.begin(id,0,true,-1,false,false,0));
            check(!g.begin(id,3,false,-1,false,true,0));
            for(int initial=0;initial<=1;initial++){
                check(g.begin(id,initial,true,-1,false,true,120));
                check(!g.begin(id,initial,true,-1,false,true,121));
                check(g.take(1000,130,true).equals("NO_APPROVAL"));
                check(g.take(2000,140,true).equals("ETV_APP_"+i+"_OFF"));
                deny(g,145);check(!g.observe(initial,true,146));
                check(g.observe(3,false,147));
                check(g.begin(id,3,false,initial,false,false,180));
                check(g.take(2000,190,true).equals("ETV_APP_"+i+(initial==0?"_DEFAULT":"_ON")));
                check(g.observe(initial,true,200));
            }
        }
        check(g.begin("",0,true,0,false,false,10));
        check(g.take(2000,15,true).equals("ETV_APPS_TEST"));deny(g,20);
        check(g.begin(known[1],0,true,-1,false,true,100));deny(g,20100);
        check(g.begin(known[1],0,true,-1,false,true,22000));g.cancel(g.code,"paused");deny(g,22001);
        check(g.begin(known[1],0,true,-1,false,true,25000));
        check(g.take(2000,25010,false).equals("NO_APPROVAL"));deny(g,25011);
        System.out.println("PASS protected packages, native Home and favorites guards, one-use requests, cancellation and original-state restore");
    }
}
