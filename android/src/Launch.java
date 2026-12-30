package home.eddie.tv.pilot;
import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.widget.Toast;
public class Launch extends Activity {
    protected void onCreate(Bundle b){
        super.onCreate(b);
        String dest=getIntent().getDataString();
        if("eddietv://launch/manage".equals(dest)){
            startActivity(new Intent(this,Manager.class));
            finish();return;
        }
        if("eddietv://launch/room".equals(dest)){
            startActivity(new Intent(this,Room.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP));
            finish();
            return;
        }
        if("eddietv://launch/apps".equals(dest)||"eddietv://launch/controls".equals(dest)){
            startActivity(new Intent(this,Tools.class).putExtra("apps",dest.endsWith("/apps")));
            finish();
            return;
        }
        String pkg=null;
        if(dest!=null)switch(dest){
            case "eddietv://launch/hulu":pkg="com.hulu.livingroomplus";break;
            case "eddietv://launch/max":pkg="com.wbd.stream";break;
            case "eddietv://launch/prime":pkg="com.amazon.amazonvideo.livingroom";break;
            case "eddietv://launch/netflix":pkg="com.netflix.ninja";break;
            case "eddietv://launch/youtube":pkg="com.google.android.youtube.tv";break;
            case "eddietv://launch/plex":pkg="com.plexapp.android";break;
            case "eddietv://launch/tivimate":pkg="ar.tvplayer.tv";break;
            case "eddietv://launch/disney":pkg="com.disney.disneyplus";break;
            case "eddietv://launch/spotify":pkg="com.spotify.tv.android";break;
        }
        if(pkg!=null){
            try{
                Intent launch=getPackageManager().getLeanbackLaunchIntentForPackage(pkg);
                if(launch==null)Toast.makeText(this,"No TV launcher found for "+pkg,Toast.LENGTH_LONG).show();
                else startActivity(launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            }catch(RuntimeException e){Toast.makeText(this,"App launch unavailable",Toast.LENGTH_SHORT).show();}
        }
        finish();
    }
}
