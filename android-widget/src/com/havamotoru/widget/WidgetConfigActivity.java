package com.havamotoru.widget;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import java.text.Normalizer;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

public class WidgetConfigActivity extends Activity {
    private static final String[][] DEFAULTS = {
            {"tekirdag-suleymanpasa", "Süleymanpaşa, Tekirdağ"},
            {"tekirdag-corlu", "Çorlu, Tekirdağ"},
            {"tekirdag-cerkezkoy", "Çerkezköy, Tekirdağ"},
            {"tekirdag-ergene", "Ergene, Tekirdağ"},
            {"tekirdag-hayrabolu", "Hayrabolu, Tekirdağ"},
            {"tekirdag-kapakli", "Kapaklı, Tekirdağ"},
            {"tekirdag-malkara", "Malkara, Tekirdağ"},
            {"tekirdag-marmaraereglisi", "Marmaraereğlisi, Tekirdağ"},
            {"tekirdag-muratli", "Muratlı, Tekirdağ"},
            {"tekirdag-saray", "Saray, Tekirdağ"},
            {"tekirdag-sarkoy", "Şarköy, Tekirdağ"},
            {"istanbul", "İstanbul"},
            {"ankara", "Ankara"},
            {"izmir", "İzmir"},
    };

    private static final int[] BG_VALUES = {0, 25, 40, 65};
    private static final String[] BG_LABELS = {"Şeffaf", "Hafif", "Orta", "Koyu"};

    private int appWidgetId = AppWidgetManager.INVALID_APPWIDGET_ID;
    private String selId = WidgetPrefs.DEFAULT_ID;
    private String selAd = WidgetPrefs.DEFAULT_AD;
    private String selLat = "";
    private String selLon = "";
    private boolean selOzel = false;
    private int selBg = WidgetPrefs.DEFAULT_BG;

    private TextView selectedCityTv;
    private LinearLayout resultsBox;
    private final List<Button> bgButtons = new ArrayList<>();
    private final ExecutorService exec = Executors.newSingleThreadExecutor();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setResult(RESULT_CANCELED);

        Intent intent = getIntent();
        if (intent != null && intent.getExtras() != null) {
            appWidgetId = intent.getExtras().getInt(
                    AppWidgetManager.EXTRA_APPWIDGET_ID,
                    AppWidgetManager.INVALID_APPWIDGET_ID
            );
        }
        if (appWidgetId == AppWidgetManager.INVALID_APPWIDGET_ID) {
            finish();
            return;
        }

        selId = WidgetPrefs.getKonumId(this, appWidgetId);
        selAd = WidgetPrefs.getKonumAd(this, appWidgetId);
        selLat = WidgetPrefs.getLat(this, appWidgetId);
        selLon = WidgetPrefs.getLon(this, appWidgetId);
        selOzel = WidgetPrefs.isOzel(this, appWidgetId);
        selBg = WidgetPrefs.getBg(this, appWidgetId);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.parseColor("#0B1220"));

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(20);
        root.setPadding(pad, dp(16), pad, dp(24));
        scroll.addView(root);

        TextView title = makeText("Widget Ayarları", 22, "#F1F5F9", true);
        root.addView(title);

        TextView sub = makeText("Konum ve arka plan saydamlığını seçin", 13, "#94A3B8", false);
        sub.setPadding(0, dp(4), 0, dp(18));
        root.addView(sub);

        selectedCityTv = makeText("Seçili: " + selAd, 14, "#38BDF8", true);
        selectedCityTv.setPadding(dp(14), dp(12), dp(14), dp(12));
        selectedCityTv.setBackground(roundRect("#111A2D", "#3338BDF8", 12));
        root.addView(selectedCityTv);

        // Background selector
        TextView bgHeading = makeText("Arka Plan Saydamlığı", 13, "#CBD5E1", true);
        bgHeading.setPadding(0, dp(20), 0, dp(8));
        root.addView(bgHeading);

        LinearLayout bgRow = new LinearLayout(this);
        bgRow.setOrientation(LinearLayout.HORIZONTAL);
        for (int i = 0; i < BG_VALUES.length; i++) {
            final int val = BG_VALUES[i];
            Button b = new Button(this);
            b.setAllCaps(false);
            b.setText(BG_LABELS[i]);
            b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(42), 1f);
            if (i < BG_VALUES.length - 1) lp.rightMargin = dp(6);
            b.setLayoutParams(lp);
            b.setOnClickListener(v -> {
                selBg = val;
                updateBgButtons();
            });
            bgButtons.add(b);
            bgRow.addView(b);
        }
        updateBgButtons();
        root.addView(bgRow);

        // Search row
        TextView searchHeading = makeText("Şehir veya İlçe Ara", 13, "#CBD5E1", true);
        searchHeading.setPadding(0, dp(22), 0, dp(8));
        root.addView(searchHeading);

        LinearLayout searchRow = new LinearLayout(this);
        searchRow.setOrientation(LinearLayout.HORIZONTAL);
        final EditText searchInput = new EditText(this);
        searchInput.setHint("Örn: Çorlu, Bursa, Edirne...");
        searchInput.setHintTextColor(Color.parseColor("#64748B"));
        searchInput.setTextColor(Color.parseColor("#F1F5F9"));
        searchInput.setSingleLine(true);
        searchInput.setPadding(dp(12), dp(10), dp(12), dp(10));
        searchInput.setBackground(roundRect("#111A2D", "#2894A3B8", 10));
        LinearLayout.LayoutParams inLp = new LinearLayout.LayoutParams(0, dp(44), 1f);
        inLp.rightMargin = dp(8);
        searchInput.setLayoutParams(inLp);
        searchRow.addView(searchInput);

        Button searchBtn = new Button(this);
        searchBtn.setAllCaps(false);
        searchBtn.setText("Ara");
        searchBtn.setTextColor(Color.parseColor("#0B1220"));
        searchBtn.setTypeface(null, Typeface.BOLD);
        searchBtn.setBackground(roundRect("#38BDF8", "#38BDF8", 10));
        searchBtn.setLayoutParams(new LinearLayout.LayoutParams(dp(72), dp(44)));
        searchBtn.setOnClickListener(v -> doSearch(searchInput.getText().toString().trim()));
        searchRow.addView(searchBtn);
        root.addView(searchRow);

        resultsBox = new LinearLayout(this);
        resultsBox.setOrientation(LinearLayout.VERTICAL);
        resultsBox.setPadding(0, dp(8), 0, 0);
        root.addView(resultsBox);

        // Save button
        Button saveBtn = new Button(this);
        saveBtn.setAllCaps(false);
        saveBtn.setText("Kaydet ve Widget'ı Güncelle");
        saveBtn.setTextColor(Color.parseColor("#0B1220"));
        saveBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        saveBtn.setTypeface(null, Typeface.BOLD);
        saveBtn.setBackground(roundRect("#38BDF8", "#38BDF8", 12));
        LinearLayout.LayoutParams saveLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(48)
        );
        saveLp.topMargin = dp(18);
        saveLp.bottomMargin = dp(20);
        saveBtn.setLayoutParams(saveLp);
        saveBtn.setOnClickListener(v -> saveAndFinish());
        root.addView(saveBtn);

        // Default cities
        TextView defHeading = makeText("Hızlı Şehir Seçimi", 13, "#CBD5E1", true);
        defHeading.setPadding(0, dp(4), 0, dp(8));
        root.addView(defHeading);

        for (final String[] item : DEFAULTS) {
            root.addView(cityRow(item[1], () -> {
                selId = item[0];
                selAd = item[1];
                selLat = "";
                selLon = "";
                selOzel = false;
                selectedCityTv.setText("Seçili: " + selAd);
            }));
        }

        FrameLayout container = new FrameLayout(this);
        container.setBackgroundColor(Color.parseColor("#0B1220"));
        container.addView(scroll, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        container.setOnApplyWindowInsetsListener((View v, WindowInsets insets) -> {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                Insets bars = insets.getInsets(
                        WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout()
                );
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return WindowInsets.CONSUMED;
            } else {
                v.setPadding(
                        insets.getSystemWindowInsetLeft(),
                        insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(),
                        insets.getSystemWindowInsetBottom()
                );
                return insets.consumeSystemWindowInsets();
            }
        });
        setContentView(container);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.setSystemBarsAppearance(
                        0,
                        WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                                | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
                );
            }
        }
        container.requestApplyInsets();
    }

    private void doSearch(String query) {
        if (query.length() < 2) {
            Toast.makeText(this, "En az 2 karakter yazın", Toast.LENGTH_SHORT).show();
            return;
        }
        resultsBox.removeAllViews();
        resultsBox.addView(makeText("Aranıyor…", 13, "#94A3B8", false));
        exec.execute(() -> {
            final String body = WeatherFetcher.searchCitiesJson(query);
            runOnUiThread(() -> {
                resultsBox.removeAllViews();
                if (body == null) {
                    resultsBox.addView(makeText("Arama yapılamadı, interneti kontrol edin.", 13, "#F87171", false));
                    return;
                }
                try {
                    JSONArray arr = new JSONArray(body);
                    if (arr.length() == 0) {
                        resultsBox.addView(makeText("Eşleşen konum bulunamadı.", 13, "#94A3B8", false));
                        return;
                    }
                    for (int i = 0; i < arr.length(); i++) {
                        JSONObject o = arr.getJSONObject(i);
                        final String ad = o.optString("ad", "");
                        final String alt = o.optString("alt_bilgi", "");
                        final String lat = String.valueOf(o.optDouble("lat"));
                        final String lon = String.valueOf(o.optDouble("lon"));
                        resultsBox.addView(cityRow(ad + (alt.isEmpty() ? "" : "\n" + alt), () -> {
                            selId = slug(ad);
                            selAd = ad;
                            selLat = lat;
                            selLon = lon;
                            selOzel = true;
                            selectedCityTv.setText("Seçili: " + selAd);
                            resultsBox.removeAllViews();
                        }));
                    }
                } catch (Exception e) {
                    resultsBox.addView(makeText("Sonuçlar okunamadı.", 13, "#F87171", false));
                }
            });
        });
    }

    private void saveAndFinish() {
        WidgetPrefs.save(this, appWidgetId, selId, selAd, selLat, selLon, selOzel, selBg);
        WeatherWidgetProvider.refreshWidget(this, appWidgetId, true);
        Intent result = new Intent();
        result.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId);
        setResult(RESULT_OK, result);
        finish();
    }

    private void updateBgButtons() {
        for (int i = 0; i < BG_VALUES.length; i++) {
            boolean active = (BG_VALUES[i] == selBg);
            Button b = bgButtons.get(i);
            b.setTextColor(Color.parseColor(active ? "#0B1220" : "#CBD5E1"));
            b.setTypeface(null, active ? Typeface.BOLD : Typeface.NORMAL);
            b.setBackground(roundRect(active ? "#38BDF8" : "#111A2D", active ? "#38BDF8" : "#2894A3B8", 10));
        }
    }

    private View cityRow(String label, Runnable onClick) {
        TextView tv = makeText(label, 14, "#F1F5F9", false);
        tv.setGravity(Gravity.CENTER_VERTICAL);
        tv.setPadding(dp(14), dp(12), dp(14), dp(12));
        tv.setBackground(roundRect("#111A2D", "#1E94A3B8", 10));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
        );
        lp.bottomMargin = dp(6);
        tv.setLayoutParams(lp);
        tv.setOnClickListener(v -> onClick.run());
        return tv;
    }

    private TextView makeText(String text, float sp, String colorHex, boolean bold) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        tv.setTextColor(Color.parseColor(colorHex));
        if (bold) tv.setTypeface(null, Typeface.BOLD);
        return tv;
    }

    private GradientDrawable roundRect(String fillHex, String strokeHex, int radiusDp) {
        GradientDrawable gd = new GradientDrawable();
        gd.setColor(Color.parseColor(fillHex));
        gd.setCornerRadius(dp(radiusDp));
        gd.setStroke(dp(1), Color.parseColor(strokeHex));
        return gd;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private static String slug(String s) {
        if (s == null) return "konum";
        String replaced = s
                .replace('ç', 'c').replace('Ç', 'c')
                .replace('ğ', 'g').replace('Ğ', 'g')
                .replace('ı', 'i').replace('İ', 'i')
                .replace('ö', 'o').replace('Ö', 'o')
                .replace('ş', 's').replace('Ş', 's')
                .replace('ü', 'u').replace('Ü', 'u')
                .toLowerCase(Locale.ROOT);
        String norm = Normalizer.normalize(replaced, Normalizer.Form.NFKD)
                .replaceAll("[^a-z0-9]+", "-")
                .replaceAll("^-+|-+$", "");
        return norm.isEmpty() ? "konum" : norm;
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        exec.shutdownNow();
    }
}
