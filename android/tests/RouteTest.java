package home.eddie.tv.pilot;
public class RouteTest {
    static void require(boolean ok){if(!ok)throw new AssertionError();}
    public static void main(String[] args){
        for(int key:new int[]{0,3,4,5,6,7,19,20,21,22,23,24,25,26,29,62,66,67,82,85,91,164,177,178,179,180,181,182,219,223,224}){
            require(!KeyRoute.allowed(key));
        }
        require(Startup.eligible(true,34,35,41000));
        require(Startup.eligible(true,34,36,119999));
        require(!Startup.eligible(false,34,35,41000));
        require(!Startup.eligible(true,35,35,41000)); // refresh, update, rebind, normal resume
        require(!Startup.eligible(true,35,34,41000));
        require(!Startup.eligible(true,-1,35,41000));
        require(!Startup.eligible(true,35,-1,41000));
        require(!Startup.eligible(true,34,35,120000));
        Startup boot=new Startup();
        require(!boot.accept(Startup.GOOGLE,Startup.ACTIVITY,false,true,43000,5));
        boot.begin();
        for(String name:new String[]{KeyRoute.TV_PLUS,"com.netflix.ninja","android","com.google.android.apps.tv.launcherx.fake",null}){
            require(!boot.accept(name,Startup.ACTIVITY,true,true,43000,5));
        }
        require(!boot.accept(Startup.GOOGLE,"Other",false,true,43000,5));
        require(!boot.accept(Startup.GOOGLE,Startup.ACTIVITY,false,false,43000,5));
        require(!boot.accept(Startup.GOOGLE,Startup.ACTIVITY,false,true,43000,3200));
        require(boot.accept(Startup.GOOGLE,Startup.ACTIVITY,false,true,43000,7));
        require(!boot.armed());
        require(!boot.accept(Startup.GOOGLE,Startup.ACTIVITY,false,true,43001,1));
        boot.begin();require(boot.stop());require(!boot.stop());
        require(!boot.accept(Startup.GOOGLE,Startup.ACTIVITY,true,true,44000,12));
        boot.begin();
        require(boot.accept(Startup.GOOGLE,"android.view.View",true,true,45000,2));
        boot.begin();
        require(!boot.accept(Startup.GOOGLE,Startup.ACTIVITY,true,true,120000,2));
        System.out.println("PASS reboot detection, same-boot exclusion, opt-in, deadline, locked display, Google TV filter, stale events, cancellation and single launch");
        String tv=KeyRoute.token(170,377,"paired");
        require(!tv.isEmpty());
        require(!tv.equals(KeyRoute.token(170,377,"other")));
        require(!tv.equals(KeyRoute.token(170,378,"paired")));
        require(KeyRoute.token(170,377,null).isEmpty());
        KeyRoute r=new KeyRoute();
        require(!r.takeTail(tv,1,false,0));
        r.claim(tv,1);
        require(!r.takeTail("other",1,true,0));
        require(r.takeTail(tv,1,false,1));
        require(!r.takeTail(tv,3,true,0));
        require(r.takeTail(tv,1,true,0));
        require(!r.takeTail(tv,1,true,0));
        require(!KeyRoute.home(false,3,true,false));
        require(!KeyRoute.home(true,3,false,false));
        require(!KeyRoute.home(true,3,true,true));
        require(!KeyRoute.home(true,26,true,false));
        require(KeyRoute.home(true,3,true,false));
        require(!r.redirect(false,KeyRoute.TV_PLUS,0));
        require(!r.redirect(true,"com.mitv.tvhome.atv",1));
        require(!r.redirect(true,"ar.tvplayer.tv",2));
        require(!r.redirect(true,"com.mitv.tvhome.mitvplus.fake",5));
        require(r.redirect(true,KeyRoute.TV_PLUS,23));
        require(!r.redirect(true,KeyRoute.TV_PLUS,15022));
        require(r.redirect(true,KeyRoute.TV_PLUS,15023));
        System.out.println("PASS opt-in Home, repeat guards, TV+ package restriction, cooldown and disabled fallback");
        System.out.println("PASS shortcut allowlist, protected keys, device matching, repeats and release");
    }
}
