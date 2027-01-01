import android.net.*;
import android.net.wifi.WifiNetworkSpecifier;
import android.net.wifi.aware.WifiAwareNetworkSpecifier;
class NetworkSurface {
    static Object[] api(EthernetNetworkSpecifier e, L2capNetworkSpecifier l,
                        WifiNetworkSpecifier w, WifiAwareNetworkSpecifier a, NetworkSpecifier n) {
        return new Object[] {e.canBeSatisfiedBy(n),l.canBeSatisfiedBy(n),l.redact(),
            w.canBeSatisfiedBy(n),w.redact(),a.canBeSatisfiedBy(n)};
    }
}
