package home.eddie.tv.pilot;
import java.io.*;
public class GateTest{
 public static void main(String[] args)throws Exception{
  String request="GET /report HTTP/1.1\r\nHost: tv\r\nX-Eddie-Pin: 87654321\r\n\r\n";
  int n=0;
  for(String r:new String[]{request,request.toLowerCase().replace("get","GET").replace("http","HTTP"),request.replace("GET","POST"),request.replace("/report","/reboot"),request.replace("87654321","12345678"),"GET /report HTTP/1.1\r\n\r\n",request.substring(0,25),request.replace("tv",new String(new char[5000]))}){
   boolean ok=Gate.allowed(new ByteArrayInputStream(r.getBytes()),"87654321");
   if(ok!=(n++<2)||new String(Gate.response(ok,"private")).contains("private")!=ok)throw new AssertionError(n);
  }System.out.println(n+" checks passed");
 }
}
