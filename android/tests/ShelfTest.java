package home.eddie.tv.pilot;
import java.util.*;
public class ShelfTest {
    static void eq(String x,String y){if(!x.equals(y))throw new AssertionError(x+" vs "+y);}
    public static void main(String[] args){
        for(String settings:Arrays.asList("com.android.tv.settings","com.android.settings")){
            if(!Shelf.canHide(settings))throw new AssertionError();
            eq(Shelf.visibilityLabel(settings,"Settings"),"Android Settings");
            Set<String> visibleIds=new LinkedHashSet<>(Arrays.asList(settings,"other"));
            Shelf before=new Shelf(null,visibleIds);
            eq(before.rest(visibleIds).toString(),"["+settings+", other]");
            visibleIds.remove(settings);
            eq(new Shelf(settings,visibleIds).slots[0],"");
            eq(before.rest(visibleIds).toString(),"[other]");
            visibleIds.add(settings);
            eq(new Shelf(settings,visibleIds).slots[0],settings);
        }
        if(Shelf.canHide("com.android.vending")||Shelf.canHide("ar.tvplayer.tv"))throw new AssertionError();
        eq(Shelf.visibilityLabel("other","Other"),"Other");
        System.out.println("PASS Android Settings label, hide, restore and protected apps");
        Set<String> apps=new HashSet<>(Arrays.asList("com.netflix.ninja","com.hulu.livingroomplus","ar.tvplayer.tv","com.wbd.stream","com.amazon.amazonvideo.livingroom","com.spotify.tv.android"));
        Shelf s=new Shelf(null,apps);
        eq(s.save(),"com.netflix.ninja,com.hulu.livingroomplus,com.wbd.stream,com.amazon.amazonvideo.livingroom,ar.tvplayer.tv");
        s.set(1,"com.netflix.ninja");eq(s.slots[0],"com.hulu.livingroomplus");eq(s.slots[1],"com.netflix.ninja");
        s.set(4,"");eq(s.slots[4],"");s.set(2,"com.spotify.tv.android");
        eq(new Shelf(s.save(),apps).save(),s.save());
        apps.remove("com.netflix.ninja");eq(new Shelf(s.save(),apps).slots[1],"");
        eq(new Shelf("ar.tvplayer.tv,ar.tvplayer.tv,notinstalled",apps).save(),"ar.tvplayer.tv,,,,");
        apps.add("com.plexapp.android");eq(new Shelf(null,apps).slots[0],"com.plexapp.android");
        eq(new Shelf(null,Collections.emptySet()).save(),",,,,");
        List<String> visible=Arrays.asList("a","b","c","d","e","f","g","g");
        Shelf row=new Shelf("b,a,hidden,,g",new HashSet<>(visible));
        eq(row.save(),"b,a,,,g");
        eq(row.rest(visible).toString(),"[c, d, e, f]");
        row.set(0,"f");eq(row.rest(visible).toString(),"[b, c, d, e]");
        row.set(1,"");eq(row.rest(visible).toString(),"[a, b, c, d, e]");
        for(int n=5;n<=185;n++)for(int i=0;i<n;i++){
            int up=Shelf.vertical(i,n,false),down=Shelf.vertical(i,n,true);
            if(up!=(i<5?-1:i-5)||down<i||down>=n||down-i>5||((i/5+1)*5<n&&down<=i))throw new AssertionError();
        }
        System.out.println("PASS visible grid, favorites exclusion, hidden entries, swaps, partial rows and navigation");
        for(int bits=0;bits<16;bits++)
            if(Shelf.leaveOnBack((bits&1)!=0,(bits&2)!=0,(bits&4)!=0,(bits&8)!=0)!=(bits==0))throw new AssertionError();
        System.out.println("PASS Back stays in launcher mode, standalone diagnostics can return");
        RestartGate g=new RestartGate();
        eq(g.claim(2000,10),"NO_APPROVAL");
        if(!g.open(false,100)||g.open(true,101))throw new AssertionError();
        eq(g.claim(2000,120),"ETV_TEST_OK");
        eq(g.claim(2000,121),"NO_APPROVAL");
        g.open(true,150);eq(g.claim(1000,152),"NO_APPROVAL");
        eq(g.claim(2000,154),"ETV_RESTART_ONCE");eq(g.claim(2000,155),"NO_APPROVAL");
        g.open(true,160);eq(g.claim(2000,20160),"NO_APPROVAL");
        g.open(true,20200);g.cancel("exit");eq(g.claim(2000,20201),"NO_APPROVAL");
        System.out.println("PASS local test, single use, shell only, expiry and cancel");
        System.out.println("PASS initial order, swapping, clearing, persistence, missing apps, deduplication, Plex and empty shelf");
    }
}
