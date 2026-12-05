import struct
import zlib
from flask import Flask, Response, jsonify, redirect, render_template_string, request, url_for
from hava_motoru import (
    analiz_getir,
    konum_ekle,
    konum_kaldir,
    konum_listesi,
    varsayilanlari_yukle,
    yer_onerileri_getir,
)

app = Flask(__name__)


def _png_olustur(boyut: int = 192) -> bytes:
    """Saf Python ile koyu zemin üzerinde güneş/hava simgeli gerçek PNG üretir."""
    bg = (15, 23, 42, 255)
    ring = (56, 189, 248, 255)
    sun = (251, 191, 36, 255)

    cx = (boyut - 1) / 2.0
    cy = (boyut - 1) / 2.0
    r_sun = boyut * 0.22
    r_inner = boyut * 0.36
    r_outer = boyut * 0.41

    raw = bytearray()
    for y in range(boyut):
        raw.append(0)  # PNG filter type 0 (None)
        dy = y - cy
        for x in range(boyut):
            dx = x - cx
            dist = (dx * dx + dy * dy) ** 0.5
            if dist <= r_sun:
                px = sun
            elif r_inner <= dist <= r_outer:
                px = ring
            else:
                px = bg
            raw.extend(px)

    def _chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + chunk_type + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", boyut, boyut, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", idat)
        + _chunk(b"IEND", b"")
    )


_ICON_192 = _png_olustur(192)
_ICON_512 = _png_olustur(512)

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
    .mobil-ust-bar {
      display: none;
    }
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
    .mobil-menu-btn:active {
      border-color: var(--accent);
      color: var(--accent);
    }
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
    .main-content {
      display: grid;
      gap: 14px;
      min-width: 0;
    }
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
    input[type="text"] { width: 175px; }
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
    .alert-don, .alert-kar {
      background: rgba(56, 189, 248, 0.12);
      border-color: rgba(56, 189, 248, 0.45);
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
      grid-template-columns: repeat(auto-fit, minmax(112px, 1fr));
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

    @media (max-width: 880px) {
      .app-layout { grid-template-columns: 1fr; }
      .mobil-ust-bar {
        display: flex;
        align-items: center;
        justify-content: flex-start;
      }
      .sidebar {
        display: none;
        position: static;
        flex-direction: column;
        width: 100%;
        gap: 6px;
        padding: 10px;
      }
      .sidebar.acik {
        display: flex;
      }
      .sidebar-title { display: none; }
      .nav-btn {
        width: 100%;
        white-space: normal;
        text-align: left;
        padding: 10px 12px;
        font-size: 0.88rem;
      }
      .summary-grid { grid-template-columns: 1fr; }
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
      <button type="button" class="nav-btn" data-view="view-karne">🎯 Model Karnesi (Yerel Doğrulama)</button>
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
            </div>
            <div class="muted">
              {{ veri.koordinat }} • {{ veri.guncelleme }} • {{ "Önbellek" if veri.onbellekten else "Canlı" }}
            </div>
          </div>

          <div class="center-controls">
            {% if konumlar %}
              <form method="get" action="/" style="display:inline-flex; gap:6px; align-items:center;">
                <select name="konum" onchange="this.form.submit()">
                  {% for k in konumlar %}
                    <option value="{{ k.id }}" {% if k.id == veri.konum_id %}selected{% endif %}>{{ k.ad }}</option>
                  {% endfor %}
                </select>
                <a href="/?konum={{ veri.konum_id }}&yenile=1" class="btn btn-secondary">Canlı Yenile</a>
              </form>

              {% if veri.konum_id %}
                <form method="post" action="{{ url_for('sehir_kaldir') }}" style="display:inline;">
                  <input type="hidden" name="konum_id" value="{{ veri.konum_id }}">
                  <input type="hidden" name="aktif_konum" value="{{ veri.konum_id }}">
                  <button type="submit" class="btn btn-danger">Kaldır</button>
                </form>
              {% endif %}
            {% else %}
              <form method="post" action="{{ url_for('varsayilanlari_geri_yukle') }}" style="display:inline;">
                <button type="submit" class="btn btn-secondary">Varsayılanları Yükle</button>
              </form>
            {% endif %}
          </div>
        </div>

        <div class="add-wrap">
          <form method="post" action="{{ url_for('sehir_ekle') }}" class="add-form" id="sehirForm">
            <input type="hidden" name="aktif_konum" value="{{ veri.konum_id }}">
            <input type="text" name="sehir_adi" id="sehirInput" autocomplete="off" placeholder="Şehir veya ilçe">
            <button type="submit" class="btn">Şehir Ekle</button>
          </form>
          <div class="preview-box" id="onizlemeKutu"></div>
        </div>

        {% if durum_mesaji %}
          <div class="mesaj-ok">{{ durum_mesaji }}</div>
        {% endif %}
        {% if hata_mesaji %}
          <div class="mesaj-hata">{{ hata_mesaji }}</div>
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
            <span class="prob-pill">%{{ u.yuzde }} İhtimal</span>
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
            <h2>7 Günlük Tahmini Değişim</h2>
            <span class="panel-sub">Günlük hava olayı ihtimali (%), en düşük/yüksek sıcaklık ve tepe farkı</span>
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
              <tr>
                <td><strong>{{ k.kaynak }}</strong></td>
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
            <h2>Model Karnesi (Yerel Doğrulama)</h2>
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
    // Mobil sol 3 çizgi menü aç/kapa
    const mobilMenuBtn = document.getElementById("mobilMenuBtn");
    const solSidebar = document.getElementById("solSidebar");

    if (mobilMenuBtn && solSidebar) {
      mobilMenuBtn.addEventListener("click", () => {
        solSidebar.classList.toggle("acik");
      });
    }

    // Sol menü geçişi
    const navButtons = document.querySelectorAll(".nav-btn[data-view]");
    const viewSections = document.querySelectorAll(".view-section");

    navButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const hedefId = btn.getAttribute("data-view");
        navButtons.forEach((b) => b.classList.remove("active"));
        viewSections.forEach((s) => s.classList.remove("active"));

        btn.classList.add("active");
        const hedef = document.getElementById(hedefId);
        if (hedef) hedef.classList.add("active");

        // Mobilde seçim yapınca menüyü otomatik kapat
        if (solSidebar) {
          solSidebar.classList.remove("acik");
        }
      });
    });

    // Şehir ekleme önizlemesi
    const input = document.getElementById("sehirInput");
    const kutu = document.getElementById("onizlemeKutu");
    const form = document.getElementById("sehirForm");
    let zamanlayici = null;

    function kutuyuKapat() {
      kutu.style.display = "none";
      kutu.innerHTML = "";
    }

    async function oneriGetir(metin) {
      if (metin.trim().length < 2) {
        kutuyuKapat();
        return;
      }
      try {
        const yanit = await fetch(`/yer-oneri?q=${encodeURIComponent(metin.trim())}`);
        const liste = await yanit.json();
        if (!liste.length) {
          kutu.innerHTML = '<div class="preview-empty">Eşleşen konum bulunamadı</div>';
          kutu.style.display = "block";
          return;
        }
        kutu.innerHTML = "";
        liste.forEach((item) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "preview-item";
          btn.innerHTML = `<div class="preview-title">${item.ad}</div><div class="preview-sub">${item.alt_bilgi}</div>`;
          btn.addEventListener("click", () => {
            input.value = item.ad;
            kutuyuKapat();
            form.submit();
          });
          kutu.appendChild(btn);
        });
        kutu.style.display = "block";
      } catch (e) {
        kutuyuKapat();
      }
    }

    input.addEventListener("input", () => {
      clearTimeout(zamanlayici);
      zamanlayici = setTimeout(() => oneriGetir(input.value), 200);
    });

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
        radarFrame.src = `https://embed.windy.com/embed2.html?lat=${aktifLat}&lon=${aktifLon}&detailLat=${aktifLat}&detailLon=${aktifLon}&zoom=8&level=surface&overlay=${overlay}&product=${product}&menu=&message=true&marker=true&calendar=now&pressure=&type=map&location=coordinates&detail=&metricWind=km%2Fh&metricTemp=%C2%B0C&radarRange=-1`;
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


@app.route("/", methods=["GET"])
def index():
    konum_id = request.args.get("konum", "")
    zorla = request.args.get("yenile") == "1"
    durum_mesaji = request.args.get("durum") or None
    hata_mesaji = request.args.get("hata") or None

    veri = analiz_getir(konum_id=konum_id, zorla_yenile=zorla)
    lat, lon = _koordinat_ayir(veri.get("koordinat", ""))
    return render_template_string(
        HTML_SABLON,
        veri=veri,
        konumlar=konum_listesi(),
        durum_mesaji=durum_mesaji,
        hata_mesaji=hata_mesaji,
        lat=lat,
        lon=lon,
    )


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
    return Response(_ICON_192, mimetype="image/png")


@app.route("/icon-512.png")
def pwa_icon_512():
    return Response(_ICON_512, mimetype="image/png")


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
                "purpose": "any"
            },
            {
                "src": "/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable"
            }
        ]
    })


@app.route("/sw.js")
def service_worker():
    js = """
    self.addEventListener('install', e => self.skipWaiting());
    self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
    self.addEventListener('fetch', e => {
      e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
    });
    """
    return Response(js, mimetype="application/javascript")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
