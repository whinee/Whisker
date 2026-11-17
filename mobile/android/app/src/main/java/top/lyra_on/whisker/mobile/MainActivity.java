package top.lyra_on.whisker.mobile;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;
import top.lyra_on.whisker.mobile.plugins.StorageBridgePlugin;
import top.lyra_on.whisker.mobile.plugins.WalBridgePlugin;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(StorageBridgePlugin.class);
        registerPlugin(WalBridgePlugin.class);
        super.onCreate(savedInstanceState);
    }
}
