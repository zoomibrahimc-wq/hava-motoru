from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sqlite3
import time
import unicodedata
import requests

VARSAYILAN_KONUMLAR: dict[str, dict] = {
    "tekirdag-suleymanpasa": {
        "ad": "Süleymanpaşa, Tekirdağ",
        "lat": 40.9780,
        "lon": 27.5085,
        "ozel": False,
    },
    "tekirdag-corlu": {
        "ad": "Çorlu, Tekirdağ",
        "lat": 41.1592,
        "lon": 27.8000,
        "ozel": False,
    },
    "tekirdag-cerkezkoy": {
        "ad": "Çerkezköy, Tekirdağ",
        "lat": 41.2867,
        "lon": 27.9997,
        "ozel": False,
    },
    "tekirdag-ergene": {
        "ad": "Ergene, Tekirdağ",
        "lat": 41.1856,
        "lon": 27.6972,
        "ozel": False,
    },
    "tekirdag-hayrabolu": {
        "ad": "Hayrabolu, Tekirdağ",
        "lat": 41.2156,
        "lon": 27.1050,
        "ozel": False,
    },
    "tekirdag-kapakli": {
        "ad": "Kapaklı, Tekirdağ",
        "lat": 41.3306,
        "lon": 27.9736,
        "ozel": False,
    },
    "tekirdag-malkara": {
        "ad": "Malkara, Tekirdağ",
        "lat": 40.8925,
        "lon": 26.9006,
        "ozel": False,
    },
    "tekirdag-marmaraereglisi": {
        "ad": "Marmaraereğlisi, Tekirdağ",
        "lat": 40.9711,
        "lon": 27.9553,
        "ozel": False,
    },
    "tekirdag-muratli": {
        "ad": "Muratlı, Tekirdağ",
        "lat": 41.1722,
        "lon": 27.4986,
        "ozel": False,
    },
    "tekirdag-saray": {
        "ad": "Saray, Tekirdağ",
        "lat": 41.4417,
        "lon": 27.9222,
        "ozel": False,
    },
    "tekirdag-sarkoy": {
        "ad": "Şarköy, Tekirdağ",
        "lat": 40.6147,
        "lon": 27.1103,
        "ozel": False,
    },
    "istanbul": {
        "ad": "İstanbul",
        "lat": 41.0082,
        "lon": 28.9784,
        "ozel": False,
    },
    "ankara": {
        "ad": "Ankara",
        "lat": 39.9334,
        "lon": 32.8597,
        "ozel": False,
    },
    "izmir": {
        "ad": "İzmir",
        "lat": 38.4237,
        "lon": 27.1428,
        "ozel": False,
    },
}

KAYNAK_AGIRLIKLARI: dict[str, float] = {
    "MGM": 1.6,
    "ECMWF": 1.5,
    "ICON": 1.4,
    "MET Norway": 1.2,
    "GFS": 1.0,
}

VARSAYILAN_VADE_AGIRLIKLARI: dict[str, dict[str, float]] = {
    "kisa": {"icon_seamless": 1.5, "ecmwf_ifs025": 1.3, "gfs_seamless": 1.0},
    "orta": {"ecmwf_ifs025": 1.5, "icon_seamless": 1.2, "gfs_seamless": 1.0},
    "uzun": {"ecmwf_ifs025": 1.6, "gfs_seamless": 1.1, "icon_seamless": 1.0},
}

MODEL_ETIKETLERI = {
    "ecmwf_ifs025": "ECMWF",
    "icon_seamless": "ICON",
    "gfs_seamless": "GFS",
}

GUN_ISIMLERI = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
AY_ISIMLERI = [
    "", "Oca", "Şub", "Mar", "Nis", "May", "Haz",
    "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara",
]

BASE_DIR = Path(__file__).resolve().parent
KONUMLAR_DOSYASI = BASE_DIR / "konumlar.json"
DOGRULAMA_DB = BASE_DIR / "dogrulama.db"
HEADERS = {"User-Agent": "HavaYorumMotoru/3.0 (iletisim@ornek.com)"}

ONBELLEK_SURESI_SN = 900  # 15 dakika
_onbellek: dict[str, dict] = {}


# --- SQLITE DOĞRULAMA VE DİNAMİK AĞIRLIK MOTORU ---

def _db_baglan() -> sqlite3.Connection:
    conn = sqlite3.connect(DOGRULAMA_DB)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tahmin_kayitlari (
            konum_id TEXT NOT NULL,
            tahmin_tarihi TEXT NOT NULL,
            hedef_tarih TEXT NOT NULL,
            vade TEXT NOT NULL,
            model TEXT NOT NULL,
            min_sic REAL,
            max_sic REAL,
            PRIMARY KEY (konum_id, tahmin_tarihi, hedef_tarih, model)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS gerceklesenler (
            konum_id TEXT NOT NULL,
            tarih TEXT NOT NULL,
            min_sic REAL,
            max_sic REAL,
            kaynak TEXT,
            PRIMARY KEY (konum_id, tarih)
        )
        """
    )
    return conn


def _vade_belirle(gun_farki: int) -> str:
    if gun_farki <= 2:
        return "kisa"
    if gun_farki <= 4:
        return "orta"
    return "uzun"


def gerceklesen_kaydet(konum_id: str, sicaklik: float | None, kaynak: str = "MGM") -> None:
    if sicaklik is None or not konum_id:
        return
    bugun = datetime.now().strftime("%Y-%m-%d")
    try:
        with _db_baglan() as conn:
            row = conn.execute(
                "SELECT min_sic, max_sic FROM gerceklesenler WHERE konum_id = ? AND tarih = ?",
                (konum_id, bugun),
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO gerceklesenler (konum_id, tarih, min_sic, max_sic, kaynak) VALUES (?, ?, ?, ?, ?)",
                    (konum_id, bugun, sicaklik, sicaklik, kaynak),
                )
            else:
                yeni_min = min(row[0], sicaklik) if row[0] is not None else sicaklik
                yeni_max = max(row[1], sicaklik) if row[1] is not None else sicaklik
                conn.execute(
                    "UPDATE gerceklesenler SET min_sic = ?, max_sic = ?, kaynak = ? WHERE konum_id = ? AND tarih = ?",
                    (yeni_min, yeni_max, kaynak, konum_id, bugun),
                )
    except sqlite3.Error:
        pass


def tahminleri_kaydet(konum_id: str, coklu_model: dict) -> None:
    tarihler = coklu_model.get("tarihler") or []
    daily = coklu_model.get("daily") or {}
    modeller = coklu_model.get("modeller") or []
    if not konum_id or not tarihler or not daily:
        return

    bugun_str = datetime.now().strftime("%Y-%m-%d")
    bugun_dt = datetime.strptime(bugun_str, "%Y-%m-%d")

    try:
        with _db_baglan() as conn:
            for idx, hedef_tarih in enumerate(tarihler):
                hedef_dt = datetime.strptime(hedef_tarih, "%Y-%m-%d")
                gun_farki = (hedef_dt - bugun_dt).days
                if gun_farki < 1:
                    continue
                vade = _vade_belirle(gun_farki)
                for m in modeller:
                    t_min = _model_degeri(daily, "temperature_2m_min", m, idx)
                    t_max = _model_degeri(daily, "temperature_2m_max", m, idx)
                    if t_min is None and t_max is None:
                        continue
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO tahmin_kayitlari
                        (konum_id, tahmin_tarihi, hedef_tarih, vade, model, min_sic, max_sic)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (konum_id, bugun_str, hedef_tarih, vade, m, t_min, t_max),
                    )
    except sqlite3.Error:
        pass


def vade_agirliklarini_getir(konum_id: str, vade: str) -> dict[str, float]:
    taban = dict(VARSAYILAN_VADE_AGIRLIKLARI.get(vade, VARSAYILAN_VADE_AGIRLIKLARI["orta"]))
    if not konum_id or not DOGRULAMA_DB.exists():
        return taban

    bugun_str = datetime.now().strftime("%Y-%m-%d")
    try:
        with _db_baglan() as conn:
            rows = conn.execute(
                """
                SELECT t.model,
                       COUNT(*) as adet,
                       AVG(
                           (ABS(COALESCE(t.min_sic, g.min_sic) - g.min_sic) +
                            ABS(COALESCE(t.max_sic, g.max_sic) - g.max_sic)) / 2.0
                       ) as mae
                FROM tahmin_kayitlari t
                JOIN gerceklesenler g
                  ON t.konum_id = g.konum_id AND t.hedef_tarih = g.tarih
                WHERE t.konum_id = ? AND t.vade = ? AND t.hedef_tarih < ?
                GROUP BY t.model
                """,
                (konum_id, vade, bugun_str),
            ).fetchall()

        for model, adet, mae in rows:
            if adet >= 3 and mae is not None and model in taban:
                taban[model] = round(2.5 / (float(mae) + 0.8), 3)
    except sqlite3.Error:
        pass

    return taban


def model_karnesi_getir(konum_id: str) -> dict:
    vadeler = [
        ("kisa", "Kısa Vade (1-2 Gün)"),
        ("orta", "Orta Vade (3-4 Gün)"),
        ("uzun", "Uzun Vade (5-7 Gün)"),
    ]
    bugun_str = datetime.now().strftime("%Y-%m-%d")
    sonuc = {"toplam_gerceklesen": 0, "vadeler": []}

    istatistik: dict[tuple[str, str], tuple[int, float | None]] = {}
    if konum_id and DOGRULAMA_DB.exists():
        try:
            with _db_baglan() as conn:
                row_say = conn.execute(
                    "SELECT COUNT(*) FROM gerceklesenler WHERE konum_id = ?",
                    (konum_id,),
                ).fetchone()
                sonuc["toplam_gerceklesen"] = int(row_say[0]) if row_say else 0

                rows = conn.execute(
                    """
                    SELECT t.vade, t.model,
                           COUNT(*) as adet,
                           AVG(
                               (ABS(COALESCE(t.min_sic, g.min_sic) - g.min_sic) +
                                ABS(COALESCE(t.max_sic, g.max_sic) - g.max_sic)) / 2.0
                           ) as mae
                    FROM tahmin_kayitlari t
                    JOIN gerceklesenler g
                      ON t.konum_id = g.konum_id AND t.hedef_tarih = g.tarih
                    WHERE t.konum_id = ? AND t.hedef_tarih < ?
                    GROUP BY t.vade, t.model
                    """,
                    (konum_id, bugun_str),
                ).fetchall()
                for vade, model, adet, mae in rows:
                    istatistik[(vade, model)] = (int(adet), round(float(mae), 2) if mae is not None else None)
        except sqlite3.Error:
            pass

    for vade_kod, vade_ad in vadeler:
        agirliklar = vade_agirliklarini_getir(konum_id, vade_kod)
        toplam_w = sum(agirliklar.values()) or 1.0
        satirlar = []
        for m_kod, m_ad in MODEL_ETIKETLERI.items():
            adet, mae = istatistik.get((vade_kod, m_kod), (0, None))
            w = agirliklar.get(m_kod, 1.0)
            satirlar.append({
                "model": m_ad,
                "adet": adet,
                "mae": mae,
                "agirlik": round(w, 2),
                "pay_yuzde": round((w / toplam_w) * 100),
                "aktif_dinamik": adet >= 3,
            })
        satirlar.sort(key=lambda x: x["agirlik"], reverse=True)
        sonuc["vadeler"].append({"kod": vade_kod, "ad": vade_ad, "modeller": satirlar})

    return sonuc


# --- YARDIMCI METEOROLOJİ FONKSİYONLARI ---

def hissedilen_hesapla(sicaklik: float | None, nem: float | None = None, ruzgar_kmh: float | None = None) -> float | None:
    if sicaklik is None:
        return None
    t = float(sicaklik)
    v = float(ruzgar_kmh) if ruzgar_kmh is not None else 0.0
    rh = float(nem) if nem is not None else 50.0

    if t <= 10.0 and v > 4.8:
        wc = 13.12 + 0.6215 * t - 11.37 * (v ** 0.16) + 0.3965 * t * (v ** 0.16)
        return round(wc, 1)

    if t >= 27.0 and rh >= 40.0:
        hi = (
            -8.78469475556
            + 1.61139411 * t
            + 2.33854883889 * rh
            - 0.14611605 * t * rh
            - 0.012308094 * (t ** 2)
            - 0.0164248277778 * (rh ** 2)
            + 0.002211732 * (t ** 2) * rh
            + 0.00072546 * t * (rh ** 2)
            - 0.000003582 * (t ** 2) * (rh ** 2)
        )
        return round(hi, 1)

    e = (rh / 100.0) * 6.105 * math.exp((17.27 * t) / (237.7 + t))
    ws = v / 3.6
    at = t + 0.33 * e - 0.70 * ws - 4.00
    return round(at, 1)


def hava_kodu_coz(kod: int | None) -> dict:
    if kod is None:
        return {"ikon": "🌡️", "durum": "Bilinmiyor", "kar": False, "yagisli": False}
    if kod == 0:
        return {"ikon": "☀️", "durum": "Hava Açık", "kar": False, "yagisli": False}
    if kod in (1, 2):
        return {"ikon": "⛅", "durum": "Parçalı Bulutlu", "kar": False, "yagisli": False}
    if kod == 3:
        return {"ikon": "☁️", "durum": "Çok Bulutlu", "kar": False, "yagisli": False}
    if kod in (45, 48):
        return {"ikon": "🌫️", "durum": "Sisli / Puslu", "kar": False, "yagisli": False}
    if kod in (51, 53, 55, 56, 57):
        return {"ikon": "🌦️", "durum": "Çiseleyen Yağmur", "kar": False, "yagisli": True}
    if kod in (61, 63, 65, 66, 67):
        return {"ikon": "🌧️", "durum": "Yağmurlu", "kar": False, "yagisli": True}
    if kod in (71, 73, 75, 77):
        return {"ikon": "❄️", "durum": "Karlı", "kar": True, "yagisli": True}
    if kod in (80, 81, 82):
        return {"ikon": "⛈️", "durum": "Sağanak Yağışlı", "kar": False, "yagisli": True}
    if kod in (85, 86):
        return {"ikon": "🌨️", "durum": "Kar Sağanağı", "kar": True, "yagisli": True}
    if kod in (95, 96, 99):
        return {"ikon": "⚡", "durum": "Gök Gürültülü Fırtına", "kar": False, "yagisli": True}
    return {"ikon": "🌤️", "durum": "Değişken", "kar": False, "yagisli": False}


def olay_yuzdesi_hesapla(
    kod: int | None,
    yagis_ihtimali: int | None,
    yagis_mm: float = 0.0,
    kar_cm: float = 0.0,
    ciy_farki: float | None = None,
    gun_indeksi: int = 0,
) -> int:
    durum = hava_kodu_coz(kod)
    prob = int(yagis_ihtimali) if yagis_ihtimali is not None else 0

    if durum["yagisli"] or yagis_mm > 0.1 or kar_cm > 0.0:
        taban = prob if prob > 0 else (75 if (yagis_mm >= 2.0 or kar_cm > 0.0) else 55)
        yuzde = taban
    elif kod in (45, 48):
        if ciy_farki is not None:
            yuzde = max(55, min(95, round(92 - ciy_farki * 8)))
        else:
            yuzde = 70
    else:
        yuzde = max(45, min(96, 96 - prob))

    if gun_indeksi >= 7:
        yuzde = max(35, yuzde - (gun_indeksi - 6) * 2)

    return max(10, min(98, int(yuzde)))


# --- KONUM YÖNETİMİ VE GEOCODING ---

def _slug_yap(metin: str) -> str:
    donusum = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    temiz = metin.translate(donusum).lower()
    temiz = unicodedata.normalize("NFKD", temiz).encode("ascii", "ignore").decode("ascii")
    temiz = re.sub(r"[^a-z0-9]+", "-", temiz).strip("-")
    return temiz


def _depo_oku() -> dict:
    varsayilan_depo = {"eklenenler": {}, "silinenler": []}
    if not KONUMLAR_DOSYASI.exists():
        return varsayilan_depo
    try:
        ham = json.loads(KONUMLAR_DOSYASI.read_text(encoding="utf-8"))
        if not isinstance(ham, dict):
            return varsayilan_depo

        eklenenler = {}
        raw_eklenen = ham.get("eklenenler") or {}
        if isinstance(raw_eklenen, dict):
            for k, v in raw_eklenen.items():
                if isinstance(v, dict) and "ad" in v and "lat" in v and "lon" in v:
                    eklenenler[k] = {
                        "ad": str(v["ad"]),
                        "lat": float(v["lat"]),
                        "lon": float(v["lon"]),
                        "ozel": True,
                    }

        raw_silinen = ham.get("silinenler") or []
        silinenler = [str(x) for x in raw_silinen if isinstance(x, str)]
        return {"eklenenler": eklenenler, "silinenler": silinenler}
    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        return varsayilan_depo


def _depo_yaz(depo: dict) -> None:
    KONUMLAR_DOSYASI.write_text(
        json.dumps(depo, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def tum_konumlari_getir() -> dict[str, dict]:
    depo = _depo_oku()
    silinen_set = set(depo["silinenler"])
    birlesik: dict[str, dict] = {}

    for k, v in VARSAYILAN_KONUMLAR.items():
        if k not in silinen_set:
            birlesik[k] = dict(v)

    for k, v in depo["eklenenler"].items():
        if k not in silinen_set:
            birlesik[k] = dict(v)

    return birlesik


def konum_listesi() -> list[dict]:
    tum = tum_konumlari_getir()
    return [
        {
            "id": k,
            "ad": v["ad"],
            "ozel": bool(v.get("ozel", False)),
        }
        for k, v in tum.items()
    ]


def _sorgu_parcala(yer_adi: str) -> tuple[str, str]:
    parcalar = [p.strip() for p in re.split(r"[/,|-]+", yer_adi.strip()) if p.strip()]
    if not parcalar:
        return "", ""
    if len(parcalar) == 1:
        return parcalar[0], ""
    return parcalar[0], parcalar[1]


def _aday_ekle(
    adaylar: list[dict],
    gorulen_adlar: set[str],
    ad: str,
    il: str,
    ulke: str,
    lat: float,
    lon: float,
    ulke_kodu: str,
    filtre_slug: str,
    kaynak_bonusu: int = 0,
) -> None:
    ad = ad.strip()
    il = il.strip()
    ulke = ulke.strip()
    if not ad:
        return

    if il and il.lower() != ad.lower():
        gorunen_ad = f"{ad}, {il}"
    elif ulke and ulke.lower() not in ("türkiye", "turkey"):
        gorunen_ad = f"{ad}, {ulke}"
    else:
        gorunen_ad = ad

    anahtar = gorunen_ad.lower()
    if anahtar in gorulen_adlar:
        return
    gorulen_adlar.add(anahtar)

    puan = kaynak_bonusu
    if filtre_slug and (
        filtre_slug in _slug_yap(il)
        or filtre_slug in _slug_yap(ulke)
        or filtre_slug in _slug_yap(gorunen_ad)
    ):
        puan += 15
    if ulke_kodu.upper() == "TR":
        puan += 5

    adaylar.append({
        "ad": gorunen_ad,
        "alt_bilgi": f"{ulke or 'Türkiye'} • {round(lat, 4)}, {round(lon, 4)}",
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "_puan": puan,
    })


def yer_onerileri_getir(yer_adi: str, limit: int = 6) -> list[dict]:
    ham = yer_adi.strip()
    if len(ham) < 2:
        return []

    ana_terim, bolge_filtresi = _sorgu_parcala(ham)
    ana_slug = _slug_yap(ana_terim)
    filtre_slug = _slug_yap(bolge_filtresi) if bolge_filtresi else ""
    birlesik_slug = _slug_yap(ham)
    birlesik_sorgu = f"{ana_terim} {bolge_filtresi}".strip()

    adaylar: list[dict] = []
    gorulen_adlar: set[str] = set()

    for v in VARSAYILAN_KONUMLAR.values():
        ad_slug = _slug_yap(v["ad"])
        if ana_slug and (ana_slug in ad_slug or (birlesik_slug and birlesik_slug in ad_slug)):
            parcalar = [p.strip() for p in v["ad"].split(",")]
            il_adi = parcalar[1] if len(parcalar) > 1 else ""
            _aday_ekle(
                adaylar,
                gorulen_adlar,
                ad=parcalar[0],
                il=il_adi,
                ulke="Türkiye",
                lat=float(v["lat"]),
                lon=float(v["lon"]),
                ulke_kodu="TR",
                filtre_slug=filtre_slug,
                kaynak_bonusu=20,
            )

    for deneme in [ana_terim, bolge_filtresi]:
        if not deneme or len(deneme) < 2:
            continue
        try:
            r = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": deneme, "count": 10, "language": "tr", "format": "json"},
                timeout=6,
            )
            r.raise_for_status()
            for item in r.json().get("results") or []:
                _aday_ekle(
                    adaylar,
                    gorulen_adlar,
                    ad=item.get("name") or "",
                    il=item.get("admin1") or "",
                    ulke=item.get("country") or "",
                    lat=float(item["latitude"]),
                    lon=float(item["longitude"]),
                    ulke_kodu=item.get("country_code") or "",
                    filtre_slug=filtre_slug,
                    kaynak_bonusu=4,
                )
        except (requests.RequestException, KeyError, TypeError, ValueError):
            pass

    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": birlesik_sorgu,
                "format": "json",
                "addressdetails": 1,
                "countrycodes": "tr",
                "limit": 8,
            },
            headers=HEADERS,
            timeout=7,
        )
        r.raise_for_status()
        for item in r.json() or []:
            addr = item.get("address") or {}
            ad = (
                addr.get("town")
                or addr.get("district")
                or addr.get("city")
                or addr.get("county")
                or addr.get("village")
                or (item.get("display_name") or "").split(",")[0]
            )
            il = addr.get("province") or addr.get("state") or ""
            _aday_ekle(
                adaylar,
                gorulen_adlar,
                ad=ad,
                il=il,
                ulke=addr.get("country") or "Türkiye",
                lat=float(item["lat"]),
                lon=float(item["lon"]),
                ulke_kodu=addr.get("country_code") or "TR",
                filtre_slug=filtre_slug,
                kaynak_bonusu=3,
            )
    except (requests.RequestException, KeyError, TypeError, ValueError):
        pass

    try:
        r = requests.get(
            "https://photon.komoot.io/api/",
            params={"q": birlesik_sorgu, "limit": 8, "lang": "de"},
            timeout=6,
        )
        r.raise_for_status()
        for feat in r.json().get("features") or []:
            props = feat.get("properties") or {}
            coords = (feat.get("geometry") or {}).get("coordinates") or []
            if len(coords) < 2:
                continue
            ad = props.get("name") or props.get("city") or ""
            il = props.get("state") or props.get("county") or ""
            ulke = props.get("country") or ""
            ulke_kodu = "TR" if ulke.lower() in ("turkey", "türkiye") else ""
            _aday_ekle(
                adaylar,
                gorulen_adlar,
                ad=ad,
                il=il,
                ulke=ulke,
                lat=float(coords[1]),
                lon=float(coords[0]),
                ulke_kodu=ulke_kodu,
                filtre_slug=filtre_slug,
                kaynak_bonusu=1,
            )
    except (requests.RequestException, KeyError, TypeError, ValueError):
        pass

    adaylar.sort(key=lambda x: x["_puan"], reverse=True)
    for a in adaylar:
        a.pop("_puan", None)
    return adaylar[:limit]


def yer_ara(yer_adi: str) -> dict | None:
    oneriler = yer_onerileri_getir(yer_adi, limit=1)
    return oneriler[0] if oneriler else None


def konum_ekle(yer_adi: str) -> tuple[str, str]:
    sorgu = yer_adi.strip()
    if not sorgu:
        raise ValueError("Eklenecek şehir veya ilçe adını yazmalısın.")

    bulunan = yer_ara(sorgu)
    if not bulunan:
        raise ValueError(f"'{sorgu}' için konum bulunamadı.")

    depo = _depo_oku()
    silinen_set = set(depo["silinenler"])

    for mevcut_id, mevcut_bilgi in tum_konumlari_getir().items():
        if mevcut_bilgi["ad"].lower() == bulunan["ad"].lower():
            return mevcut_id, f"'{mevcut_bilgi['ad']}' zaten listede."

    temel_id = _slug_yap(bulunan["ad"]) or "konum"
    konum_id = temel_id
    sayac = 2
    while konum_id in depo["eklenenler"] or (konum_id in VARSAYILAN_KONUMLAR and konum_id not in silinen_set):
        konum_id = f"{temel_id}-{sayac}"
        sayac += 1

    if konum_id in silinen_set:
        depo["silinenler"] = [x for x in depo["silinenler"] if x != konum_id]

    depo["eklenenler"][konum_id] = {
        "ad": bulunan["ad"],
        "lat": bulunan["lat"],
        "lon": bulunan["lon"],
        "ozel": True,
    }
    _depo_yaz(depo)
    return konum_id, f"'{bulunan['ad']}' listeye eklendi."


def konum_kaldir(konum_id: str) -> str:
    tum = tum_konumlari_getir()
    if konum_id not in tum:
        raise ValueError("Kaldırılacak konum listede bulunamadı.")

    silinen_ad = tum[konum_id]["ad"]
    depo = _depo_oku()

    if konum_id in depo["eklenenler"]:
        del depo["eklenenler"][konum_id]

    if konum_id in VARSAYILAN_KONUMLAR and konum_id not in depo["silinenler"]:
        depo["silinenler"].append(konum_id)

    _depo_yaz(depo)
    _onbellek.pop(konum_id, None)
    return f"'{silinen_ad}' listeden kaldırıldı."


def varsayilanlari_yukle() -> str:
    depo = _depo_oku()
    depo["silinenler"] = []
    _depo_yaz(depo)
    return "Varsayılan şehirler geri yüklendi."


# --- VERİ KAYNAKLARI ---

def open_meteo_cek(lat: float, lon: float, model: str | None = None, etiket: str = "ECMWF") -> dict | None:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": (
            "temperature_2m,apparent_temperature,relative_humidity_2m,dew_point_2m,"
            "precipitation,snowfall,weather_code,surface_pressure,"
            "wind_speed_10m,wind_direction_10m,wind_gusts_10m"
        ),
        "timezone": "auto",
    }
    if model:
        params["models"] = model

    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        cur = r.json().get("current", {})
        if not cur:
            return None
        kod = cur.get("weather_code")
        durum_bilgi = hava_kodu_coz(kod)
        sicaklik = cur.get("temperature_2m")
        nem = cur.get("relative_humidity_2m")
        ruzgar = cur.get("wind_speed_10m")
        hissedilen = cur.get("apparent_temperature")
        if hissedilen is None:
            hissedilen = hissedilen_hesapla(sicaklik, nem, ruzgar)

        return {
            "kaynak": etiket,
            "sicaklik": sicaklik,
            "hissedilen": hissedilen,
            "nem": nem,
            "ciy_noktasi": cur.get("dew_point_2m"),
            "basinc_hpa": cur.get("surface_pressure"),
            "yagis_mm": cur.get("precipitation"),
            "kar_cm": cur.get("snowfall", 0.0),
            "ruzgar_kmh": ruzgar,
            "ruzgar_hamle_kmh": cur.get("wind_gusts_10m"),
            "ruzgar_yon_derece": cur.get("wind_direction_10m"),
            "hava_kodu": kod,
            "ikon": durum_bilgi["ikon"],
            "durum": durum_bilgi["durum"],
        }
    except requests.RequestException:
        return None


def met_no_cek(lat: float, lon: float) -> dict | None:
    url = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
    params = {"lat": round(lat, 4), "lon": round(lon, 4)}
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=10)
        r.raise_for_status()
        timeseries = r.json().get("properties", {}).get("timeseries", [])
        if not timeseries:
            return None

        now = datetime.now(timezone.utc)
        en_yakin = min(
            timeseries,
            key=lambda item: abs(
                (datetime.fromisoformat(item["time"].replace("Z", "+00:00")) - now).total_seconds()
            ),
        )
        details = en_yakin.get("data", {}).get("instant", {}).get("details", {})
        next_1h = en_yakin.get("data", {}).get("next_1_hours", {}).get("details", {})
        ruzgar_ms = details.get("wind_speed")
        sicaklik = details.get("air_temperature")
        nem = details.get("relative_humidity")
        ruzgar_kmh = round(ruzgar_ms * 3.6, 1) if ruzgar_ms is not None else None

        return {
            "kaynak": "MET Norway",
            "sicaklik": sicaklik,
            "hissedilen": hissedilen_hesapla(sicaklik, nem, ruzgar_kmh),
            "nem": nem,
            "ciy_noktasi": None,
            "basinc_hpa": details.get("air_pressure_at_sea_level"),
            "yagis_mm": next_1h.get("precipitation_amount", 0.0),
            "kar_cm": 0.0,
            "ruzgar_kmh": ruzgar_kmh,
            "ruzgar_hamle_kmh": None,
            "ruzgar_yon_derece": details.get("wind_from_direction"),
            "hava_kodu": None,
            "ikon": "🌐",
            "durum": "-",
        }
    except requests.RequestException:
        return None


MGM_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Origin": "https://www.mgm.gov.tr",
    "Referer": "https://www.mgm.gov.tr/",
}

MGM_HADISE_HARITASI: dict[str, tuple[str, str]] = {
    "A": ("☀️", "Açık"),
    "AB": ("🌤️", "Az Bulutlu"),
    "PB": ("⛅", "Parçalı Bulutlu"),
    "CB": ("☁️", "Çok Bulutlu"),
    "HY": ("🌦️", "Hafif Yağmurlu"),
    "Y": ("🌧️", "Yağmurlu"),
    "KY": ("⛈️", "Kuvvetli Yağmurlu"),
    "GSY": ("⛈️", "Gökgürültülü Sağanak"),
    "K": ("❄️", "Kar Yağışlı"),
    "KKY": ("🌨️", "Karla Karışık Yağmur"),
    "SIS": ("🌫️", "Sisli"),
    "PUS": ("🌫️", "Puslu"),
    "R": ("💨", "Rüzgarlı"),
}


def _mgm_deger(val) -> float | None:
    if val is None:
        return None
    try:
        sayi = float(val)
        return None if sayi <= -999 else sayi
    except (TypeError, ValueError):
        return None


def mgm_cek(konum_adi: str) -> dict | None:
    parcalar = [p.strip() for p in konum_adi.split(",") if p.strip()]
    if not parcalar:
        return None

    if len(parcalar) >= 2:
        ilce, il = parcalar[0], parcalar[1]
    else:
        il, ilce = parcalar[0], ""

    try:
        r_merkez = requests.get(
            "https://servis.mgm.gov.tr/web/merkezler",
            params={"il": il},
            headers=MGM_HEADERS,
            timeout=10,
        )
        if r_merkez.status_code != 200:
            return None

        merkezler = r_merkez.json() or []
        if not merkezler:
            return None

        secilen = None
        if ilce:
            hedef_slug = _slug_yap(ilce)
            secilen = next(
                (m for m in merkezler if _slug_yap(m.get("ilce", "")) == hedef_slug),
                None,
            )
        if not secilen:
            secilen = merkezler[0]

        merkez_id = secilen.get("merkezId")
        if not merkez_id:
            return None

        r_son = requests.get(
            "https://servis.mgm.gov.tr/web/sondurumlar",
            params={"merkezid": merkez_id},
            headers=MGM_HEADERS,
            timeout=10,
        )
        if r_son.status_code != 200:
            return None

        liste = r_son.json() or []
        if not liste:
            return None

        d = liste[0]
        sicaklik = _mgm_deger(d.get("sicaklik"))
        if sicaklik is None:
            return None

        nem = _mgm_deger(d.get("nem"))
        ruzgar_kmh = _mgm_deger(d.get("ruzgarHiz"))
        basinc = _mgm_deger(d.get("aktuelBasinc")) or _mgm_deger(d.get("denizeIndirgenmisBasinc"))
        yagis = _mgm_deger(d.get("yagis00Now"))
        yon = _mgm_deger(d.get("ruzgarYon"))
        hadise = str(d.get("hadiseKodu") or "").strip().upper()
        ikon, durum = MGM_HADISE_HARITASI.get(hadise, ("🇹🇷", hadise or "-"))

        return {
            "kaynak": "MGM",
            "sicaklik": round(sicaklik, 1),
            "hissedilen": hissedilen_hesapla(sicaklik, nem, ruzgar_kmh),
            "nem": round(nem, 1) if nem is not None else None,
            "ciy_noktasi": None,
            "basinc_hpa": round(basinc, 1) if basinc is not None else None,
            "yagis_mm": round(yagis, 1) if yagis is not None else 0.0,
            "kar_cm": None,
            "ruzgar_kmh": round(ruzgar_kmh, 1) if ruzgar_kmh is not None else None,
            "ruzgar_hamle_kmh": None,
            "ruzgar_yon_derece": yon,
            "hava_kodu": None,
            "ikon": ikon,
            "durum": durum,
        }
    except (requests.RequestException, ValueError, KeyError):
        return None


def saatlik_tahmin_getir(lat: float, lon: float, saat_sayisi: int = 24) -> list[dict]:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": (
            "temperature_2m,apparent_temperature,dew_point_2m,"
            "precipitation_probability,precipitation,snowfall,weather_code,"
            "surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
        ),
        "timezone": "auto",
        "forecast_days": 3,
    }
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        hourly = r.json().get("hourly", {})
        zamanlar = hourly.get("time", [])
        sicakliklar = hourly.get("temperature_2m", [])
        hissedilenler = hourly.get("apparent_temperature", [])
        ciyler = hourly.get("dew_point_2m", [])
        yagis_ihtimalleri = hourly.get("precipitation_probability", [])
        yagislar = hourly.get("precipitation", [])
        karlar = hourly.get("snowfall", [])
        kodlar = hourly.get("weather_code", [])
        basinclar = hourly.get("surface_pressure", [])
        ruzgarlar = hourly.get("wind_speed_10m", [])
        hamleler = hourly.get("wind_gusts_10m", [])

        simdi = datetime.now().strftime("%Y-%m-%dT%H:00")
        baslangic = next((i for i, z in enumerate(zamanlar) if z >= simdi), 0)

        sonuc = []
        onceki_sicaklik = None
        for idx in range(baslangic, min(baslangic + saat_sayisi, len(zamanlar))):
            tarih_parca, saat_parca = zamanlar[idx].split("T")
            saat_etiketi = saat_parca[:5]
            kod = kodlar[idx] if idx < len(kodlar) else None
            durum_bilgi = hava_kodu_coz(kod)
            sic = sicakliklar[idx] if idx < len(sicakliklar) else None
            ciy = ciyler[idx] if idx < len(ciyler) else None
            ciy_fark = round(sic - ciy, 1) if (sic is not None and ciy is not None) else None
            yagis_mm = float(yagislar[idx] or 0.0) if idx < len(yagislar) else 0.0
            kar_cm = float(karlar[idx] or 0.0) if idx < len(karlar) else 0.0
            yagis_iht = yagis_ihtimalleri[idx] if idx < len(yagis_ihtimalleri) else 0

            if onceki_sicaklik is not None and sic is not None:
                fark = round(sic - onceki_sicaklik, 1)
                degisim = f"+{fark}°" if fark > 0 else (f"{fark}°" if fark < 0 else "0°")
            else:
                degisim = "-"
            onceki_sicaklik = sic

            sonuc.append({
                "tarih": tarih_parca,
                "saat": saat_etiketi,
                "sicaklik": sic,
                "degisim": degisim,
                "hissedilen": hissedilenler[idx] if idx < len(hissedilenler) else None,
                "ciy_noktasi": ciy,
                "basinc_hpa": basinclar[idx] if idx < len(basinclar) else None,
                "yagis_ihtimali": int(yagis_iht or 0),
                "olay_yuzdesi": olay_yuzdesi_hesapla(kod, yagis_iht, yagis_mm, kar_cm, ciy_fark, 0),
                "yagis_mm": round(yagis_mm, 1),
                "kar_cm": round(kar_cm, 1),
                "ruzgar_kmh": ruzgarlar[idx] if idx < len(ruzgarlar) else None,
                "ruzgar_hamle_kmh": hamleler[idx] if idx < len(hamleler) else None,
                "ikon": durum_bilgi["ikon"],
                "durum": durum_bilgi["durum"],
                "kar_var": durum_bilgi["kar"] or kar_cm > 0,
            })
        return sonuc
    except requests.RequestException:
        return []


def _tarih_etiketle(iso_tarih: str) -> tuple[str, str]:
    dt = datetime.strptime(iso_tarih, "%Y-%m-%d")
    gun_adi = GUN_ISIMLERI[dt.weekday()]
    kisa_tarih = f"{dt.day:02d} {AY_ISIMLERI[dt.month]}"
    return gun_adi, kisa_tarih


def gunluk_haftalik_15gun_getir(lat: float, lon: float) -> tuple[dict | None, dict, dict]:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": (
            "weather_code,temperature_2m_max,temperature_2m_min,"
            "apparent_temperature_max,apparent_temperature_min,"
            "precipitation_sum,snowfall_sum,precipitation_probability_max,"
            "wind_speed_10m_max,wind_gusts_10m_max"
        ),
        "timezone": "auto",
        "forecast_days": 15,
    }
    bos_ozet = {
        "gunler": [],
        "min": None,
        "max": None,
        "toplam_yagis": 0.0,
        "toplam_kar": 0.0,
        "yagisli_gun": 0,
        "don_gunu": 0,
        "maks_ruzgar": None,
        "olay_yuzdesi": 0,
        "donem": "-",
    }
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        daily = r.json().get("daily", {})
        tarihler = daily.get("time", [])
        kodlar = daily.get("weather_code", [])
        t_max = daily.get("temperature_2m_max", [])
        t_min = daily.get("temperature_2m_min", [])
        app_max = daily.get("apparent_temperature_max", [])
        app_min = daily.get("apparent_temperature_min", [])
        yagis = daily.get("precipitation_sum", [])
        kar = daily.get("snowfall_sum", [])
        yagis_prob = daily.get("precipitation_probability_max", [])
        ruzgar = daily.get("wind_speed_10m_max", [])
        hamle = daily.get("wind_gusts_10m_max", [])

        gunler: list[dict] = []
        onceki_max = None
        for i, tarih in enumerate(tarihler):
            gun_adi, kisa_tarih = _tarih_etiketle(tarih)
            kod = kodlar[i] if i < len(kodlar) else None
            durum_bilgi = hava_kodu_coz(kod)
            g_max = t_max[i] if i < len(t_max) else None
            g_min = t_min[i] if i < len(t_min) else None
            y_mm = round(float(yagis[i] or 0.0), 1) if i < len(yagis) else 0.0
            k_cm = round(float(kar[i] or 0.0), 1) if i < len(kar) else 0.0
            y_prob = int(yagis_prob[i] or 0) if i < len(yagis_prob) else 0

            if onceki_max is not None and g_max is not None:
                fark = round(g_max - onceki_max, 1)
                degisim = f"+{fark}°" if fark > 0 else (f"{fark}°" if fark < 0 else "0°")
            else:
                degisim = "-"
            onceki_max = g_max

            gunler.append({
                "tarih": tarih,
                "gun_adi": "Bugün" if i == 0 else ("Yarın" if i == 1 else gun_adi),
                "kisa_tarih": kisa_tarih,
                "kod": kod,
                "ikon": durum_bilgi["ikon"],
                "durum": durum_bilgi["durum"],
                "kar_var": durum_bilgi["kar"] or k_cm > 0,
                "min": g_min,
                "max": g_max,
                "degisim": degisim,
                "hissedilen_min": app_min[i] if i < len(app_min) else None,
                "hissedilen_max": app_max[i] if i < len(app_max) else None,
                "yagis_mm": y_mm,
                "kar_cm": k_cm,
                "yagis_ihtimali": y_prob,
                "olay_yuzdesi": olay_yuzdesi_hesapla(kod, y_prob, y_mm, k_cm, None, i),
                "ruzgar_kmh": ruzgar[i] if i < len(ruzgar) else None,
                "ruzgar_hamle_kmh": hamle[i] if i < len(hamle) else None,
            })

        def _ozet_cikar(dilim: list[dict]) -> dict:
            if not dilim:
                return dict(bos_ozet)
            ort_yuzde = round(sum(g["olay_yuzdesi"] for g in dilim) / len(dilim))
            return {
                "gunler": dilim,
                "donem": f"{dilim[0]['kisa_tarih']} – {dilim[-1]['kisa_tarih']}",
                "min": min((g["min"] for g in dilim if g["min"] is not None), default=None),
                "max": max((g["max"] for g in dilim if g["max"] is not None), default=None),
                "toplam_yagis": round(sum(g["yagis_mm"] for g in dilim), 1),
                "toplam_kar": round(sum(g["kar_cm"] for g in dilim), 1),
                "yagisli_gun": sum(1 for g in dilim if g["yagis_mm"] > 0.2),
                "don_gunu": sum(1 for g in dilim if g["min"] is not None and g["min"] <= 0.0),
                "maks_ruzgar": max((g["ruzgar_kmh"] for g in dilim if g["ruzgar_kmh"] is not None), default=None),
                "olay_yuzdesi": ort_yuzde,
            }

        gunluk_ozet = gunler[0] if gunler else None
        haftalik_ozet = _ozet_cikar(gunler[:7])
        on_bes_gun_ozet = _ozet_cikar(gunler[:15])
        return gunluk_ozet, haftalik_ozet, on_bes_gun_ozet
    except requests.RequestException:
        return None, dict(bos_ozet), dict(bos_ozet)


# --- ÇOKLU MODEL (ECMWF + ICON + GFS) VE ÜST DÜZEY UYARI MOTORU ---

def coklu_model_7gun_cek(lat: float, lon: float) -> dict:
    modeller = ["ecmwf_ifs025", "icon_seamless", "gfs_seamless"]
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_min,temperature_2m_max,precipitation_sum,snowfall_sum,wind_speed_10m_max,wind_gusts_10m_max",
        "models": ",".join(modeller),
        "timezone": "auto",
        "forecast_days": 7,
    }
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        daily = r.json().get("daily", {})
        tarihler = daily.get("time", [])
        return {"tarihler": tarihler, "daily": daily, "modeller": modeller}
    except requests.RequestException:
        return {"tarihler": [], "daily": {}, "modeller": modeller}


def _model_degeri(daily: dict, alan: str, model: str, idx: int) -> float | None:
    dizi = daily.get(f"{alan}_{model}") or []
    if idx < len(dizi) and dizi[idx] is not None:
        return float(dizi[idx])
    return None


def _agirlikli_mutabakat(
    model_degerleri: dict[str, float],
    kosul_fn,
    agirliklar: dict[str, float],
) -> tuple[float, int, int]:
    toplam_w = 0.0
    tutan_w = 0.0
    tutan_sayi = 0
    for m, val in model_degerleri.items():
        w = agirliklar.get(m, 1.0)
        toplam_w += w
        if kosul_fn(val):
            tutan_w += w
            tutan_sayi += 1
    oran = (tutan_w / toplam_w) if toplam_w > 0 else 0.0
    return oran, tutan_sayi, len(model_degerleri)


def uyari_uret(
    konum_id: str,
    veriler: list[dict],
    saatlik: list[dict] | None = None,
    haftalik: dict | None = None,
    coklu_model: dict | None = None,
) -> list[dict]:
    uyarilar: list[dict] = []
    hafta_gunleri = (haftalik or {}).get("gunler") or []
    saatlik = saatlik or []
    daily_cm = (coklu_model or {}).get("daily") or {}
    modeller = (coklu_model or {}).get("modeller") or []

    # 1. ANİ BASINÇ DÜŞÜŞÜ / CEPHE UYARISI (İlk 12 saat)
    basinclar = [s["basinc_hpa"] for s in saatlik[:12] if s.get("basinc_hpa") is not None]
    if len(basinclar) >= 7:
        max_dusus_6s = max(basinclar[i] - basinclar[i + 6] for i in range(len(basinclar) - 6))
        if max_dusus_6s >= 3.5:
            b_yuzde = max(65, min(95, round(58 + max_dusus_6s * 7)))
            uyarilar.append({
                "tur": "firtina" if max_dusus_6s >= 5.5 else "ruzgar",
                "ikon": "📉",
                "baslik": "ANİ BASINÇ DÜŞÜŞÜ / CEPHE YAKLAŞIYOR",
                "mesaj": f"Önümüzdeki 12 saatte basınç 6 saat içinde {max_dusus_6s:.1f} hPa düşüyor; sert hava değişimi ve yağış cephesi beklenir.",
                "yuzde": b_yuzde,
            })

    # 2. YOĞUN SİS VE GİZLİ BUZLANMA (Çiy noktası + hafif rüzgar, ilk 24 saat)
    sis_saatleri = []
    for s in saatlik[:24]:
        t, ciy, ruz = s.get("sicaklik"), s.get("ciy_noktasi"), s.get("ruzgar_kmh")
        if t is not None and ciy is not None and (t - ciy) <= 1.5 and (ruz is None or ruz <= 12.0):
            sis_saatleri.append(s)
    if len(sis_saatleri) >= 2:
        en_soguk_sis = min(s["sicaklik"] for s in sis_saatleri)
        sis_yuzde = max(60, min(94, round(70 + len(sis_saatleri) * 4)))
        if en_soguk_sis <= 1.5:
            uyarilar.append({
                "tur": "don-risk",
                "ikon": "🌫️",
                "baslik": "SİS VE GİZLİ BUZLANMA UYARISI (24 SAAT)",
                "mesaj": f"{sis_saatleri[0]['saat']} itibarıyla görüş düşüyor ve zemin {en_soguk_sis:.1f}°C'ye iniyor; köprü ve viyadüklerde gizli buzlanma riski.",
                "yuzde": sis_yuzde,
            })
        else:
            uyarilar.append({
                "tur": "don-risk",
                "ikon": "🌫️",
                "baslik": "YOĞUN SİS / PUS UYARISI (24 SAAT)",
                "mesaj": f"{sis_saatleri[0]['saat']} - {sis_saatleri[-1]['saat']} arası çiy noktasına ulaşılıyor; görüş mesafesi belirgin azalabilir.",
                "yuzde": sis_yuzde,
            })

    # 3. VADEYE GÖRE DİNAMİK AĞIRLIKLI 7 GÜNLÜK UYARILAR
    vade_onbellek = {
        "kisa": vade_agirliklarini_getir(konum_id, "kisa"),
        "orta": vade_agirliklarini_getir(konum_id, "orta"),
        "uzun": vade_agirliklarini_getir(konum_id, "uzun"),
    }

    don_gunleri, kar_gunleri, firtina_gunleri, yagis_gunleri = [], [], [], []

    for i, g in enumerate(hafta_gunleri):
        vade = _vade_belirle(i)
        agirliklar = vade_onbellek[vade]

        if modeller and daily_cm:
            min_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "temperature_2m_min", m, i)) is not None}
            kar_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "snowfall_sum", m, i)) is not None}
            yag_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "precipitation_sum", m, i)) is not None}
            ham_map = {
                m: v for m in modeller
                if (v := (_model_degeri(daily_cm, "wind_gusts_10m_max", m, i) or _model_degeri(daily_cm, "wind_speed_10m_max", m, i))) is not None
            }
        else:
            min_map = {"varsayilan": g["min"]} if g.get("min") is not None else {}
            kar_map = {"varsayilan": g["kar_cm"]} if g.get("kar_cm") is not None else {}
            yag_map = {"varsayilan": g["yagis_mm"]} if g.get("yagis_mm") is not None else {}
            h_val = g.get("ruzgar_hamle_kmh") or g.get("ruzgar_kmh")
            ham_map = {"varsayilan": h_val} if h_val is not None else {}

        if min_map:
            oran, tutan, toplam = _agirlikli_mutabakat(min_map, lambda v: v <= 0.0, agirliklar)
            if tutan > 0:
                yuzde = max(25, min(96, round(oran * 94 - i * 2)))
                don_gunleri.append((g["gun_adi"], min(min_map.values()), tutan, toplam, yuzde))

        if kar_map:
            oran, tutan, toplam = _agirlikli_mutabakat(kar_map, lambda v: v > 0.1, agirliklar)
            if tutan > 0:
                yuzde = max(20, min(95, round(oran * 90 - i * 2)))
                kar_gunleri.append((g["gun_adi"], max(kar_map.values()), tutan, toplam, yuzde))

        if ham_map:
            oran, tutan, toplam = _agirlikli_mutabakat(ham_map, lambda v: v >= 48.0, agirliklar)
            if tutan > 0:
                yuzde = max(25, min(94, round(oran * 88 - i * 2)))
                firtina_gunleri.append((g["gun_adi"], max(ham_map.values()), tutan, toplam, yuzde))

        if yag_map:
            oran, tutan, toplam = _agirlikli_mutabakat(yag_map, lambda v: v >= 12.0, agirliklar)
            if tutan > 0:
                yuzde = max(25, min(94, round(oran * 88 - i * 2)))
                yagis_gunleri.append((g["gun_adi"], max(yag_map.values()), tutan, toplam, yuzde))

    if don_gunleri:
        en_yuksek = max(x[4] for x in don_gunleri)
        detay = ", ".join(f"{x[0]} ({x[1]:.1f}°C • {x[2]}/{x[3]} model)" for x in don_gunleri[:4])
        uyarilar.append({
            "tur": "don",
            "ikon": "🥶",
            "baslik": "DON VE BUZLANMA UYARISI (7 GÜN)",
            "mesaj": f"Don öngörülen günler: {detay}.",
            "yuzde": en_yuksek,
        })

    if kar_gunleri:
        en_yuksek = max(x[4] for x in kar_gunleri)
        detay = ", ".join(f"{x[0]} ({x[1]:.1f} cm • {x[2]}/{x[3]} model)" for x in kar_gunleri[:4])
        uyarilar.append({
            "tur": "kar",
            "ikon": "❄️",
            "baslik": "KAR YAĞIŞI UYARISI (7 GÜN)",
            "mesaj": f"Kar ihtimali olan günler: {detay}.",
            "yuzde": en_yuksek,
        })

    if firtina_gunleri:
        en_yuksek = max(x[4] for x in firtina_gunleri)
        tepe_hiz = max(x[1] for x in firtina_gunleri)
        detay = ", ".join(f"{x[0]} ({x[1]:.0f} km/sa • {x[2]}/{x[3]} model)" for x in firtina_gunleri[:3])
        uyarilar.append({
            "tur": "firtina" if tepe_hiz >= 65.0 else "ruzgar",
            "ikon": "🌪️" if tepe_hiz >= 65.0 else "💨",
            "baslik": "FIRTINA / KUVVETLİ HAMLE UYARISI (7 GÜN)",
            "mesaj": f"Sert rüzgar hamleleri: {detay}.",
            "yuzde": en_yuksek,
        })

    if yagis_gunleri:
        en_yuksek = max(x[4] for x in yagis_gunleri)
        detay = ", ".join(f"{x[0]} ({x[1]:.1f} mm • {x[2]}/{x[3]} model)" for x in yagis_gunleri[:3])
        uyarilar.append({
            "tur": "don",
            "ikon": "⛈️",
            "baslik": "KUVVETLİ YAĞIŞ / SAĞANAK UYARISI (7 GÜN)",
            "mesaj": f"Yüksek yağış riski: {detay}.",
            "yuzde": en_yuksek,
        })

    return uyarilar


def agirlikli_ortalama(veriler: list[dict], alan: str) -> float | None:
    toplam = 0.0
    agirlik_toplam = 0.0
    for v in veriler:
        deger = v.get(alan)
        if deger is None:
            continue
        w = KAYNAK_AGIRLIKLARI.get(v.get("kaynak", ""), 1.0)
        toplam += float(deger) * w
        agirlik_toplam += w
    if agirlik_toplam == 0:
        return None
    return round(toplam / agirlik_toplam, 1)


def analiz_getir(konum_id: str | None = None, zorla_yenile: bool = False) -> dict:
    tum_konumlar = tum_konumlari_getir()
    if not tum_konumlar:
        return {
            "konum_id": "",
            "konum": "Kayıtlı Konum Yok",
            "koordinat": "-",
            "guncelleme": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
            "ortalama_sicaklik": None,
            "ortalama_hissedilen": None,
            "anlik_ikon": "🌡️",
            "anlik_durum": "-",
            "uyarilar": [],
            "gunluk": None,
            "haftalik": {"gunler": []},
            "onbes_gun": {"gunler": []},
            "kaynaklar": [],
            "saatlik": [],
            "karne": {"toplam_gerceklesen": 0, "vadeler": []},
            "onbellekten": False,
        }

    if konum_id and konum_id in tum_konumlar:
        secili_id = konum_id
    elif "tekirdag-suleymanpasa" in tum_konumlar:
        secili_id = "tekirdag-suleymanpasa"
    else:
        secili_id = next(iter(tum_konumlar.keys()))

    konum_bilgi = tum_konumlar[secili_id]
    lat_val = konum_bilgi["lat"]
    lon_val = konum_bilgi["lon"]
    konum_adi = konum_bilgi["ad"]

    simdi_ts = time.time()
    kayit = _onbellek.get(secili_id)
    if (
        not zorla_yenile
        and kayit is not None
        and kayit.get("veri") is not None
        and (simdi_ts - kayit.get("zaman", 0.0)) < ONBELLEK_SURESI_SN
    ):
        kopya = dict(kayit["veri"])
        kopya["onbellekten"] = True
        return kopya

    aday_kaynaklar = [
        open_meteo_cek(lat_val, lon_val, model="ecmwf_ifs025", etiket="ECMWF"),
        open_meteo_cek(lat_val, lon_val, model="icon_seamless", etiket="ICON"),
        open_meteo_cek(lat_val, lon_val, model="gfs_seamless", etiket="GFS"),
        met_no_cek(lat_val, lon_val),
        mgm_cek(konum_adi),
    ]
    kaynaklar = [c for c in aday_kaynaklar if c]
    saatlik = saatlik_tahmin_getir(lat_val, lon_val, saat_sayisi=24)
    gunluk_ozet, haftalik_ozet, on_bes_gun_ozet = gunluk_haftalik_15gun_getir(lat_val, lon_val)
    coklu_model = coklu_model_7gun_cek(lat_val, lon_val)

    ort_sicaklik = agirlikli_ortalama(kaynaklar, "sicaklik")
    ort_hissedilen = agirlikli_ortalama(kaynaklar, "hissedilen")

    mgm_kayit = next((k for k in kaynaklar if k["kaynak"] == "MGM"), None)
    if mgm_kayit and mgm_kayit.get("sicaklik") is not None:
        gerceklesen_kaydet(secili_id, mgm_kayit["sicaklik"], "MGM")
    elif ort_sicaklik is not None:
        gerceklesen_kaydet(secili_id, ort_sicaklik, "Ortalama")
    tahminleri_kaydet(secili_id, coklu_model)

    birincil_durum = next((k for k in kaynaklar if k.get("hava_kodu") is not None), None)
    anlik_ikon = birincil_durum["ikon"] if birincil_durum else "🌤️"
    anlik_durum = birincil_durum["durum"] if birincil_durum else "-"

    paket = {
        "konum_id": secili_id,
        "konum": konum_adi,
        "koordinat": f"{lat_val}, {lon_val}",
        "guncelleme": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
        "ortalama_sicaklik": ort_sicaklik,
        "ortalama_hissedilen": ort_hissedilen,
        "anlik_ikon": anlik_ikon,
        "anlik_durum": anlik_durum,
        "uyarilar": uyari_uret(secili_id, kaynaklar, saatlik, haftalik_ozet, coklu_model),
        "gunluk": gunluk_ozet,
        "haftalik": haftalik_ozet,
        "onbes_gun": on_bes_gun_ozet,
        "kaynaklar": kaynaklar,
        "saatlik": saatlik,
        "karne": model_karnesi_getir(secili_id),
        "onbellekten": False,
    }
    _onbellek[secili_id] = {"zaman": simdi_ts, "veri": paket}
    return paket


if __name__ == "__main__":
    sonuc = analiz_getir(zorla_yenile=True)
    print(f"\n=== {sonuc['konum']} ({sonuc['ortalama_sicaklik']}°C) ===\n")
    for k in sonuc["kaynaklar"]:
        print(f"- {k['kaynak']:12s} | {k['sicaklik']}°C | {k['durum']}")
    for u in sonuc["uyarilar"]:
        print(f"- {u['baslik']} (%{u['yuzde']}): {u['mesaj']}")