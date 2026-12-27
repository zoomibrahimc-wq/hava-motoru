import hashlib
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
    render_template,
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
    widget_verisi_olustur,
    yer_onerileri_getir,
)

app = Flask(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"


def _hesapla_asset_surumu() -> str:
    h = hashlib.sha256()
    bulundu = False
    for dosya in ("style.css", "app.js"):
        yol = STATIC_DIR / dosya
        if yol.exists():
            h.update(yol.read_bytes())
            bulundu = True
    return h.hexdigest()[:8] if bulundu else "v5"


ASSET_VERSION = _hesapla_asset_surumu()

KAYIT_BEKLEME_SN = 1800  # 30 dakika
_kayit_lock = threading.Lock()
_kayit_calisiyor = False
_son_kayit_ts = 0.0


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


@app.after_request
def add_static_cache_headers(response):
    if request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=300"
    return response


@app.route("/", methods=["GET"])
def index():
    durum_mesaji = request.args.get("durum") or None
    hata_mesaji = request.args.get("hata") or None

    veri = _istek_analizi()
    lat, lon = _koordinat_ayir(veri.get("koordinat", ""))
    return render_template(
        "index.html",
        veri=veri,
        konumlar=konum_listesi(),
        durum_mesaji=durum_mesaji,
        hata_mesaji=hata_mesaji,
        lat=lat,
        lon=lon,
        yenile_url=_yenile_linki(veri),
        asset_v=ASSET_VERSION,
    )


@app.get("/api/analiz")
def api_analiz():
    return jsonify(_istek_analizi())


@app.get("/api/widget")
def api_widget():
    veri = _istek_analizi()
    return jsonify(widget_verisi_olustur(veri))


@app.get("/indir/hava-motoru.apk")
def indir_android_widget():
    apk_path = STATIC_DIR / "hava-motoru-widget.apk"
    if not apk_path.exists():
        return jsonify({"hata": "Android widget paketi bulunamadı."}), 404
    resp = send_from_directory(
        STATIC_DIR,
        "hava-motoru-widget.apk",
        mimetype="application/vnd.android.package-archive",
        as_attachment=True,
        download_name="hava-motoru-widget.apk",
    )
    resp.headers["Cache-Control"] = "no-cache"
    return resp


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
        "background_color": "#0b1220",
        "theme_color": "#0b1220",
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
const CACHE_NAME = 'hava-motoru-__ASSET_VERSION__';
const STATIC_ASSETS = [
  '/static/style.css?v=__ASSET_VERSION__',
  '/static/app.js?v=__ASSET_VERSION__',
  '/manifest.json',
  '/icon-192.png',
  '/icon-512.png',
];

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
""".replace("__ASSET_VERSION__", ASSET_VERSION)
    resp = Response(js.strip(), mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


if __name__ == "__main__":
    host = "0.0.0.0" if os.environ.get("K_SERVICE") else "127.0.0.1"
    port = int(os.environ.get("PORT", "8080"))
    app.run(host=host, port=port, debug=False)
