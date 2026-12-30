package home.eddie.tv.pilot;
import android.content.*;
import android.content.pm.*;

/** Native Home requires Android to resolve MAIN/HOME here. */
public final class Home extends Room {
    static boolean isDefault(Context c){
        try{
            ResolveInfo r=c.getPackageManager().resolveActivity(
              new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME),PackageManager.MATCH_DEFAULT_ONLY);
            return r!=null&&r.activityInfo!=null&&Home.class.getName().equals(r.activityInfo.name)
                &&c.getPackageName().equals(r.activityInfo.packageName);
        }catch(RuntimeException denied){return false;}
    }
    @Override protected void onPause(){homeFocused=false;super.onPause();}
}
