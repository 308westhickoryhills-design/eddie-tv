package home.eddie.tv.pilot;

import java.util.*;

/** Five local shortcuts. Empty positions stay empty once the user edits the shelf. */
final class Shelf {
    static final int COUNT=5;
    // This preference only filters Eddie tiles. System Settings remains available via the cog.
    static boolean canHide(String id){
        return !"com.android.vending".equals(id)&&!KeyRoute.TIVIMATE.equals(id);
    }
    static String visibilityLabel(String id,String label){
        return "com.android.tv.settings".equals(id)||"com.android.settings".equals(id)
            ?"Android Settings":label;
    }
    private static final String[] ORDER={
        "com.plexapp.android","com.netflix.ninja","com.hulu.livingroomplus",
        "com.wbd.stream","com.amazon.amazonvideo.livingroom","ar.tvplayer.tv",
        "com.google.android.youtube.tv","com.disney.disneyplus","com.spotify.tv.android"
    };
    final String[] slots=new String[COUNT];
    Shelf(String saved, Set<String> installed){
        Arrays.fill(slots,"");
        Set<String> used=new HashSet<>();
        if(saved==null){
            int i=0;
            for(String app:ORDER)if(installed.contains(app)&&used.add(app)){
                slots[i++]=app;if(i==COUNT)break;
            }
        }else{
            String[] names=saved.split(",",-1);
            for(int i=0;i<Math.min(COUNT,names.length);i++){
                String name=names[i];
                if(installed.contains(name)&&used.add(name))slots[i]=name;
            }
        }
    }
    void set(int pos,String app){
        int previous=Arrays.asList(slots).indexOf(app);
        if(!app.isEmpty()&&previous>=0)slots[previous]=slots[pos];
        slots[pos]=app;
    }
    List<String> rest(Collection<String> visible){
        LinkedHashSet<String> remaining=new LinkedHashSet<>(visible);
        remaining.removeAll(Arrays.asList(slots));
        remaining.remove("");
        return new ArrayList<>(remaining);
    }
    // Slot 0..4 is Favorites. Additional rows follow in display order.
    static int vertical(int i,int count,boolean down){
        if(!down)return i<COUNT?-1:i-COUNT;
        int next=(i/COUNT+1)*COUNT;
        return next>=count?i:Math.min(i+COUNT,count-1);
    }
    static boolean leaveOnBack(boolean nativeScreen,boolean shortcut,boolean boot,boolean resolved){
        return !(nativeScreen||shortcut||boot||resolved);
    }
    String save(){return String.join(",",slots);}
}
