package home.eddie.tv.pilot;

import android.media.MediaDrm;
import java.util.Locale;

final class Signal {
    private Signal() {}
    static String hdcp(int value) {
        switch (value) {
        case MediaDrm.HDCP_LEVEL_UNKNOWN: return "Unknown";
        case MediaDrm.HDCP_NONE: return "None";
        case MediaDrm.HDCP_V1: return "1.x";
        case MediaDrm.HDCP_V2: return "2.0";
        case MediaDrm.HDCP_V2_1: return "2.1";
        case MediaDrm.HDCP_V2_2: return "2.2";
        case MediaDrm.HDCP_V2_3: return "2.3";
        case MediaDrm.HDCP_NO_DIGITAL_OUTPUT: return "No digital output";
        default: return "Unrecognized";
        }
    }
    static String mode(int width, int height, float rate) {
        return String.format(Locale.US, "%d x %d @ %.2f Hz", width, height, rate);
    }
}
