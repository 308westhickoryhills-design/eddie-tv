package home.eddie.tv.pilot;

import static android.view.KeyEvent.*;

/** Deliberately narrow allowlist. Text, navigation, power and volume pass through. */
final class KeyRoute {
    static boolean allowed(int code){
        switch(code){
            case KEYCODE_TV_DATA_SERVICE: case KEYCODE_DVR: case KEYCODE_LAST_CHANNEL:
            case KEYCODE_TV_SATELLITE_BS: case KEYCODE_TV_SATELLITE_CS: case KEYCODE_TV_SATELLITE_SERVICE:
            case KEYCODE_TV_TELETEXT: case KEYCODE_TV_TIMER_PROGRAMMING: case KEYCODE_INFO:
            case KEYCODE_TV: case KEYCODE_GUIDE: case KEYCODE_TV_CONTENTS_MENU:
            case KEYCODE_TV_MEDIA_CONTEXT_MENU: case KEYCODE_TV_NETWORK:
            case KEYCODE_TV_RADIO_SERVICE: case KEYCODE_TV_ANTENNA_CABLE:
            case KEYCODE_TV_TERRESTRIAL_DIGITAL: case KEYCODE_TV_TERRESTRIAL_ANALOG:
            case KEYCODE_TV_SATELLITE: case KEYCODE_BOOKMARK:
            case KEYCODE_PROG_RED: case KEYCODE_PROG_GREEN:
            case KEYCODE_PROG_YELLOW: case KEYCODE_PROG_BLUE:
                return true;
            default:
                return code>=KEYCODE_F1 && code<=KEYCODE_F12 ||
                       code>=KEYCODE_VIDEO_APP_1 && code<=KEYCODE_VIDEO_APP_8 ||
                       code>=KEYCODE_FEATURED_APP_1 && code<=KEYCODE_FEATURED_APP_4 ||
                       code>=KEYCODE_DEMO_APP_1 && code<=KEYCODE_DEMO_APP_4;
        }
    }
    static String token(int code,int scan,String descriptor){
        if(!allowed(code)||descriptor==null||descriptor.isEmpty())return "";
        return code+":"+scan+":"+descriptor;
    }
    static final String TIVIMATE="ar.tvplayer.tv";
    static final String TV_PLUS="com.mitv.tvhome.mitvplus";
    private long lastLaunch=-1;
    boolean redirect(boolean enabled, String pkg, long now){
        if(!enabled || !TV_PLUS.equals(pkg))return false;
        if(lastLaunch>=0 && now-lastLaunch<15000)return false;
        lastLaunch=now;
        return true;
    }
    static boolean home(boolean active, int code, boolean original, boolean modified){
        return active && code==KEYCODE_HOME && original && !modified;
    }
    private String held="";
    private long since;
    boolean takeTail(String key, long time, boolean up, int repeat){
        if(key.isEmpty()||!held.equals(key)||since!=time||(!up&&repeat==0))return false;
        if(up)held="";
        return true;
    }
    void claim(String key,long time){held=key;since=time;}
}
