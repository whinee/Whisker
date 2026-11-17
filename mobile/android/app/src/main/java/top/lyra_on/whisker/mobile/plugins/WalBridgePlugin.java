package top.lyra_on.whisker.mobile.plugins;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

@CapacitorPlugin(name = "WalBridge")
public class WalBridgePlugin extends Plugin {

    private static final String DB_NAME = "whisker_wal.db";
    private static final int DB_VERSION = 1;
    private static final String TABLE_WAL = "wal_mutations";

    private WalDatabaseHelper dbHelper;

    private static class WalDatabaseHelper extends SQLiteOpenHelper {
        public WalDatabaseHelper(Context context) {
            super(context, DB_NAME, null, DB_VERSION);
        }

        @Override
        public void onConfigure(SQLiteDatabase db) {
            super.onConfigure(db);
            // Explicitly enable SQLite Write-Ahead Logging (WAL)
            db.enableWriteAheadLogging();
        }

        @Override
        public void onCreate(SQLiteDatabase db) {
            db.execSQL("CREATE TABLE IF NOT EXISTS " + TABLE_WAL + " (" +
                "id TEXT PRIMARY KEY, " +
                "timestamp INTEGER, " +
                "mutation_type TEXT, " +
                "entity_id TEXT, " +
                "payload TEXT, " +
                "synced INTEGER DEFAULT 0, " +
                "retry_count INTEGER DEFAULT 0, " +
                "last_error TEXT);");
            db.execSQL("CREATE INDEX IF NOT EXISTS idx_wal_synced ON " + TABLE_WAL + "(synced);");
            db.execSQL("CREATE INDEX IF NOT EXISTS idx_wal_timestamp ON " + TABLE_WAL + "(timestamp);");
        }

        @Override
        public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
            // Schema migration hook
        }
    }

    @Override
    public void load() {
        super.load();
        dbHelper = new WalDatabaseHelper(getContext());
    }

    private synchronized SQLiteDatabase getDb() {
        if (dbHelper == null) {
            dbHelper = new WalDatabaseHelper(getContext());
        }
        return dbHelper.getWritableDatabase();
    }

    @PluginMethod
    public void getWalStatus(PluginCall call) {
        try {
            SQLiteDatabase db = getDb();
            boolean isWal = db.isWriteAheadLoggingEnabled();
            int pendingCount = 0;
            int totalCount = 0;

            Cursor cPending = db.rawQuery("SELECT COUNT(*) FROM " + TABLE_WAL + " WHERE synced = 0", null);
            if (cPending.moveToFirst()) {
                pendingCount = cPending.getInt(0);
            }
            cPending.close();

            Cursor cTotal = db.rawQuery("SELECT COUNT(*) FROM " + TABLE_WAL, null);
            if (cTotal.moveToFirst()) {
                totalCount = cTotal.getInt(0);
            }
            cTotal.close();

            JSObject ret = new JSObject();
            ret.put("walEnabled", isWal);
            ret.put("journalMode", "WAL");
            ret.put("pendingCount", pendingCount);
            ret.put("totalCount", totalCount);
            ret.put("databaseName", DB_NAME);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("Failed getting WAL status: " + e.getMessage());
        }
    }

    @PluginMethod
    public void enqueue(PluginCall call) {
        String id = call.getString("id");
        Long timestamp = call.getLong("timestamp", System.currentTimeMillis());
        String mutationType = call.getString("mutationType");
        String entityId = call.getString("entityId");
        JSObject payloadObj = call.getObject("payload");

        if (id == null || mutationType == null || entityId == null) {
            call.reject("id, mutationType, and entityId are required");
            return;
        }

        String payloadStr = payloadObj != null ? payloadObj.toString() : "{}";

        try {
            SQLiteDatabase db = getDb();
            ContentValues cv = new ContentValues();
            cv.put("id", id);
            cv.put("timestamp", timestamp);
            cv.put("mutation_type", mutationType);
            cv.put("entity_id", entityId);
            cv.put("payload", payloadStr);
            cv.put("synced", 0);
            cv.put("retry_count", 0);
            cv.put("last_error", (String) null);

            long rowId = db.insertWithOnConflict(TABLE_WAL, null, cv, SQLiteDatabase.CONFLICT_REPLACE);
            JSObject ret = new JSObject();
            ret.put("success", rowId != -1);
            ret.put("id", id);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("Failed enqueuing mutation into SQLite WAL: " + e.getMessage());
        }
    }

    @PluginMethod
    public void getPendingMutations(PluginCall call) {
        try {
            SQLiteDatabase db = getDb();
            Cursor cursor = db.query(
                TABLE_WAL,
                null,
                "synced = 0",
                null,
                null,
                null,
                "timestamp ASC"
            );

            JSArray mutations = new JSArray();
            while (cursor.moveToNext()) {
                JSObject item = cursorToMutation(cursor);
                mutations.put(item);
            }
            cursor.close();

            JSObject ret = new JSObject();
            ret.put("mutations", mutations);
            ret.put("count", mutations.length());
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("Failed querying pending mutations: " + e.getMessage());
        }
    }

    @PluginMethod
    public void getAllMutations(PluginCall call) {
        int limit = call.getInt("limit", 100);
        try {
            SQLiteDatabase db = getDb();
            Cursor cursor = db.query(
                TABLE_WAL,
                null,
                null,
                null,
                null,
                null,
                "timestamp DESC",
                String.valueOf(limit)
            );

            JSArray mutations = new JSArray();
            while (cursor.moveToNext()) {
                JSObject item = cursorToMutation(cursor);
                mutations.put(item);
            }
            cursor.close();

            JSObject ret = new JSObject();
            ret.put("mutations", mutations);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("Failed querying mutations: " + e.getMessage());
        }
    }

    @PluginMethod
    public void markSynced(PluginCall call) {
        String id = call.getString("id");
        JSArray ids = call.getArray("ids");

        try {
            SQLiteDatabase db = getDb();
            ContentValues cv = new ContentValues();
            cv.put("synced", 1);
            cv.put("last_error", (String) null);

            int updated = 0;
            if (id != null) {
                updated += db.update(TABLE_WAL, cv, "id = ?", new String[]{id});
            } else if (ids != null) {
                for (int i = 0; i < ids.length(); i++) {
                    String itemId = ids.getString(i);
                    updated += db.update(TABLE_WAL, cv, "id = ?", new String[]{itemId});
                }
            }

            JSObject ret = new JSObject();
            ret.put("success", true);
            ret.put("updatedCount", updated);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("Failed marking synced: " + e.getMessage());
        }
    }

    @PluginMethod
    public void clearSynced(PluginCall call) {
        try {
            SQLiteDatabase db = getDb();
            int deleted = db.delete(TABLE_WAL, "synced = 1", null);
            JSObject ret = new JSObject();
            ret.put("success", true);
            ret.put("deletedCount", deleted);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("Failed clearing synced mutations: " + e.getMessage());
        }
    }

    @PluginMethod
    public void drainQueue(PluginCall call) {
        String endpoint = call.getString("endpoint", "http://100.86.1.30:8000/api/v1/sync");
        new Thread(() -> {
            try {
                SQLiteDatabase db = getDb();
                Cursor cursor = db.query(TABLE_WAL, null, "synced = 0", null, null, null, "timestamp ASC");
                int syncedCount = 0;
                int errorCount = 0;

                while (cursor.moveToNext()) {
                    String id = cursor.getString(cursor.getColumnIndexOrThrow("id"));
                    long ts = cursor.getLong(cursor.getColumnIndexOrThrow("timestamp"));
                    String type = cursor.getString(cursor.getColumnIndexOrThrow("mutation_type"));
                    String entityId = cursor.getString(cursor.getColumnIndexOrThrow("entity_id"));
                    String payloadStr = cursor.getString(cursor.getColumnIndexOrThrow("payload"));
                    int retryCount = cursor.getInt(cursor.getColumnIndexOrThrow("retry_count"));

                    JSONObject postData = new JSONObject();
                    postData.put("id", id);
                    postData.put("timestamp", ts);
                    postData.put("mutation_type", type);
                    postData.put("entity_id", entityId);
                    try {
                        postData.put("payload", new JSONObject(payloadStr));
                    } catch (JSONException e) {
                        postData.put("payload", payloadStr);
                    }
                    postData.put("client_node", "P01.21.205");

                    boolean sent = sendHttpRequest(endpoint + "/mutations", postData.toString());
                    ContentValues cv = new ContentValues();
                    if (sent) {
                        cv.put("synced", 1);
                        cv.put("last_error", (String) null);
                        syncedCount++;
                    } else {
                        cv.put("retry_count", retryCount + 1);
                        cv.put("last_error", "Failed connecting to PostgreSQL API over NetBird");
                        errorCount++;
                    }
                    db.update(TABLE_WAL, cv, "id = ?", new String[]{id});
                }
                cursor.close();

                JSObject ret = new JSObject();
                ret.put("syncedCount", syncedCount);
                ret.put("errors", errorCount);
                call.resolve(ret);
            } catch (Exception e) {
                call.reject("Drain failed: " + e.getMessage());
            }
        }).start();
    }

    private boolean sendHttpRequest(String urlStr, String jsonBody) {
        try {
            URL url = new URL(urlStr);
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setRequestProperty("Accept", "application/json");
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(4000);
            conn.setDoOutput(true);

            byte[] input = jsonBody.getBytes(StandardCharsets.UTF_8);
            try (OutputStream os = conn.getOutputStream()) {
                os.write(input, 0, input.length);
            }

            int code = conn.getResponseCode();
            return code >= 200 && code < 300;
        } catch (Exception e) {
            return false;
        }
    }

    private JSObject cursorToMutation(Cursor cursor) throws JSONException {
        JSObject item = new JSObject();
        item.put("id", cursor.getString(cursor.getColumnIndexOrThrow("id")));
        item.put("timestamp", cursor.getLong(cursor.getColumnIndexOrThrow("timestamp")));
        item.put("mutationType", cursor.getString(cursor.getColumnIndexOrThrow("mutation_type")));
        item.put("entityId", cursor.getString(cursor.getColumnIndexOrThrow("entity_id")));
        item.put("synced", cursor.getInt(cursor.getColumnIndexOrThrow("synced")) == 1);
        item.put("retryCount", cursor.getInt(cursor.getColumnIndexOrThrow("retry_count")));
        item.put("lastError", cursor.getString(cursor.getColumnIndexOrThrow("last_error")));

        String payloadStr = cursor.getString(cursor.getColumnIndexOrThrow("payload"));
        if (payloadStr != null && !payloadStr.isEmpty()) {
            try {
                item.put("payload", new JSObject(payloadStr));
            } catch (Exception e) {
                JSObject raw = new JSObject();
                raw.put("raw", payloadStr);
                item.put("payload", raw);
            }
        } else {
            item.put("payload", new JSObject());
        }
        return item;
    }
}
