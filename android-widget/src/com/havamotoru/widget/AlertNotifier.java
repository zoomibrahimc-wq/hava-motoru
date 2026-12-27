package com.havamotoru.widget;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import org.json.JSONObject;

public final class AlertNotifier {
    public static final String CHANNEL_ID = "hava_kritik_uyari";
    private static final long DEDUP_MS = 6L * 60L * 60L * 1000L; // 6 saat

    private AlertNotifier() {}

    public static void ensureChannel(Context ctx) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
            return;
        }
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null || nm.getNotificationChannel(CHANNEL_ID) != null) {
            return;
        }
        NotificationChannel ch = new NotificationChannel(
                CHANNEL_ID,
                "Kritik Hava Uyarıları",
                NotificationManager.IMPORTANCE_HIGH
        );
        ch.setDescription("Fırtına, don, kar ve yüksek riskli yağış uyarıları");
        nm.createNotificationChannel(ch);
    }

    public static boolean hasPermission(Context ctx) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            return true;
        }
        return ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED;
    }

    public static void maybeNotify(Context ctx, int appWidgetId, JSONObject widgetJson, String appUrl) {
        if (widgetJson == null || !WidgetPrefs.isAlertsEnabled(ctx, appWidgetId)) {
            return;
        }
        if (!hasPermission(ctx)) {
            return;
        }
        JSONObject uyari = widgetJson.optJSONObject("uyari");
        if (uyari == null) {
            return;
        }
        boolean kritik = uyari.optBoolean("kritik", false);
        int yuzde = uyari.optInt("yuzde", 0);
        if (!kritik && yuzde < 75) {
            return;
        }

        String konumId = widgetJson.optString("konum_id", WidgetPrefs.getKonumId(ctx, appWidgetId));
        String konumAd = widgetJson.optString("konum", WidgetPrefs.getKonumAd(ctx, appWidgetId));
        String tur = uyari.optString("tur", "uyari");
        String key = konumId + ":" + tur;
        long now = System.currentTimeMillis();
        if (key.equals(WidgetPrefs.getLastAlertKey(ctx, appWidgetId))
                && (now - WidgetPrefs.getLastAlertTs(ctx, appWidgetId)) < DEDUP_MS) {
            return;
        }

        String title = konumAd + " • " + uyari.optString("kisa_mesaj", uyari.optString("baslik", "Hava Uyarısı"));
        String body = uyari.optString("mesaj", "");
        if (body.isEmpty()) {
            body = uyari.optString("baslik", "Kritik hava koşulu bekleniyor.");
        }

        ensureChannel(ctx);
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) {
            return;
        }

        Intent openIntent = new Intent(ctx, MainActivity.class);
        openIntent.putExtra("url", appUrl != null && !appUrl.isEmpty() ? appUrl : WeatherFetcher.PRIMARY_BASE);
        openIntent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pi = PendingIntent.getActivity(
                ctx,
                appWidgetId * 10 + 9,
                openIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        Notification notif = new Notification.Builder(ctx, CHANNEL_ID)
                .setSmallIcon(R.drawable.ic_w_storm)
                .setContentTitle(title)
                .setContentText(body)
                .setStyle(new Notification.BigTextStyle().bigText(body))
                .setAutoCancel(true)
                .setContentIntent(pi)
                .setCategory(Notification.CATEGORY_ALARM)
                .build();

        try {
            nm.notify(4000 + Math.abs(key.hashCode() % 1000), notif);
            WidgetPrefs.saveLastAlert(ctx, appWidgetId, key, now);
        } catch (SecurityException ignored) {
            // Permission revoked concurrently
        }
    }
}
