package home.eddie.tv.pilot;
import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.*;

/** Read by the paired ADB shell. No method for creating a grant from outside the UI. */
public final class LocalCheck extends ContentProvider {
    static final RestartGate gate=new RestartGate();
    public boolean onCreate(){return true;}
    public Cursor query(Uri uri,String[] projection,String selection,String[] args,String order){
        int uid=Binder.getCallingUid();
        if(uid!=2000)throw new SecurityException("ADB shell only");
        String result;
        switch(uri.getPath()){
            case "/shortcut_policy":result=ShortcutGuard.feedback(uid,"policy");break;
            case "/shortcut_listed":result=ShortcutGuard.feedback(uid,"listed");break;
            case "/shortcut":result=ShortcutGuard.grant.claim(uid,SystemClock.elapsedRealtime(),Shortcut.connected);break;
            case "/claim":result=gate.claim(uid,SystemClock.elapsedRealtime());break;
            case "/apps":result=Manager.claim(getContext(),uid);break;
            case "/home":result=Room.homeFocused?"ETV_HOME_READY":"HOME_NOT_FOCUSED";break;
            default:throw new IllegalArgumentException("Unknown check");
        }
        MatrixCursor c=new MatrixCursor(new String[]{"verdict"});
        c.addRow(new Object[]{result});
        return c;
    }
    public String getType(Uri uri){return null;}
    public Uri insert(Uri uri,ContentValues values){throw new UnsupportedOperationException();}
    public int delete(Uri uri,String selection,String[] args){throw new UnsupportedOperationException();}
    public int update(Uri uri,ContentValues values,String selection,String[] args){throw new UnsupportedOperationException();}
}
