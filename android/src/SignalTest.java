package home.eddie.tv.pilot;
public class SignalTest {
    public static void main(String[] args) {
        int[] raw = {0,1,2,3,4,5,6,Integer.MAX_VALUE,-1,7};
        String[] expected = {"Unknown","None","1.x","2.0","2.1","2.2","2.3","No digital output","Unrecognized","Unrecognized"};
        for (int i=0;i<raw.length;i++) {
            if (!Signal.hdcp(raw[i]).equals(expected[i])) throw new AssertionError("HDCP "+raw[i]);
        }
        if (!Signal.mode(1280,720,59.94f).equals("1280 x 720 @ 59.94 Hz")) throw new AssertionError();
        if (!Signal.mode(1920,1080,60f).equals("1920 x 1080 @ 60.00 Hz")) throw new AssertionError();
        System.out.println("10 HDCP mappings and 2 display mode checks passed");
    }
}
