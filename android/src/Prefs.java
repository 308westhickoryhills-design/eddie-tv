package home.eddie.tv.pilot;
import android.content.*;
import android.security.keystore.*;
import android.util.Base64;
import java.security.KeyStore;
import java.nio.charset.StandardCharsets;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import java.util.UUID;

final class Prefs {
    static final String ALIAS="EddieTvMqttV1";
    static SharedPreferences get(Context c){return c.getSharedPreferences("broker",0);}
    static String id(Context c){
        SharedPreferences p=get(c);String id=p.getString("id","");
        if(id.isEmpty()){id=UUID.randomUUID().toString().replace("-","").substring(0,12);p.edit().putString("id",id).apply();}
        return id;
    }
    private static synchronized SecretKey key() throws Exception{
        KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
        if(ks.containsAlias(ALIAS))return (SecretKey)ks.getKey(ALIAS,null);
        KeyGenerator gen=KeyGenerator.getInstance("AES","AndroidKeyStore");
        gen.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
          .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return gen.generateKey();
    }
    static String encrypt(String password)throws Exception{
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());
        byte[] enc=cipher.doFinal(password.getBytes(StandardCharsets.UTF_8));
        return Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP)+":"+Base64.encodeToString(enc,Base64.NO_WRAP);
    }
    static String decrypt(String data)throws Exception{
        String[] parts=data.split(":");Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(parts[0],0)));
        return new String(cipher.doFinal(Base64.decode(parts[1],0)),StandardCharsets.UTF_8);
    }
}
