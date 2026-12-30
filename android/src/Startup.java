package home.eddie.tv.pilot;

/** One short, opt-in startup window. No polling or stored activity history. */
final class Startup {
    static final String GOOGLE="com.google.android.apps.tv.launcherx";
    static final String ACTIVITY=GOOGLE+".home.HomeActivity";
    static final long LIMIT=120000;
    static final String ON="open_on_reboot", SEEN="handled_boot", STATUS="boot_summary";
    static boolean eligible(boolean enabled,int previous,int current,long uptime){
        return enabled && previous>=0 && current>previous && uptime>=0 && uptime<LIMIT;
    }
    private boolean active;
    boolean armed(){return active;}
    void begin(){active=true;}
    boolean stop(){boolean was=active;active=false;return was;}
    boolean accept(String pkg,String cls,boolean content,boolean usable,long uptime,long age){
        if(!active||uptime>=LIMIT||age<0||age>2000||!usable||!GOOGLE.equals(pkg))return false;
        if(!content&&!ACTIVITY.equals(cls))return false;
        active=false;
        return true;
    }
}
