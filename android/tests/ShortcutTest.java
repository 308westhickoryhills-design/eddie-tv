package home.eddie.tv.pilot;
public class ShortcutTest {
 static void check(boolean ok){if(!ok)throw new AssertionError();}
 public static void main(String[] args){
    for(boolean opt:new boolean[]{false,true})for(boolean online:new boolean[]{false,true})
      for(long b:new long[]{0,12,13,14})
        check(ShortcutGate.upgrade(opt,b,13,online)==(opt&&!online&&b==12));
    ShortcutGate g=new ShortcutGate();
    check(g.claim(2000,42,false).equals("NO_APPROVAL"));
    check(g.begin(100));check(!g.begin(110));
    check(g.claim(1000,101,false).equals("NO_APPROVAL"));
    check(g.claim(2000,110,true).equals("NO_APPROVAL"));
    check(g.claim(2000,112,false).equals("ETV_SHORTCUT_ONCE"));
    check(g.claim(2000,120,false).equals("NO_APPROVAL"));
    check(g.begin(20200));check(g.claim(2000,40200,false).equals("NO_APPROVAL"));
    check(g.begin(40300));g.cancel();check(g.claim(2000,40310,false).equals("NO_APPROVAL"));
    check(g.begin(50000));long old=g.token();
    check(g.progress(50001).equals("Waiting for Home Assistant · 20s"));
    check(g.progress(69001).endsWith("1s"));check(g.progress(70000).isEmpty());
    check(g.begin(70001));check(!g.sendFailed(old,70002));
    check(g.claim(2000,70003,false).equals("ETV_SHORTCUT_ONCE"));
    check(g.progress(70004).startsWith("HA responded"));
    check(!g.sendFailed(g.token(),70005));g.cancel();
    check(g.progress(70006).isEmpty());
    check(g.begin(70010));check(g.sendFailed(g.token(),70011));check(!g.waiting(70012));
    System.out.println("PASS repair progress, elapsed time, late MQTT failure, claim, cancel and failure");
    System.out.println("PASS update-only opt-in, same-version disable, wrong UID, expiry, connection and duplicate protection");
 }
}
