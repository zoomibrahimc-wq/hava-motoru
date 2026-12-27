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
        sp(ctx).edit()
                .putString("konum_id_" + id, konumId)
                .putString("konum_ad_" + id, konumAd)
                .putString("lat_" + id, lat == null ? "" : lat)
                .putString("lon_" + id, lon == null ? "" : lon)
                .putBoolean("ozel_" + id, ozel)
                .putInt("bg_" + id, bg)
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
                .remove("cache_" + id)
                .apply();
    }
}
