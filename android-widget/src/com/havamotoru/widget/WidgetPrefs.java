package com.havamotoru.widget;

import android.content.Context;
import android.content.SharedPreferences;

public final class WidgetPrefs {
    private static final String PREFS = "hava_motoru_widget_prefs";

    public static final String DEFAULT_ID = "tekirdag-suleymanpasa";
    public static final String DEFAULT_AD = "Süleymanpaşa, Tekirdağ";
    public static final int DEFAULT_BG = 40;

    private WidgetPrefs() {}

    private static SharedPreferences sp(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    public static void save(Context ctx, int id, String konumId, String konumAd, String lat, String lon, boolean ozel, int bg) {
        save(ctx, id, konumId, konumAd, lat, lon, ozel, bg, isUseGps(ctx, id), isAlertsEnabled(ctx, id));
    }

    public static void save(Context ctx, int id, String konumId, String konumAd, String lat, String lon, boolean ozel, int bg, boolean useGps, boolean alertsEnabled) {
        sp(ctx).edit()
                .putString("konum_id_" + id, konumId)
                .putString("konum_ad_" + id, konumAd)
                .putString("lat_" + id, lat == null ? "" : lat)
                .putString("lon_" + id, lon == null ? "" : lon)
                .putBoolean("ozel_" + id, ozel)
                .putInt("bg_" + id, bg)
                .putBoolean("use_gps_" + id, useGps)
                .putBoolean("alerts_" + id, alertsEnabled)
                .apply();
    }

    public static String getKonumId(Context ctx, int id) {
        return sp(ctx).getString("konum_id_" + id, DEFAULT_ID);
    }

    public static String getKonumAd(Context ctx, int id) {
        return sp(ctx).getString("konum_ad_" + id, DEFAULT_AD);
    }

    public static String getLat(Context ctx, int id) {
        return sp(ctx).getString("lat_" + id, "");
    }

    public static String getLon(Context ctx, int id) {
        return sp(ctx).getString("lon_" + id, "");
    }

    public static boolean isOzel(Context ctx, int id) {
        return sp(ctx).getBoolean("ozel_" + id, false);
    }

    public static int getBg(Context ctx, int id) {
        return sp(ctx).getInt("bg_" + id, DEFAULT_BG);
    }

    public static boolean isUseGps(Context ctx, int id) {
        return sp(ctx).getBoolean("use_gps_" + id, false);
    }

    public static boolean isAlertsEnabled(Context ctx, int id) {
        return sp(ctx).getBoolean("alerts_" + id, true);
    }

    public static void saveLastAlert(Context ctx, int id, String key, long ts) {
        sp(ctx).edit()
                .putString("last_alert_key_" + id, key == null ? "" : key)
                .putLong("last_alert_ts_" + id, ts)
                .apply();
    }

    public static String getLastAlertKey(Context ctx, int id) {
        return sp(ctx).getString("last_alert_key_" + id, "");
    }

    public static long getLastAlertTs(Context ctx, int id) {
        return sp(ctx).getLong("last_alert_ts_" + id, 0L);
    }

    public static void saveCache(Context ctx, int id, String json) {
        sp(ctx).edit().putString("cache_" + id, json).apply();
    }

    public static String getCache(Context ctx, int id) {
        return sp(ctx).getString("cache_" + id, null);
    }

    public static void delete(Context ctx, int id) {
        sp(ctx).edit()
                .remove("konum_id_" + id)
                .remove("konum_ad_" + id)
                .remove("lat_" + id)
                .remove("lon_" + id)
                .remove("ozel_" + id)
                .remove("bg_" + id)
                .remove("use_gps_" + id)
                .remove("alerts_" + id)
                .remove("last_alert_key_" + id)
                .remove("last_alert_ts_" + id)
                .remove("cache_" + id)
                .apply();
    }
}
