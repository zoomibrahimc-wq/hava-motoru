import os
from pathlib import Path
import threading
import time
from urllib.parse import urlencode
from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template_string,
    request,
    send_from_directory,
    url_for,
)
from hava_motoru import (
    analiz_getir,
    depo_turu,
    konum_ekle,
    konum_kaldir,
    konum_listesi,
    tum_konumlari_kaydet,
    varsayilanlari_yukle,
    yer_onerileri_getir,
)

app = Flask(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"

KAYIT_BEKLEME_SN = 1800  # 30 dakika
_kayit_lock = threading.Lock()
_kayit_calisiyor = False
_son_kayit_ts = 0.0

HTML_SABLON = """
<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0f172a">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <link rel="manifest" href="/manifest.json">
  <link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
  <link rel="apple-touch-icon" href="/icon-192.png">
  <title>{{ veri.konum }} - Hava Analizi</title>
  <style>
    :root {
      --bg: #0f172a;
      --card: #1e293b;
      --border: #334155;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --danger: #f87171;
      --ok: #4ade80;
      --warn: #fbbf24;
      --rain: #60a5fa;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 16px 14px;
      display: flex;
      justify-content: center;
    }
    .app-layout {
      width: 100%;
      max-width: 1240px;
      display: grid;
      grid-template-columns: 235px minmax(0, 1fr);
      gap: 16px;
      align-items: start;
    }
    .mobil-ust-bar { display: none; }
    .mobil-menu-btn {
      background: var(--card);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 9px 14px;
      font-size: 0.92rem;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }
    .mobil-menu-btn:active { border-color: var(--accent); color: var(--accent); }
    .sidebar {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px;
      position: sticky;
      top: 16px;
      display: grid;
      gap: 6px;
    }
    .sidebar-title {
      font-size: 0.74rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.06em;
      padding: 4px 8px 6px;
      font-weight: 700;
    }
    .nav-btn {
      width: 100%;
      background: transparent;
      color: var(--text);
      border: 1px solid transparent;
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 0.86rem;
      font-weight: 600;
      text-align: left;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 9px;
      transition: background 0.14s ease, border-color 0.14s ease;
    }
    .nav-btn:hover {
      background: rgba(56, 189, 248, 0.08);
      border-color: rgba(56, 189, 248, 0.25);
    }
    .nav-btn.active {
      background: rgba(56, 189, 248, 0.15);
      border-color: var(--accent);
      color: var(--accent);
    }
    .main-content { display: grid; gap: 14px; min-width: 0; }
    .view-section { display: none; gap: 14px; }
    .view-section.active { display: grid; }

    .header {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 18px;
      display: grid;
      gap: 10px;
    }
    .top-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }
    .city-temp-group {
      display: flex;
      align-items: center;
      gap: 9px;
      flex-wrap: wrap;
    }
    .weather-hero-icon { font-size: 1.85rem; line-height: 1; }
    .city-title { font-size: 1.08rem; font-weight: 600; white-space: nowrap; }
    .temp-inline { font-size: 1.55rem; font-weight: 700; color: var(--accent); white-space: nowrap; }
    .feels-badge {
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid rgba(56, 189, 248, 0.35);
      border-radius: 999px;
      padding: 3px 9px;
      font-size: 0.76rem;
      color: var(--accent);
      font-weight: 600;
      white-space: nowrap;
    }
    .weather-badge {
      background: #0f172a;
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 3px 9px;
      font-size: 0.76rem;
      color: var(--text);
      white-space: nowrap;
    }
    .consensus-badge {
      border-radius: 999px;
      padding: 3px 9px;
      font-size: 0.74rem;
      font-weight: 600;
      white-space: nowrap;
      border: 1px solid var(--border);
      background: rgba(74, 222, 128, 0.12);
      color: var(--ok);
      border-color: rgba(74, 222, 128, 0.35);
    }
    .consensus-orta {
      background: rgba(251, 191, 36, 0.12);
      color: var(--warn);
      border-color: rgba(251, 191, 36, 0.35);
    }
    .consensus-dusuk {
      background: rgba(248, 113, 113, 0.12);
      color: var(--danger);
      border-color: rgba(248, 113, 113, 0.35);
    }
    .center-controls {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }
    .add-wrap { position: relative; display: inline-block; }
    .add-form { display: flex; align-items: center; gap: 6px; flex-wrap: nowrap; }
    .preview-box {
      position: absolute;
      top: calc(100% + 6px);
      left: 0;
      width: 300px;
      background: #0b1220;
      border: 1px solid var(--border);
      border-radius: 10px;
      box-shadow: 0 12px 28px rgba(0, 0, 0, 0.45);
      z-index: 30;
      overflow: hidden;
      display: none;
    }
    .preview-item {
      width: 100%;
      background: transparent;
      border: none;
      border-bottom: 1px solid var(--border);
      color: var(--text);
      text-align: left;
      padding: 9px 12px;
      cursor: pointer;
      display: block;
    }
    .preview-item:last-child { border-bottom: none; }
    .preview-item:hover { background: #1e293b; }
    .preview-title { font-size: 0.86rem; font-weight: 600; color: var(--text); }
    .preview-sub { font-size: 0.74rem; color: var(--muted); margin-top: 2px; }
    .preview-empty { padding: 9px 12px; font-size: 0.82rem; color: var(--muted); }

    select, input[type="text"] {
      background: #0f172a;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 6px 8px;
      font-size: 0.82rem;
    }
    input[type="text"] { width: 190px; }
    .muted { color: var(--muted); font-size: 0.78rem; margin-top: 3px; }
    .mesaj-ok { color: var(--ok); font-size: 0.82rem; }
    .mesaj-hata { color: var(--danger); font-size: 0.82rem; }
    .btn {
      background: var(--accent);
      color: #0f172a;
      border: none;
      border-radius: 7px;
      padding: 6px 10px;
      font-weight: 600;
      text-decoration: none;
      font-size: 0.8rem;
      cursor: pointer;
      display: inline-block;
      white-space: nowrap;
    }
    .btn-secondary {
      background: #0f172a;
      color: var(--text);
      border: 1px solid var(--border);
    }
    .btn-danger {
      background: rgba(248, 113, 113, 0.14);
      color: var(--danger);
      border: 1px solid rgba(248, 113, 113, 0.4);
    }

    .alerts-stack { display: grid; gap: 8px; }
    .alert-box {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      border-radius: 10px;
      padding: 12px 14px;
      border: 1px solid var(--border);
      background: #172554;
      flex-wrap: wrap;
    }
    .alert-left { display: flex; align-items: flex-start; gap: 10px; }
    .alert-right { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .alert-don, .alert-kar {
      background: rgba(56, 189, 248, 0.12);
      border-color: rgba(56, 189, 248, 0.45);
    }
    .alert-yagis {
      background: rgba(96, 165, 250, 0.16);
      border-color: rgba(96, 165, 250, 0.55);
    }
    .alert-don-risk, .alert-ruzgar {
      background: rgba(251, 191, 36, 0.12);
      border-color: rgba(251, 191, 36, 0.45);
    }
    .alert-firtina {
      background: rgba(248, 113, 113, 0.15);
      border-color: rgba(248, 113, 113, 0.5);
    }
    .alert-icon { font-size: 1.35rem; line-height: 1.1; }
    .alert-title { font-size: 0.82rem; font-weight: 700; letter-spacing: 0.03em; }
    .alert-msg { font-size: 0.86rem; color: var(--text); margin-top: 2px; line-height: 1.38; }
    .prob-pill {
      background: #0f172a;
      border: 1px solid var(--accent);
      color: var(--accent);
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 0.78rem;
      font-weight: 700;
      white-space: nowrap;
    }
    .risk-pill {
      background: #0f172a;
      border: 1px solid var(--border);
      color: var(--muted);
      border-radius: 999px;
      padding: 4px 9px;
      font-size: 0.72rem;
      font-weight: 700;
      white-space: nowrap;
    }

    .summary-single {
      background: var(--card);
      border: 1px solid var(--accent);
      border-radius: 12px;
      padding: 16px 18px;
      display: grid;
      gap: 8px;
    }
    .summary-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      color: var(--muted);
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .summary-pill {
      background: #0f172a;
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 2px 9px;
      font-size: 0.74rem;
      color: var(--accent);
      font-weight: 700;
      text-transform: none;
    }
    .summary-main {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 1.3rem;
      font-weight: 700;
    }
    .summary-lines {
      display: flex;
      flex-wrap: wrap;
      gap: 8px 20px;
      font-size: 0.84rem;
      color: var(--muted);
    }
    .summary-lines strong { color: var(--text); font-weight: 600; }

    .summary-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      overflow-x: auto;
    }
    .panel-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;
    }
    .panel-header h2 { margin-bottom: 0; }
    .panel-sub { font-size: 0.78rem; color: var(--muted); }
    h2 { font-size: 0.88rem; color: var(--muted); margin-bottom: 10px; text-transform: uppercase; letter-spacing: 0.04em; }

    .forecast-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(116px, 1fr));
      gap: 8px;
    }
    .hour-box {
      background: #0f172a;
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 9px 6px;
      text-align: center;
    }
    .hour-time { color: var(--muted); font-size: 0.77rem; }
    .hour-icon { font-size: 1.35rem; margin: 4px 0 2px; line-height: 1.1; }
    .hour-desc { font-size: 0.71rem; color: var(--text); margin-bottom: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .prob-inline {
      display: inline-block;
      font-size: 0.7rem;
      font-weight: 700;
      padding: 1px 7px;
      border-radius: 999px;
      margin-bottom: 3px;
      background: rgba(56, 189, 248, 0.14);
      color: var(--accent);
      border: 1px solid rgba(56, 189, 248, 0.35);
    }
    .spread-pill {
      display: inline-block;
      font-size: 0.68rem;
      font-weight: 600;
      padding: 1px 6px;
      border-radius: 999px;
      margin-top: 3px;
      background: rgba(148, 163, 184, 0.12);
      color: var(--muted);
      border: 1px solid rgba(148, 163, 184, 0.25);
    }
    .hour-temp { font-size: 1.02rem; font-weight: 700; margin: 2px 0; }
    .delta-badge {
      display: inline-block;
      font-size: 0.7rem;
      font-weight: 600;
      padding: 1px 6px;
      border-radius: 999px;
      margin: 2px 0;
      background: rgba(148, 163, 184, 0.14);
      color: var(--muted);
    }
    .delta-up { background: rgba(251, 191, 36, 0.15); color: var(--warn); }
    .delta-down { background: rgba(56, 189, 248, 0.15); color: var(--accent); }
    .hour-sub { color: var(--muted); font-size: 0.71rem; margin-top: 2px; }

    .map-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
    .map-tab {
      background: #0f172a;
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 5px 11px;
      font-size: 0.78rem;
      font-weight: 600;
      cursor: pointer;
    }
    .map-tab.active {
      background: var(--accent);
      color: #0f172a;
      border-color: var(--accent);
    }
    .map-frame {
      width: 100%;
      height: 460px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: #0b1220;
      display: block;
    }

    table { width: 100%; border-collapse: collapse; }
    th, td { text-align: left; padding: 9px 8px; border-bottom: 1px solid var(--border); font-size: 0.9rem; }
    th { color: var(--muted); font-weight: 500; font-size: 0.8rem; }
    tr:last-child td { border-bottom: none; }
    tr.aykiri-satir { opacity: 0.62; }
    .outlier-badge {
      display: inline-block;
      margin-left: 6px;
      padding: 1px 6px;
      font-size: 0.68rem;
      font-weight: 700;
      border-radius: 999px;
      background: rgba(248, 113, 113, 0.16);
      color: var(--danger);
      border: 1px solid rgba(248, 113, 113, 0.45);
    }

    @media (max-width: 880px) {
      .app-layout { grid-template-columns: 1fr; }
      .mobil-ust-bar { display: flex; align-items: center; justify-content: flex-start; }
      .sidebar {
        display: none;
        position: static;
        flex-direction: column;
        width: 100%;
        gap: 6px;
        padding: 10px;
      }
      .sidebar.acik { display: flex; }
      .sidebar-title { display: none; }
      .nav-btn { width: 100%; white-space: normal; text-align: left; padding: 10px 12px; font-size: 0.88rem; }
      .summary-grid { grid-template-columns: 1fr; }
      input[type="text"] { width: 155px; }
    }
  </style>
  <script>
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
    }
  </script>
</head>
<body>
  <div class="app-layout">
    <div class="mobil-ust-bar">
      <button type="button" class="mobil-menu-btn" id="mobilMenuBtn">☰ Menü</button>
    </div>

    <aside class="sidebar" id="solSidebar">
      <div class="sidebar-title">Menü</div>
      <button type="button" class="nav-btn active" data-view="view-gunluk">☀️ Günlük (Ana Ekran)</button>
      <button type="button" class="nav-btn" data-view="view-7gun">📅 7 Günlük</button>
      <button type="button" class="nav-btn" data-view="view-15gun">🗓️ 15 Günlük</button>
      <button type="button" class="nav-btn" data-view="view-radar">🛰️ Canlı Radar</button>
      <button type="button" class="nav-btn" data-view="view-kaynak">📊 Kaynak Karşılaştırması</button>
      <button type="button" class="nav-btn" data-view="view-karne">🎯 Model Karnesi (Doğrulama)</button>
    </aside>

    <main class="main-content">
      <div class="header">
        <div class="top-bar">
          <div>
            <div class="city-temp-group">
              <span class="weather-hero-icon">{{ veri.anlik_ikon }}</span>
              <span class="city-title">{{ veri.konum }}</span>
              <span class="temp-inline">
                {% if veri.ortalama_sicaklik is not none %}{{ veri.ortalama_sicaklik }}°C{% else %}-{% endif %}
              </span>
              {% if veri.ortalama_hissedilen is not none %}
                <span class="feels-badge">Hissedilen {{ veri.ortalama_hissedilen }}°C</span>
              {% endif %}
              {% if veri.anlik_durum and veri.anlik_durum != '-' %}
                <span class="weather-badge">{{ veri.anlik_durum }}</span>
              {% endif %}
              {% if veri.guven_ozeti and veri.guven_ozeti.kaynak_sayisi > 0 %}
                <span class="consensus-badge {% if veri.guven_ozeti.seviye == 'Orta' %}consensus-orta{% elif veri.guven_ozeti.seviye == 'Düşük' %}consensus-dusuk{% endif %}">
                  {{ veri.guven_ozeti.kaynak_sayisi }} Kaynak{% if veri.guven_ozeti.sapma is not none %} • ±{{ veri.guven_ozeti.sapma }}°C{% endif %} • {{ veri.guven_ozeti.seviye }} Uyum
                </span>
              {% endif %}
            </div>
            <div class="muted">
              {{ veri.koordinat }} • {{ veri.guncelleme }} • {{ "Önbellek" if veri.onbellekten else "Canlı" }}
              {% if veri.guven_ozeti and veri.guven_ozeti.aykiri_sayisi > 0 %}
                • {{ veri.guven_ozeti.aykiri_sayisi }} aykırı değer filtrelendi
              {% endif %}
            </div>
          </div>

          <div class="center-controls">
            <form method="get" action="/" id="konumSecForm" style="display:inline-flex; gap:6px; align-items:center;">
              <select name="konum" id="konumSelect">
                {% for k in konumlar %}
                  <option value="{{ k.id }}" {% if k.id == veri.konum_id %}selected{% endif %}>{{ k.ad }}</option>
                {% endfor %}
              </select>
              <a href="{{ yenile_url }}" class="btn btn-secondary" id="yenileBtn">Canlı Yenile</a>
            </form>

            <form method="post" action="{{ url_for('sehir_kaldir') }}" id="kaldirForm" style="display:inline;">
              <input type="hidden" name="konum_id" value="{{ veri.konum_id }}">
              <input type="hidden" name="aktif_konum" value="{{ veri.konum_id }}">
              <button type="submit" class="btn btn-danger" id="kaldirBtn">Kaldır</button>
            </form>

            <form method="post" action="{{ url_for('varsayilanlari_geri_yukle') }}" id="varsayilanForm" style="display:none;">
              <button type="submit" class="btn btn-secondary" id="varsayilanBtn">Varsayılanları Yükle</button>
            </form>
          </div>
        </div>

        <div class="add-wrap">
          <form method="post" action="{{ url_for('sehir_ekle') }}" class="add-form" id="sehirForm">
            <input type="hidden" name="aktif_konum" value="{{ veri.konum_id }}">
            <input type="text" name="sehir_adi" id="sehirInput" autocomplete="off" placeholder="Şehir veya ilçe ara...">
            <button type="submit" class="btn">Şehir Ekle</button>
          </form>
          <div class="preview-box" id="onizlemeKutu"></div>
        </div>

        {% if durum_mesaji %}
          <div class="mesaj-ok" id="durumMesaji">{{ durum_mesaji }}</div>
        {% endif %}
        {% if hata_mesaji %}
          <div class="mesaj-hata" id="hataMesaji">{{ hata_mesaji }}</div>
        {% endif %}
      </div>

      <!-- 1. GÜNLÜK (ANA EKRAN) -->
      <section class="view-section active" id="view-gunluk">
        {% if veri.uyarilar %}
        <div class="alerts-stack">
          {% for u in veri.uyarilar %}
          <div class="alert-box alert-{{ u.tur }}">
            <div class="alert-left">
              <div class="alert-icon">{{ u.ikon }}</div>
              <div>
                <div class="alert-title">{{ u.baslik }}</div>
                <div class="alert-msg">{{ u.mesaj }}</div>
              </div>
            </div>
            <div class="alert-right">
              {% if u.risk %}<span class="risk-pill">{{ u.risk }}</span>{% endif %}
              <span class="prob-pill">%{{ u.yuzde }} İhtimal</span>
            </div>
          </div>
          {% endfor %}
        </div>
        {% endif %}

        {% if veri.gunluk %}
        <div class="summary-single">
          <div class="summary-head">
            <span>Günlük Özet • {{ veri.gunluk.kisa_tarih }}</span>
            <span class="summary-pill">%{{ veri.gunluk.olay_yuzdesi }} İhtimal</span>
          </div>
          <div class="summary-main">
            <span>{{ veri.gunluk.ikon }}</span>
            <span>{{ veri.gunluk.min }}° / {{ veri.gunluk.max }}°C</span>
          </div>
          <div class="summary-lines">
            <div>Durum: <strong>{{ veri.gunluk.durum }}</strong></div>
            <div>Hissedilen: <strong>{{ veri.gunluk.hissedilen_min }}° / {{ veri.gunluk.hissedilen_max }}°C</strong></div>
            <div>Yağış: <strong>{{ veri.gunluk.yagis_mm }} mm</strong></div>
            <div>Rüzgar: <strong>{{ veri.gunluk.ruzgar_kmh }} km/sa</strong></div>
            {% if veri.gunluk.model_sapma is not none %}
              <div>Model Sapması: <strong>±{{ veri.gunluk.model_sapma }}°C ({{ veri.gunluk.model_sayisi }} model)</strong></div>
            {% endif %}
          </div>
        </div>
        {% endif %}

        {% if veri.saatlik %}
        <div class="card">
          <div class="panel-header">
            <h2>24 Saatlik Değişim</h2>
            <span class="panel-sub">Saatlik hava olayı ihtimali (%), sıcaklık farkı, hissedilen ve yağış</span>
          </div>
          <div class="forecast-grid">
            {% for s in veri.saatlik %}
            <div class="hour-box">
              <div class="hour-time"><strong>{{ s.saat }}</strong></div>
              <div class="hour-icon">{{ s.ikon }}</div>
              <div class="hour-desc" title="{{ s.durum }}">{{ s.durum }}</div>
              <div><span class="prob-inline">%{{ s.olay_yuzdesi }}</span></div>
              <div class="hour-temp">{{ s.sicaklik }}°C</div>
              <div>
                <span class="delta-badge {% if s.degisim.startswith('+') %}delta-up{% elif s.degisim.startswith('-') and s.degisim != '-' %}delta-down{% endif %}">
                  {{ s.degisim }}
                </span>
              </div>
              {% if s.hissedilen is not none %}
                <div class="hour-sub">Hiss. {{ s.hissedilen }}°C</div>
              {% endif %}
              <div class="hour-sub">{{ s.ruzgar_kmh }} km/sa • {{ s.yagis_mm }} mm</div>
            </div>
            {% endfor %}
          </div>
        </div>
        {% endif %}
      </section>

      <!-- 2. 7 GÜNLÜK -->
      <section class="view-section" id="view-7gun">
        {% if veri.haftalik.gunler %}
        <div class="summary-single">
          <div class="summary-head">
            <span>7 Günlük Özet • {{ veri.haftalik.donem }}</span>
            <span class="summary-pill">Ort. %{{ veri.haftalik.olay_yuzdesi }}</span>
          </div>
          <div class="summary-main">
            <span>📅</span>
            <span>{{ veri.haftalik.min }}° / {{ veri.haftalik.max }}°C</span>
          </div>
          <div class="summary-lines">
            <div>Yağışlı Gün: <strong>{{ veri.haftalik.yagisli_gun }} gün</strong> (Toplam <strong>{{ veri.haftalik.toplam_yagis }} mm</strong>)</div>
            <div>Don Günü: <strong>{{ veri.haftalik.don_gunu }} gün</strong></div>
            {% if veri.haftalik.toplam_kar > 0 %}<div>Kar: <strong>{{ veri.haftalik.toplam_kar }} cm</strong></div>{% endif %}
            <div>En Yüksek Rüzgar: <strong>{{ veri.haftalik.maks_ruzgar }} km/sa</strong></div>
          </div>
        </div>

        <div class="card">
          <div class="panel-header">
            <h2>7 Günlük Çoklu Model Tahmini</h2>
            <span class="panel-sub">ECMWF, ICON ve GFS ağırlıklı ortalaması ile model sapması (±°C)</span>
          </div>
          <div class="forecast-grid">
            {% for g in veri.haftalik.gunler %}
            <div class="hour-box">
              <div class="hour-time"><strong>{{ g.gun_adi }}</strong> • {{ g.kisa_tarih }}</div>
              <div class="hour-icon">{{ g.ikon }}</div>
              <div class="hour-desc" title="{{ g.durum }}">{{ g.durum }}</div>
              <div><span class="prob-inline">%{{ g.olay_yuzdesi }}</span></div>
              <div class="hour-temp">{{ g.min }}° / {{ g.max }}°</div>
              <div>
                <span class="delta-badge {% if g.degisim.startswith('+') %}delta-up{% elif g.degisim.startswith('-') and g.degisim != '-' %}delta-down{% endif %}">
                  {{ g.degisim }}
                </span>
              </div>
              <div class="hour-sub">Hiss. {{ g.hissedilen_min }}°/{{ g.hissedilen_max }}°</div>
              <div class="hour-sub">{{ g.ruzgar_kmh }} km/sa • {{ g.yagis_mm }} mm</div>
              {% if g.model_sapma is not none %}
                <div><span class="spread-pill">±{{ g.model_sapma }}° • {{ g.model_sayisi }} model</span></div>
              {% endif %}
            </div>
            {% endfor %}
          </div>
        </div>
        {% endif %}
      </section>

      <!-- 3. 15 GÜNLÜK -->
      <section class="view-section" id="view-15gun">
        {% if veri.onbes_gun.gunler %}
        <div class="summary-single">
          <div class="summary-head">
            <span>15 Günlük Özet • {{ veri.onbes_gun.donem }}</span>
            <span class="summary-pill">Ort. %{{ veri.onbes_gun.olay_yuzdesi }}</span>
          </div>
          <div class="summary-main">
            <span>🗓️</span>
            <span>{{ veri.onbes_gun.min }}° / {{ veri.onbes_gun.max }}°C</span>
          </div>
          <div class="summary-lines">
            <div>Yağışlı Gün: <strong>{{ veri.onbes_gun.yagisli_gun }} gün</strong> (Toplam <strong>{{ veri.onbes_gun.toplam_yagis }} mm</strong>)</div>
            <div>Don Günü: <strong>{{ veri.onbes_gun.don_gunu }} gün</strong></div>
            {% if veri.onbes_gun.toplam_kar > 0 %}<div>Kar: <strong>{{ veri.onbes_gun.toplam_kar }} cm</strong></div>{% endif %}
            <div>En Yüksek Rüzgar: <strong>{{ veri.onbes_gun.maks_ruzgar }} km/sa</strong></div>
          </div>
        </div>

        <div class="card">
          <div class="panel-header">
            <h2>15 Günlük Tahmini Değişim</h2>
            <span class="panel-sub">15 gün boyunca günlük hava olayı ihtimali (%), sıcaklık seyri ve değişim</span>
          </div>
          <div class="forecast-grid">
            {% for g in veri.onbes_gun.gunler %}
            <div class="hour-box">
              <div class="hour-time"><strong>{{ g.gun_adi }}</strong> • {{ g.kisa_tarih }}</div>
              <div class="hour-icon">{{ g.ikon }}</div>
              <div class="hour-desc" title="{{ g.durum }}">{{ g.durum }}</div>
              <div><span class="prob-inline">%{{ g.olay_yuzdesi }}</span></div>
              <div class="hour-temp">{{ g.min }}° / {{ g.max }}°</div>
              <div>
                <span class="delta-badge {% if g.degisim.startswith('+') %}delta-up{% elif g.degisim.startswith('-') and g.degisim != '-' %}delta-down{% endif %}">
                  {{ g.degisim }}
                </span>
              </div>
              <div class="hour-sub">Hiss. {{ g.hissedilen_min }}°/{{ g.hissedilen_max }}°</div>
              <div class="hour-sub">{{ g.ruzgar_kmh }} km/sa • {{ g.yagis_mm }} mm</div>
            </div>
            {% endfor %}
          </div>
        </div>
        {% endif %}
      </section>

      <!-- 4. CANLI RADAR -->
      <section class="view-section" id="view-radar">
        {% if lat and lon %}
        <div class="card">
          <div class="panel-header">
            <h2>Canlı Radar ve Uydu Görüntüsü</h2>
            <div class="map-tabs">
              <button type="button" class="map-tab active" data-overlay="radar" data-product="radar">🌧️ Yağış Radarı</button>
              <button type="button" class="map-tab" data-overlay="satellite" data-product="satellite">🛰️ Uydu (Bulut)</button>
              <button type="button" class="map-tab" data-overlay="wind" data-product="ecmwf">💨 Rüzgar</button>
              <button type="button" class="map-tab" data-overlay="temp" data-product="ecmwf">🌡️ Sıcaklık</button>
              <button type="button" class="map-tab" data-overlay="rainAccu" data-product="ecmwf">💧 Yağış Birikimi</button>
              <button type="button" class="map-tab" data-overlay="snowAccu" data-product="ecmwf">❄️ Yeni Kar</button>
              <button type="button" class="map-tab" data-overlay="snowcover" data-product="ecmwf">🏔️ Kar Derinliği</button>
            </div>
          </div>
          <iframe
            id="radarFrame"
            class="map-frame"
            loading="lazy"
            src="https://embed.windy.com/embed2.html?lat={{ lat }}&lon={{ lon }}&detailLat={{ lat }}&detailLon={{ lon }}&zoom=8&level=surface&overlay=radar&product=radar&menu=&message=true&marker=true&calendar=now&pressure=&type=map&location=coordinates&detail=&metricWind=km%2Fh&metricTemp=%C2%B0C&radarRange=-1"
            frameborder="0">
          </iframe>
        </div>
        {% endif %}
      </section>

      <!-- 5. KAYNAK KARŞILAŞTIRMASI -->
      <section class="view-section" id="view-kaynak">
        {% if veri.kaynaklar %}
        <div class="card">
          <h2>Kaynak Karşılaştırması</h2>
          <table>
            <thead>
              <tr>
                <th>Kaynak</th>
                <th>Durum</th>
                <th>Sıcaklık</th>
                <th>Hissedilen</th>
                <th>Nem</th>
                <th>Rüzgar</th>
                <th>Yağış (1s)</th>
              </tr>
            </thead>
            <tbody>
              {% for k in veri.kaynaklar %}
              <tr class="{% if k.aykiri %}aykiri-satir{% endif %}">
                <td>
                  <strong>{{ k.kaynak }}</strong>
                  {% if k.aykiri %}<span class="outlier-badge" title="Medyandan 4.5°C'den fazla saptığı için ortalamadan çıkarıldı">Aykırı</span>{% endif %}
                </td>
                <td>{{ k.ikon }} {{ k.durum }}</td>
                <td>{{ k.sicaklik }}°C</td>
                <td>{{ k.hissedilen ~ '°C' if k.hissedilen is not none else '-' }}</td>
                <td>{{ '%' ~ k.nem if k.nem is not none else '-' }}</td>
                <td>{{ k.ruzgar_kmh ~ ' km/sa' if k.ruzgar_kmh is not none else '-' }}</td>
                <td>{{ k.yagis_mm ~ ' mm' if k.yagis_mm is not none else '-' }}</td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
        {% endif %}
      </section>

      <!-- 6. MODEL KARNESİ -->
      <section class="view-section" id="view-karne">
        {% if veri.karne and veri.karne.vadeler %}
        <div class="card">
          <div class="panel-header">
            <h2>Model Karnesi (Doğrulama)</h2>
            <span class="panel-sub">Kayıtlı gün: {{ veri.karne.toplam_gerceklesen }} • 3+ gün doğrulanan vadede ağırlıklar otomatik güncellenir</span>
          </div>
          <div class="summary-grid">
            {% for v in veri.karne.vadeler %}
            <div style="background:#0f172a; border:1px solid var(--border); border-radius:10px; padding:12px;">
              <div style="font-size:0.8rem; font-weight:700; color:var(--accent); margin-bottom:8px;">{{ v.ad }}</div>
              <table>
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Gün</th>
                    <th>Hata</th>
                    <th>Pay</th>
                  </tr>
                </thead>
                <tbody>
                  {% for m in v.modeller %}
                  <tr>
                    <td><strong>{{ m.model }}</strong></td>
                    <td>{{ m.adet }}</td>
                    <td>{{ m.mae ~ '°C' if m.mae is not none else '-' }}</td>
                    <td>
                      <span style="color:{{ '#4ade80' if m.aktif_dinamik else '#94a3b8' }}; font-weight:600;">
                        %{{ m.pay_yuzde }}
                      </span>
                    </td>
                  </tr>
                  {% endfor %}
                </tbody>
              </table>
            </div>
            {% endfor %}
          </div>
        </div>
        {% endif %}
      </section>
    </main>
  </div>

  <script>
    const VARSAYILAN_KONUMLAR = {{ konumlar | tojson }};
    const AKTIF_KONUM = {{ {
      "id": veri.konum_id,
      "ad": veri.konum,
      "lat": veri.lat,
      "lon": veri.lon
    } | tojson }};
    const STORAGE_KEY = "hava_motoru_konumlar_v1";
    const VIEW_KEY = "hava_motoru_aktif_gorunum";

    function depoOku() {
      try {
        const ham = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
        return {
          eklenenler: Array.isArray(ham.eklenenler) ? ham.eklenenler : [],
          silinenler: Array.isArray(ham.silinenler) ? ham.silinenler : [],
        };
      } catch (e) {
        return { eklenenler: [], silinenler: [] };
      }
    }

    function depoYaz(depo) {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(depo));
      } catch (e) {}
    }

    function slugYap(metin) {
      const tr = {"ç":"c","ğ":"g","ı":"i","ö":"o","ş":"s","ü":"u","Ç":"c","Ğ":"g","İ":"i","Ö":"o","Ş":"s","Ü":"u"};
      return String(metin || "")
        .split("").map((ch) => tr[ch] || ch).join("")
        .toLowerCase()
        .normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
    }

    function birlesikListe() {
      const depo = depoOku();
      const silinenSet = new Set(depo.silinenler);
      const liste = [];
      const gorulen = new Set();

      VARSAYILAN_KONUMLAR.forEach((k) => {
        if (!silinenSet.has(k.id)) {
          liste.push({ ...k, ozel: false });
          gorulen.add(k.id);
        }
      });

      depo.eklenenler.forEach((k) => {
        if (k && k.id && k.ad && k.lat !== undefined && k.lon !== undefined && !gorulen.has(k.id)) {
          liste.push({ ...k, ozel: true });
          gorulen.add(k.id);
        }
      });

      if (AKTIF_KONUM && AKTIF_KONUM.id && !gorulen.has(AKTIF_KONUM.id) && !silinenSet.has(AKTIF_KONUM.id)) {
        liste.push({ ...AKTIF_KONUM, ozel: true });
      }
      return liste;
    }

    function konumUrl(k, yenile) {
      const params = new URLSearchParams();
      if (k && k.id) params.set("konum", k.id);
      if (k && k.ozel && k.ad && k.lat !== undefined && k.lon !== undefined) {
        params.set("ad", k.ad);
        params.set("lat", String(k.lat));
        params.set("lon", String(k.lon));
      }
      if (yenile) params.set("yenile", "1");
      const hash = window.location.hash || "";
      return `/?${params.toString()}${hash}`;
    }

    const konumSelect = document.getElementById("konumSelect");
    const varsayilanForm = document.getElementById("varsayilanForm");
    const kaldirForm = document.getElementById("kaldirForm");
    const yenileBtn = document.getElementById("yenileBtn");

    function dropdownYenile() {
      if (!konumSelect) return;
      const liste = birlesikListe();
      konumSelect.innerHTML = "";
      liste.forEach((k) => {
        const opt = document.createElement("option");
        opt.value = k.id;
        opt.textContent = k.ad;
        if (k.id === AKTIF_KONUM.id) opt.selected = true;
        konumSelect.appendChild(opt);
      });
      if (varsayilanForm) {
        const depo = depoOku();
        varsayilanForm.style.display = depo.silinenler.length > 0 ? "inline" : "none";
      }
    }

    dropdownYenile();

    if (konumSelect) {
      konumSelect.addEventListener("change", () => {
        const liste = birlesikListe();
        const secilen = liste.find((k) => k.id === konumSelect.value);
        if (secilen) {
          window.location.href = konumUrl(secilen, false);
        }
      });
    }

    if (yenileBtn) {
      yenileBtn.addEventListener("click", (ev) => {
        const liste = birlesikListe();
        const secilen = liste.find((k) => k.id === AKTIF_KONUM.id) || AKTIF_KONUM;
        if (secilen && secilen.id) {
          ev.preventDefault();
          window.location.href = konumUrl(secilen, true);
        }
      });
    }

    if (kaldirForm) {
      kaldirForm.addEventListener("submit", (ev) => {
        ev.preventDefault();
        const depo = depoOku();
        const hedefId = AKTIF_KONUM.id;
        depo.eklenenler = depo.eklenenler.filter((k) => k.id !== hedefId);
        if (VARSAYILAN_KONUMLAR.some((k) => k.id === hedefId) && !depo.silinenler.includes(hedefId)) {
          depo.silinenler.push(hedefId);
        }
        depoYaz(depo);
        const kalan = birlesikListe().filter((k) => k.id !== hedefId);
        if (kalan.length > 0) {
          window.location.href = konumUrl(kalan[0], false);
        } else {
          dropdownYenile();
        }
      });
    }

    if (varsayilanForm) {
      varsayilanForm.addEventListener("submit", (ev) => {
        ev.preventDefault();
        const depo = depoOku();
        depo.silinenler = [];
        depoYaz(depo);
        window.location.href = "/";
      });
    }

    // Mobil sol 3 çizgi menü aç/kapa
    const mobilMenuBtn = document.getElementById("mobilMenuBtn");
    const solSidebar = document.getElementById("solSidebar");

    if (mobilMenuBtn && solSidebar) {
      mobilMenuBtn.addEventListener("click", () => {
        solSidebar.classList.toggle("acik");
      });
    }

    // Sekme geçişi ve görünümü hatırlama
    const navButtons = document.querySelectorAll(".nav-btn");
    const viewSections = document.querySelectorAll(".view-section");

    function gorunumAc(hedefId) {
      const hedef = document.getElementById(hedefId);
      if (!hedef) return;
      navButtons.forEach((b) => b.classList.toggle("active", b.getAttribute("data-view") === hedefId));
      viewSections.forEach((s) => s.classList.toggle("active", s.id === hedefId));
      try { sessionStorage.setItem(VIEW_KEY, hedefId); } catch (e) {}
      if (window.location.hash !== `#${hedefId}`) {
        history.replaceState(null, "", `${window.location.pathname}${window.location.search}#${hedefId}`);
      }
    }

    navButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const hedefId = btn.getAttribute("data-view");
        gorunumAc(hedefId);
        if (solSidebar) solSidebar.classList.remove("acik");
      });
    });

    const hashGorunum = (window.location.hash || "").replace(/^#/, "");
    let kayitliGorunum = "";
    try { kayitliGorunum = sessionStorage.getItem(VIEW_KEY) || ""; } catch (e) {}
    if (hashGorunum && document.getElementById(hashGorunum)) {
      gorunumAc(hashGorunum);
    } else if (kayitliGorunum && document.getElementById(kayitliGorunum)) {
      gorunumAc(kayitliGorunum);
    }

    // Şehir ekleme önizlemesi (XSS-güvenli + AbortController + 350ms debounce)
    const input = document.getElementById("sehirInput");
    const kutu = document.getElementById("onizlemeKutu");
    const form = document.getElementById("sehirForm");
    let zamanlayici = null;
    let aktifController = null;

    function kutuyuKapat() {
      kutu.style.display = "none";
      kutu.innerHTML = "";
    }

    function ozelKonumKaydetVeGit(item) {
      const depo = depoOku();
      const id = slugYap(item.ad) || "konum";
      depo.silinenler = depo.silinenler.filter((x) => x !== id);
      const varsayilan = VARSAYILAN_KONUMLAR.find((v) => v.id === id || v.ad.toLowerCase() === item.ad.toLowerCase());
      if (varsayilan) {
        depo.silinenler = depo.silinenler.filter((x) => x !== varsayilan.id);
        depoYaz(depo);
        window.location.href = konumUrl({ ...varsayilan, ozel: false }, false);
        return;
      }
      if (!depo.eklenenler.some((e) => e.id === id)) {
        depo.eklenenler.push({ id, ad: item.ad, lat: Number(item.lat), lon: Number(item.lon) });
      }
      depoYaz(depo);
      window.location.href = konumUrl({ id, ad: item.ad, lat: item.lat, lon: item.lon, ozel: true }, false);
    }

    async function oneriGetir(metin) {
      const sorgu = metin.trim();
      if (sorgu.length < 2) {
        kutuyuKapat();
        return;
      }
      if (aktifController) aktifController.abort();
      aktifController = new AbortController();

      try {
        const yanit = await fetch(`/yer-oneri?q=${encodeURIComponent(sorgu)}`, {
          signal: aktifController.signal,
        });
        const liste = await yanit.json();
        kutu.innerHTML = "";
        if (!Array.isArray(liste) || !liste.length) {
          const emptyDiv = document.createElement("div");
          emptyDiv.className = "preview-empty";
          emptyDiv.textContent = "Eşleşen konum bulunamadı";
          kutu.appendChild(emptyDiv);
          kutu.style.display = "block";
          return;
        }
        liste.forEach((item) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "preview-item";

          const titleDiv = document.createElement("div");
          titleDiv.className = "preview-title";
          titleDiv.textContent = item.ad || "";

          const subDiv = document.createElement("div");
          subDiv.className = "preview-sub";
          subDiv.textContent = item.alt_bilgi || "";

          btn.appendChild(titleDiv);
          btn.appendChild(subDiv);
          btn.addEventListener("click", () => {
            kutuyuKapat();
            ozelKonumKaydetVeGit(item);
          });
          kutu.appendChild(btn);
        });
        kutu.style.display = "block";
      } catch (e) {
        if (e.name !== "AbortError") kutuyuKapat();
      }
    }

    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const sorgu = (input.value || "").trim();
        if (sorgu.length < 2) return;
        try {
          const yanit = await fetch(`/yer-oneri?q=${encodeURIComponent(sorgu)}`);
          const liste = await yanit.json();
          if (Array.isArray(liste) && liste.length > 0) {
            ozelKonumKaydetVeGit(liste[0]);
          } else {
            kutu.innerHTML = "";
            const emptyDiv = document.createElement("div");
            emptyDiv.className = "preview-empty";
            emptyDiv.textContent = "Eşleşen konum bulunamadı";
            kutu.appendChild(emptyDiv);
            kutu.style.display = "block";
          }
        } catch (e) {}
      });
    }

    if (input) {
      input.addEventListener("input", () => {
        clearTimeout(zamanlayici);
        zamanlayici = setTimeout(() => oneriGetir(input.value), 350);
      });
    }

    document.addEventListener("click", (ev) => {
      if (!ev.target.closest(".add-wrap")) {
        kutuyuKapat();
      }
    });

    // Radar katman geçişi
    const radarFrame = document.getElementById("radarFrame");
    const mapTabs = document.querySelectorAll(".map-tab");
    const aktifLat = "{{ lat }}";
    const aktifLon = "{{ lon }}";

    mapTabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        if (!radarFrame) return;
        mapTabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        const overlay = tab.getAttribute("data-overlay");
        const product = tab.getAttribute("data-product");
        radarFrame.src = `https://embed.windy.com/embed2.html?lat=${encodeURIComponent(aktifLat)}&lon=${encodeURIComponent(aktifLon)}&detailLat=${encodeURIComponent(aktifLat)}&detailLon=${encodeURIComponent(aktifLon)}&zoom=8&level=surface&overlay=${encodeURIComponent(overlay)}&product=${encodeURIComponent(product)}&menu=&message=true&marker=true&calendar=now&pressure=&type=map&location=coordinates&detail=&metricWind=km%2Fh&metricTemp=%C2%B0C&radarRange=-1`;
      });
    });
  </script>
</body>
</html>
"""


def _koordinat_ayir(koordinat_metni: str) -> tuple[str, str]:
    parcalar = [p.strip() for p in (koordinat_metni or "").split(",")]
    if len(parcalar) == 2:
        return parcalar[0], parcalar[1]
    return "", ""


def _istek_analizi():
    konum_id = request.args.get("konum", "")
    zorla = request.args.get("yenile") == "1"
    ad = request.args.get("ad") or None
    lat = request.args.get("lat")
    lon = request.args.get("lon")
    return analiz_getir(
        konum_id=konum_id,
        zorla_yenile=zorla,
        lat=lat,
        lon=lon,
        konum_adi=ad,
    )


def _yenile_linki(veri: dict) -> str:
    params = {"konum": veri.get("konum_id", ""), "yenile": "1"}
    konum_ids = {k["id"] for k in konum_listesi()}
    if veri.get("konum_id") and veri.get("konum_id") not in konum_ids:
        params["ad"] = veri.get("konum", "")
        params["lat"] = str(veri.get("lat", ""))
        params["lon"] = str(veri.get("lon", ""))
    return f"/?{urlencode(params)}"


@app.route("/", methods=["GET"])
def index():
    durum_mesaji = request.args.get("durum") or None
    hata_mesaji = request.args.get("hata") or None

    veri = _istek_analizi()
    lat, lon = _koordinat_ayir(veri.get("koordinat", ""))
    return render_template_string(
        HTML_SABLON,
        veri=veri,
        konumlar=konum_listesi(),
        durum_mesaji=durum_mesaji,
        hata_mesaji=hata_mesaji,
        lat=lat,
        lon=lon,
        yenile_url=_yenile_linki(veri),
    )


@app.get("/api/analiz")
def api_analiz():
    return jsonify(_istek_analizi())


@app.get("/health")
def health():
    return jsonify({"status": "ok", "depo": depo_turu()})


@app.post("/api/kayit")
def api_kayit():
    global _kayit_calisiyor, _son_kayit_ts
    simdi_ts = time.time()
    with _kayit_lock:
        if _kayit_calisiyor:
            return jsonify({"atlandi": True, "mesaj": "Kayıt işlemi zaten sürüyor."}), 200
        gecen = simdi_ts - _son_kayit_ts
        if _son_kayit_ts > 0 and gecen < KAYIT_BEKLEME_SN:
            return jsonify({
                "atlandi": True,
                "mesaj": "Yakın zamanda kayıt alındı.",
                "kalan_sn": int(KAYIT_BEKLEME_SN - gecen),
            }), 200
        _kayit_calisiyor = True

    try:
        ozet = tum_konumlari_kaydet()
        with _kayit_lock:
            _son_kayit_ts = time.time()
        return jsonify({"atlandi": False, **ozet}), 200
    finally:
        with _kayit_lock:
            _kayit_calisiyor = False


@app.get("/yer-oneri")
def yer_oneri():
    sorgu = request.args.get("q", "")
    return jsonify(yer_onerileri_getir(sorgu, limit=6))


@app.post("/sehir-ekle")
def sehir_ekle():
    sehir_adi = request.form.get("sehir_adi", "")
    aktif_konum = request.form.get("aktif_konum", "")
    try:
        yeni_id, mesaj = konum_ekle(sehir_adi)
        return redirect(url_for("index", konum=yeni_id, durum=mesaj))
    except ValueError as exc:
        return redirect(url_for("index", konum=aktif_konum, hata=str(exc)))


@app.post("/sehir-kaldir")
def sehir_kaldir():
    hedef_id = request.form.get("konum_id", "")
    aktif_konum = request.form.get("aktif_konum", "")
    try:
        mesaj = konum_kaldir(hedef_id)
        donus_konum = "" if aktif_konum == hedef_id else aktif_konum
        return redirect(url_for("index", konum=donus_konum, durum=mesaj))
    except ValueError as exc:
        return redirect(url_for("index", konum=aktif_konum, hata=str(exc)))


@app.post("/varsayilanlari-yukle")
def varsayilanlari_geri_yukle():
    mesaj = varsayilanlari_yukle()
    return redirect(url_for("index", durum=mesaj))


@app.route("/icon-192.png")
def pwa_icon_192():
    resp = send_from_directory(STATIC_DIR, "icon-192.png", mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/icon-512.png")
def pwa_icon_512():
    resp = send_from_directory(STATIC_DIR, "icon-512.png", mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/manifest.json")
def manifest():
    return jsonify({
        "name": "Hava Motoru",
        "short_name": "Hava Motoru",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0f172a",
        "theme_color": "#0f172a",
        "icons": [
            {
                "src": "/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": "/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable",
            },
        ],
    })


@app.route("/sw.js")
def service_worker():
    js = """
    const CACHE_NAME = 'hava-motoru-v2';
    const STATIC_ASSETS = ['/manifest.json', '/icon-192.png', '/icon-512.png'];

    self.addEventListener('install', (event) => {
      event.waitUntil(
        caches.open(CACHE_NAME)
          .then((cache) => cache.addAll(STATIC_ASSETS))
          .catch(() => {})
          .then(() => self.skipWaiting())
      );
    });

    self.addEventListener('activate', (event) => {
      event.waitUntil(
        caches.keys()
          .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
          .then(() => self.clients.claim())
      );
    });

    self.addEventListener('fetch', (event) => {
      const req = event.request;
      if (req.method !== 'GET') return;
      const url = new URL(req.url);
      if (url.origin !== self.location.origin) return;
      if (url.pathname === '/api/kayit' || url.pathname === '/yer-oneri') return;

      event.respondWith(
        fetch(req)
          .then((resp) => {
            if (resp && resp.ok && resp.type === 'basic') {
              const copy = resp.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
            }
            return resp;
          })
          .catch(() => caches.match(req))
      );
    });
    """
    return Response(js, mimetype="application/javascript")


if __name__ == "__main__":
    host = "0.0.0.0" if os.environ.get("K_SERVICE") else "127.0.0.1"
    port = int(os.environ.get("PORT", "8080"))
    app.run(host=host, port=port, debug=False)
