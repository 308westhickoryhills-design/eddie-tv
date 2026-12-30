package home.eddie.tv.pilot;
import java.io.*;
import java.nio.charset.StandardCharsets;
final class Gate {
 static boolean allowed(InputStream in,String pin)throws IOException{
  StringBuilder b=new StringBuilder();long until=System.nanoTime()+2000000000L;
  while(b.length()<4096 && System.nanoTime()<until){
   int n=in.read();if(n<0)return false;b.append((char)n);
   if(n==10 && b.toString().endsWith("\r\n\r\n")){
    String[] h=b.toString().split("\r\n");
    if(!h[0].matches("GET /report HTTP/1[.][01]"))return false;
    for(String s:h)if(s.equalsIgnoreCase("X-Eddie-Pin: "+pin))return true;
    return false;
   }
  }return false;
 }
 static byte[] response(boolean ok,String body){
  String data=ok?body:"{}";
  return ("HTTP/1.1 "+(ok?"200 OK":"403 Forbidden")+"\r\nContent-Type: application/json; charset=utf-8\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: "+data.getBytes(StandardCharsets.UTF_8).length+"\r\n\r\n"+data).getBytes(StandardCharsets.UTF_8);
 }
}
