package top.lyra_on.whisker.mobile;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;
import top.lyra_on.whisker.mobile.plugins.StorageBridgePlugin;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(StorageBridgePlugin.class);
        super.onCreate(savedInstanceState);
    }
}
