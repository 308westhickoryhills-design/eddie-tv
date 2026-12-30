package home.eddie.tv.pilot;

/** A grant exists only in the running app, and can be taken only once. */
final class ShortcutGate {
    static final long TTL=20000;
    private long start;
    private boolean open,taken;
    static boolean upgrade(boolean opted,long prior,long current,boolean connected){
        return opted&&prior>0&&current>prior&&!connected;
    }
    synchronized boolean waiting(long now){
        if(now<start||now-start>=TTL)cancel();
        return open;
    }
    synchronized boolean begin(long now){
        if(waiting(now))return false;
        start=now;open=true;taken=false;return true;
    }
    synchronized String claim(int uid,long now,boolean connected){
        if(uid!=2000||!waiting(now)||taken||connected)return "NO_APPROVAL";
        taken=true;
        return "ETV_SHORTCUT_ONCE";
    }
    synchronized void cancel(){open=false;taken=false;}
}
