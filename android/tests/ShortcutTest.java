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
    System.out.println("PASS update-only opt-in, same-version disable, wrong UID, expiry, connection and duplicate protection");
 }
}
