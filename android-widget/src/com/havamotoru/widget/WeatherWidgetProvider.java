package com.havamotoru.widget;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.Typeface;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.StyleSpan;
import android.view.View;
import android.widget.RemoteViews;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

public class WeatherWidgetProvider extends AppWidgetProvider {
    public static final String ACTION_REFRESH = "com.havamotoru.widget.ACTION_REFRESH";
    private static final ExecutorService EXEC = Executors.newSingleThreadExecutor();

    private static final int[] DAY_NAME_IDS = {
            R.id.tv_d0_name, R.id.tv_d1_name, R.id.tv_d2_name, R.id.tv_d3_name, R.id.tv_d4_name
    };
    private static final int[] DAY_ICON_IDS = {
            R.id.iv_d0_icon, R.id.iv_d1_icon, R.id.iv_d2_icon, R.id.iv_d3_icon, R.id.iv_d4_icon
    };
    private static final int[] DAY_TEMP_IDS = {
            R.id.tv_d0_temp, R.id.tv_d1_temp, R.id.tv_d2_temp, R.id.tv_d3_temp, R.id.tv_d4_temp
    };
    private static final int[] HOUR_TIME_IDS = {
            R.id.tv_h0_time, R.id.tv_h1_time, R.id.tv_h2_time, R.id.tv_h3_time, R.id.tv_h4_time
    };
    private static final int[] HOUR_ICON_IDS = {
            R.id.iv_h0_icon, R.id.iv_h1_icon, R.id.iv_h2_icon, R.id.iv_h3_icon, R.id.iv_h4_icon
    };
    private static final int[] HOUR_TEMP_IDS = {
            R.id.tv_h0_temp, R.id.tv_h1_temp, R.id.tv_h2_temp, R.id.tv_h3_temp, R.id.tv_h4_temp
    };

    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] appWidgetIds) {
        if (appWidgetIds == null || appWidgetIds.length == 0) {
            return;
        }
        for (int id : appWidgetIds) {
            renderCachedOrPlaceholder(context, mgr, id, false);
        }
        final PendingResult pending = goAsync();
        final Context appCtx = context.getApplicationContext();
        EXEC.execute(() -> {
            try {
                AppWidgetManager wm = AppWidgetManager.getInstance(appCtx);
                for (int id : appWidgetIds) {
                    fetchAndRender(appCtx, wm, id, false);
                }
            } finally {
                pending.finish();
            }
        });
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        super.onReceive(context, intent);
        String action = intent.getAction();
        if (ACTION_REFRESH.equals(action)) {
            final int id = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
            if (id == AppWidgetManager.INVALID_APPWIDGET_ID) {
                return;
            }
            final AppWidgetManager mgr = AppWidgetManager.getInstance(context);
            renderCachedOrPlaceholder(context, mgr, id, true);
            final PendingResult pending = goAsync();
            final Context appCtx = context.getApplicationContext();
            EXEC.execute(() -> {
                try {
                    fetchAndRender(appCtx, AppWidgetManager.getInstance(appCtx), id, true);
                } finally {
                    pending.finish();
                }
            });
        } else if (Intent.ACTION_BOOT_COMPLETED.equals(action) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)) {
            AppWidgetManager mgr = AppWidgetManager.getInstance(context);
            int[] ids = mgr.getAppWidgetIds(new ComponentName(context, WeatherWidgetProvider.class));
            onUpdate(context, mgr, ids);
        }
    }

    @Override
    public void onDeleted(Context context, int[] appWidgetIds) {
        super.onDeleted(context, appWidgetIds);
        for (int id : appWidgetIds) {
            WidgetPrefs.delete(context, id);
        }
    }

    public static void refreshWidget(Context context, int appWidgetId, boolean yenile) {
        final Context appCtx = context.getApplicationContext();
        final AppWidgetManager mgr = AppWidgetManager.getInstance(appCtx);
        renderCachedOrPlaceholder(appCtx, mgr, appWidgetId, yenile);
        EXEC.execute(() -> fetchAndRender(appCtx, mgr, appWidgetId, yenile));
    }

    private static String resolveAppUrl(Context ctx, int id, double[] gpsCoords) {
        if (WidgetPrefs.isUseGps(ctx, id) && gpsCoords != null) {
            return WeatherFetcher.buildAppUrlByCoords(gpsCoords[0], gpsCoords[1]);
        }
        return WeatherFetcher.buildAppUrl(
                WidgetPrefs.getKonumId(ctx, id),
                WidgetPrefs.getKonumAd(ctx, id),
                WidgetPrefs.getLat(ctx, id),
                WidgetPrefs.getLon(ctx, id),
                WidgetPrefs.isOzel(ctx, id)
        );
    }

    private static void fetchAndRender(Context ctx, AppWidgetManager mgr, int id, boolean yenile) {
        double[] gps = WidgetPrefs.isUseGps(ctx, id) ? LocationHelper.getLastKnownCoords(ctx) : null;
        String json;
        if (gps != null) {
            json = WeatherFetcher.fetchWidgetJsonByCoords(gps[0], gps[1], yenile);
        } else {
            json = WeatherFetcher.fetchWidgetJson(
                    WidgetPrefs.getKonumId(ctx, id),
                    WidgetPrefs.getKonumAd(ctx, id),
                    WidgetPrefs.getLat(ctx, id),
                    WidgetPrefs.getLon(ctx, id),
                    WidgetPrefs.isOzel(ctx, id),
                    yenile
            );
        }
        if (json != null && !json.isEmpty()) {
            WidgetPrefs.saveCache(ctx, id, json);
            applyJson(ctx, mgr, id, json, false, gps, true);
        } else {
            String cached = WidgetPrefs.getCache(ctx, id);
            if (cached != null && !cached.isEmpty()) {
                applyJson(ctx, mgr, id, cached, false, gps, false);
            } else {
                RemoteViews rv = buildBaseViews(ctx, id, gps);
                rv.setTextViewText(R.id.tv_updated, "Çevrimdışı");
                rv.setTextViewText(R.id.tv_summary, "Yenilemek için sağ üstteki saate dokunun");
                rv.setViewVisibility(R.id.tv_alert_strip, View.GONE);
                mgr.updateAppWidget(id, rv);
            }
        }
    }

    private static void renderCachedOrPlaceholder(Context ctx, AppWidgetManager mgr, int id, boolean loading) {
        String cached = WidgetPrefs.getCache(ctx, id);
        if (cached != null && !cached.isEmpty()) {
            applyJson(ctx, mgr, id, cached, loading, null, false);
        } else {
            RemoteViews rv = buildBaseViews(ctx, id, null);
            rv.setTextViewText(R.id.tv_city, WidgetPrefs.isUseGps(ctx, id) ? "Konumum (GPS)" : WidgetPrefs.getKonumAd(ctx, id));
            rv.setTextViewText(R.id.tv_updated, loading ? "..." : "--:--");
            rv.setViewVisibility(R.id.tv_alert_strip, View.GONE);
            mgr.updateAppWidget(id, rv);
        }
    }

    private static RemoteViews buildBaseViews(Context ctx, int id, double[] gpsCoords) {
        RemoteViews rv = new RemoteViews(ctx.getPackageName(), R.layout.widget_weather);

        int bgRes;
        int bg = WidgetPrefs.getBg(ctx, id);
        if (bg == 0) bgRes = R.drawable.widget_bg_0;
        else if (bg <= 25) bgRes = R.drawable.widget_bg_25;
        else if (bg <= 40) bgRes = R.drawable.widget_bg_40;
        else bgRes = R.drawable.widget_bg_65;
        rv.setInt(R.id.widget_root, "setBackgroundResource", bgRes);

        // Settings gear -> WidgetConfigActivity
        Intent cfgIntent = new Intent(ctx, WidgetConfigActivity.class);
        cfgIntent.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id);
        cfgIntent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent cfgPi = PendingIntent.getActivity(
                ctx, id * 10 + 1, cfgIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
        rv.setOnClickPendingIntent(R.id.btn_settings, cfgPi);

        // Time / Refresh icon -> immediate reload
        Intent refIntent = new Intent(ctx, WeatherWidgetProvider.class);
        refIntent.setAction(ACTION_REFRESH);
        refIntent.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id);
        PendingIntent refPi = PendingIntent.getBroadcast(
                ctx, id * 10 + 2, refIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
        rv.setOnClickPendingIntent(R.id.btn_refresh, refPi);

        // Hero area & alert strip -> MainActivity with selected city URL
        Intent appIntent = new Intent(ctx, MainActivity.class);
        appIntent.putExtra("url", resolveAppUrl(ctx, id, gpsCoords));
        appIntent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent appPi = PendingIntent.getActivity(
                ctx, id * 10 + 3, appIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
        rv.setOnClickPendingIntent(R.id.hero_area, appPi);
        rv.setOnClickPendingIntent(R.id.tv_alert_strip, appPi);

        return rv;
    }

    private static void applyJson(Context ctx, AppWidgetManager mgr, int id, String raw, boolean loading, double[] gpsCoords, boolean allowNotify) {
        try {
            JSONObject obj = new JSONObject(raw);
            RemoteViews rv = buildBaseViews(ctx, id, gpsCoords);

            String konum = obj.optString("konum", WidgetPrefs.getKonumAd(ctx, id));
            String updated = loading ? "..." : obj.optString("guncelleme_saat", "--:--");
            rv.setTextViewText(R.id.tv_city, konum);
            rv.setTextViewText(R.id.tv_updated, updated);

            if (!obj.isNull("sicaklik")) {
                double t = obj.optDouble("sicaklik");
                String tStr = String.format(Locale.US, "%.1f", t).replace('.', ',');
                if ("-0,0".equals(tStr)) tStr = "0,0";
                rv.setTextViewText(R.id.tv_now_temp, tStr + "°");
            } else {
                rv.setTextViewText(R.id.tv_now_temp, "--°");
            }

            rv.setImageViewResource(R.id.iv_now_icon, iconRes(obj.optString("ikon_kodu", "cloudy")));

            // Styled line: "Çok Bulutlu,  Rüzgar: B, 6 km/sa  Nem: %79"
            String durum = obj.optString("durum", "-");
            String rYon = obj.optString("ruzgar_yon", "-");
            String rKmh = obj.isNull("ruzgar_kmh") ? "-" : (obj.optInt("ruzgar_kmh") + " km/sa");
            String nemStr = obj.isNull("nem") ? "-" : ("%" + obj.optInt("nem"));

            SpannableStringBuilder ssb = new SpannableStringBuilder();
            appendBold(ssb, durum);
            ssb.append(",  Rüzgar: ");
            appendBold(ssb, rYon + ", " + rKmh);
            ssb.append("  Nem: ");
            appendBold(ssb, nemStr);
            rv.setTextViewText(R.id.tv_summary, ssb);

            JSONArray gunler = obj.optJSONArray("gunler");
            for (int i = 0; i < 5; i++) {
                if (gunler != null && i < gunler.length()) {
                    JSONObject g = gunler.getJSONObject(i);
                    rv.setTextViewText(DAY_NAME_IDS[i], g.optString("gun", "-"));
                    rv.setImageViewResource(DAY_ICON_IDS[i], iconRes(g.optString("ikon_kodu", "cloudy")));
                    String minS = g.isNull("min") ? "-" : (g.optInt("min") + "°");
                    String maxS = g.isNull("max") ? "-" : (g.optInt("max") + "°");
                    rv.setTextViewText(DAY_TEMP_IDS[i], minS + " " + maxS);
                } else {
                    rv.setTextViewText(DAY_NAME_IDS[i], "-");
                    rv.setTextViewText(DAY_TEMP_IDS[i], "- -");
                }
            }

            JSONArray saatler = obj.optJSONArray("saatler");
            for (int i = 0; i < 5; i++) {
                if (saatler != null && i < saatler.length()) {
                    JSONObject s = saatler.getJSONObject(i);
                    rv.setTextViewText(HOUR_TIME_IDS[i], s.optString("saat", "--:--"));
                    rv.setImageViewResource(HOUR_ICON_IDS[i], iconRes(s.optString("ikon_kodu", "cloudy")));
                    String tS = s.isNull("sicaklik") ? "-°" : (s.optInt("sicaklik") + "°");
                    rv.setTextViewText(HOUR_TEMP_IDS[i], tS);
                } else {
                    rv.setTextViewText(HOUR_TIME_IDS[i], "--:--");
                    rv.setTextViewText(HOUR_TEMP_IDS[i], "-°");
                }
            }

            JSONObject uyari = obj.optJSONObject("uyari");
            if (uyari != null) {
                String tur = uyari.optString("tur", "");
                String kisa = uyari.optString("kisa_mesaj", uyari.optString("baslik", ""));
                if (!kisa.isEmpty()) {
                    boolean danger = "firtina".equals(tur) || "don".equals(tur) || "kar".equals(tur);
                    rv.setInt(R.id.tv_alert_strip, "setBackgroundResource",
                            danger ? R.drawable.widget_alert_danger : R.drawable.widget_alert_warn);
                    rv.setTextViewText(R.id.tv_alert_strip, (danger ? "⚠ " : "• ") + kisa);
                    rv.setViewVisibility(R.id.tv_alert_strip, View.VISIBLE);
                } else {
                    rv.setViewVisibility(R.id.tv_alert_strip, View.GONE);
                }
            } else {
                rv.setViewVisibility(R.id.tv_alert_strip, View.GONE);
            }

            mgr.updateAppWidget(id, rv);

            if (allowNotify) {
                AlertNotifier.maybeNotify(ctx, id, obj, resolveAppUrl(ctx, id, gpsCoords));
            }
        } catch (Exception ignored) {
            // Keep existing widget contents on parse failure
        }
    }

    private static void appendBold(SpannableStringBuilder ssb, String text) {
        int start = ssb.length();
        ssb.append(text);
        ssb.setSpan(new StyleSpan(Typeface.BOLD), start, ssb.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    }

    private static int iconRes(String code) {
        if (code == null) return R.drawable.ic_w_cloudy;
        switch (code) {
            case "clear_day": return R.drawable.ic_w_clear_day;
            case "clear_night": return R.drawable.ic_w_clear_night;
            case "partly_cloudy_day": return R.drawable.ic_w_partly_cloudy_day;
            case "partly_cloudy_night": return R.drawable.ic_w_partly_cloudy_night;
            case "fog": return R.drawable.ic_w_fog;
            case "drizzle": return R.drawable.ic_w_drizzle;
            case "rain": return R.drawable.ic_w_rain;
            case "heavy_rain": return R.drawable.ic_w_heavy_rain;
            case "snow": return R.drawable.ic_w_snow;
            case "sleet": return R.drawable.ic_w_sleet;
            case "storm": return R.drawable.ic_w_storm;
            case "cloudy":
            default: return R.drawable.ic_w_cloudy;
        }
    }
}
