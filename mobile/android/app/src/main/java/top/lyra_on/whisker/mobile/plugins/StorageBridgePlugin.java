package top.lyra_on.whisker.mobile.plugins;

import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.Settings;
import android.util.Base64;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

@CapacitorPlugin(name = "StorageBridge")
public class StorageBridgePlugin extends Plugin {

    private static final String DEFAULT_SYSTEMS_ROOT = "/storage/emulated/0/systems";

    @PluginMethod
    public void checkPermissions(PluginCall call) {
        JSObject ret = new JSObject();
        boolean hasManagePermission = false;

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            hasManagePermission = Environment.isExternalStorageManager();
        } else {
            hasManagePermission = true;
        }

        ret.put("granted", hasManagePermission);
        ret.put("canManageExternalStorage", hasManagePermission);
        ret.put("message", hasManagePermission ? "MANAGE_EXTERNAL_STORAGE is active" : "MANAGE_EXTERNAL_STORAGE required for /storage/emulated/0/systems/");
        call.resolve(ret);
    }

    @PluginMethod
    public void requestPermissions(PluginCall call) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            if (!Environment.isExternalStorageManager()) {
                try {
                    Intent intent = new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION);
                    intent.setData(Uri.parse("package:" + getContext().getPackageName()));
                    getActivity().startActivity(intent);
                } catch (Exception e) {
                    Intent fallback = new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION);
                    getActivity().startActivity(fallback);
                }
            }
        }
        checkPermissions(call);
    }

    @PluginMethod
    public void listSystems(PluginCall call) {
        String subpath = call.getString("subpath", "");
        File rootDir = new File(DEFAULT_SYSTEMS_ROOT);
        if (!subpath.isEmpty()) {
            rootDir = new File(rootDir, subpath);
        }

        if (!rootDir.exists()) {
            rootDir.mkdirs();
        }

        File[] files = rootDir.listFiles();
        JSArray items = new JSArray();

        if (files != null) {
            for (File file : files) {
                JSObject item = new JSObject();
                item.put("name", file.getName());
                item.put("path", file.getAbsolutePath());
                item.put("isDirectory", file.isDirectory());
                item.put("size", file.length());
                item.put("lastModified", file.lastModified());

                String name = file.getName();
                String ext = name.contains(".") ? name.substring(name.lastIndexOf(".") + 1) : "";
                item.put("extension", ext);

                String category = "notes";
                if (file.getAbsolutePath().contains("Music") || ext.equalsIgnoreCase("flac") || ext.equalsIgnoreCase("mp3")) {
                    category = "music";
                } else if (file.getAbsolutePath().contains("Education") || ext.equalsIgnoreCase("pdf") || ext.equalsIgnoreCase("tex")) {
                    category = "coursework";
                } else if (file.isDirectory()) {
                    category = "system";
                }
                item.put("category", category);

                items.put(item);
            }
        }

        JSObject ret = new JSObject();
        ret.put("files", items);
        ret.put("rootPath", rootDir.getAbsolutePath());
        call.resolve(ret);
    }

    @PluginMethod
    public void readFile(PluginCall call) {
        String path = call.getString("path");
        String encoding = call.getString("encoding", "utf8");

        if (path == null) {
            call.reject("File path must be provided");
            return;
        }

        File file = new File(path);
        if (!file.exists() || !file.isFile()) {
            call.reject("File not found: " + path);
            return;
        }

        try (FileInputStream fis = new FileInputStream(file)) {
            byte[] data = new byte[(int) file.length()];
            fis.read(data);

            JSObject ret = new JSObject();
            if ("base64".equalsIgnoreCase(encoding)) {
                String encoded = Base64.encodeToString(data, Base64.NO_WRAP);
                ret.put("content", encoded);
                ret.put("encoding", "base64");
            } else {
                String text = new String(data, StandardCharsets.UTF_8);
                ret.put("content", text);
                ret.put("encoding", "utf8");
            }
            call.resolve(ret);
        } catch (IOException e) {
            call.reject("Failed reading file: " + e.getMessage());
        }
    }

    @PluginMethod
    public void writeFile(PluginCall call) {
        String path = call.getString("path");
        String content = call.getString("content", "");
        String encoding = call.getString("encoding", "utf8");

        if (path == null) {
            call.reject("File path must be provided");
            return;
        }

        File file = new File(path);
        File parent = file.getParentFile();
        if (parent != null && !parent.exists()) {
            parent.mkdirs();
        }

        try (FileOutputStream fos = new FileOutputStream(file)) {
            byte[] bytes;
            if ("base64".equalsIgnoreCase(encoding)) {
                bytes = Base64.decode(content, Base64.NO_WRAP);
            } else {
                bytes = content.getBytes(StandardCharsets.UTF_8);
            }
            fos.write(bytes);

            JSObject ret = new JSObject();
            ret.put("success", true);
            ret.put("bytesWritten", bytes.length);
            call.resolve(ret);
        } catch (IOException e) {
            call.reject("Failed writing file: " + e.getMessage());
        }
    }

    @PluginMethod
    public void deleteFile(PluginCall call) {
        String path = call.getString("path");
        if (path == null) {
            call.reject("File path must be provided");
            return;
        }

        File file = new File(path);
        boolean deleted = file.delete();
        JSObject ret = new JSObject();
        ret.put("success", deleted);
        call.resolve(ret);
    }

    @PluginMethod
    public void stat(PluginCall call) {
        String path = call.getString("path");
        if (path == null) {
            call.reject("File path must be provided");
            return;
        }

        File file = new File(path);
        if (!file.exists()) {
            call.reject("File not found: " + path);
            return;
        }

        JSObject item = new JSObject();
        item.put("name", file.getName());
        item.put("path", file.getAbsolutePath());
        item.put("isDirectory", file.isDirectory());
        item.put("size", file.length());
        item.put("lastModified", file.lastModified());
        call.resolve(item);
    }
}
