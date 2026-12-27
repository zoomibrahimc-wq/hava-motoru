package com.havamotoru.widget;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class WeatherFetcher {
    public static final String PRIMARY_BASE = "https://hava-motoru.cloud.run";
    public static final String FALLBACK_BASE = "https://hava-motoru-298139032094.europe-west1.run.app";

    private WeatherFetcher() {}

    public static String buildWidgetQuery(String konumId, String konumAd, String lat, String lon, boolean ozel, boolean yenile) {
        StringBuilder sb = new StringBuilder("/api/widget?konum=");
        sb.append(enc(konumId == null || konumId.isEmpty() ? WidgetPrefs.DEFAULT_ID : konumId));
        if (ozel && konumAd != null && !konumAd.isEmpty() && lat != null && !lat.isEmpty() && lon != null && !lon.isEmpty()) {
            sb.append("&ad=").append(enc(konumAd));
            sb.append("&lat=").append(enc(lat));
            sb.append("&lon=").append(enc(lon));
        }
        if (yenile) {
            sb.append("&yenile=1");
        }
        return sb.toString();
    }

    public static String buildAppUrl(String konumId, String konumAd, String lat, String lon, boolean ozel) {
        StringBuilder sb = new StringBuilder(PRIMARY_BASE);
        sb.append("/?konum=").append(enc(konumId == null || konumId.isEmpty() ? WidgetPrefs.DEFAULT_ID : konumId));
        if (ozel && konumAd != null && !konumAd.isEmpty() && lat != null && !lat.isEmpty() && lon != null && !lon.isEmpty()) {
            sb.append("&ad=").append(enc(konumAd));
            sb.append("&lat=").append(enc(lat));
            sb.append("&lon=").append(enc(lon));
        }
        return sb.toString();
    }

    public static String buildAppUrlByCoords(double lat, double lon) {
        return PRIMARY_BASE
                + "/?lat=" + enc(String.format(Locale.US, "%.4f", lat))
                + "&lon=" + enc(String.format(Locale.US, "%.4f", lon));
    }

    public static String fetchWidgetJsonByCoords(double lat, double lon, boolean yenile) {
        String path = "/api/widget?lat=" + enc(String.format(Locale.US, "%.4f", lat))
                + "&lon=" + enc(String.format(Locale.US, "%.4f", lon))
                + (yenile ? "&yenile=1" : "");
        String body = httpGet(PRIMARY_BASE + path);
        if (body != null) {
            return body;
        }
        return httpGet(FALLBACK_BASE + path);
    }

    public static String fetchWidgetJson(String konumId, String konumAd, String lat, String lon, boolean ozel, boolean yenile) {
        String path = buildWidgetQuery(konumId, konumAd, lat, lon, ozel, yenile);
        String body = httpGet(PRIMARY_BASE + path);
        if (body != null) {
            return body;
        }
        return httpGet(FALLBACK_BASE + path);
    }

    public static String searchCitiesJson(String query) {
        String path = "/yer-oneri?q=" + enc(query);
        String body = httpGet(PRIMARY_BASE + path);
        if (body != null) {
            return body;
        }
        return httpGet(FALLBACK_BASE + path);
    }

    private static String httpGet(String urlStr) {
        HttpURLConnection conn = null;
        try {
            URL url = new URL(urlStr);
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(15000);
            conn.setRequestProperty("User-Agent", "HavaMotoruAndroidWidget/1.2");
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                return null;
            }
            InputStream is = conn.getInputStream();
            BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8));
            StringBuilder out = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) {
                out.append(line);
            }
            br.close();
            return out.toString();
        } catch (Exception ignored) {
            return null;
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private static String enc(String val) {
        try {
            return URLEncoder.encode(val == null ? "" : val, "UTF-8");
        } catch (Exception e) {
            return "";
        }
    }
}
