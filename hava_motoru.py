from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
try:
    import sqlite3
    _SQLITE_ERROR: type[BaseException] = sqlite3.Error
except ImportError:
    sqlite3 = None
    _SQLITE_ERROR = Exception
import statistics
import threading
import time
import unicodedata
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import os
import requests
from requests.adapters import HTTPAdapter

TR_TZ = ZoneInfo("Europe/Istanbul")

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

MODEL_META: dict[str, dict[str, str]] = {
    "ecmwf_ifs": {
        "etiket": "ECMWF 9km",
        "kisa": "ECMWF",
        "tur": "Fiziksel",
        "cozunurluk": "9 km",
        "aile": "ECMWF",
    },
    "ecmwf_aifs025_single": {
        "etiket": "ECMWF AIFS",
        "kisa": "AIFS",
        "tur": "AI",
        "cozunurluk": "25 km",
        "aile": "ECMWF AI",
    },
    "icon_seamless": {
        "etiket": "ICON-EU",
        "kisa": "ICON",
        "tur": "Bölgesel",
        "cozunurluk": "6.5 km",
        "aile": "DWD",
    },
    "ukmo_seamless": {
        "etiket": "UKMO 10km",
        "kisa": "UKMO",
        "tur": "Fiziksel",
        "cozunurluk": "10 km",
        "aile": "Met Office",
    },
    "meteofrance_arpege_europe": {
        "etiket": "ARPEGE EU",
        "kisa": "ARPEGE",
        "tur": "Bölgesel",
        "cozunurluk": "11 km",
        "aile": "Météo-France",
    },
    "gem_global": {
        "etiket": "GEM 15km",
        "kisa": "GEM",
        "tur": "Fiziksel",
        "cozunurluk": "15 km",
        "aile": "ECCC",
    },
    "gfs_seamless": {
        "etiket": "GFS",
        "kisa": "GFS",
        "tur": "Fiziksel",
        "cozunurluk": "25 km",
        "aile": "NOAA",
    },
}

MODEL_LISTESI = list(MODEL_META.keys())
MODEL_ETIKETLERI = {k: v["etiket"] for k, v in MODEL_META.items()}
LEGACY_MODEL_HARITASI = {"ecmwf_ifs025": "ecmwf_ifs"}

KAYNAK_AGIRLIKLARI: dict[str, float] = {
    "MGM": 1.8,
    "ECMWF 9km": 1.5,
    "ICON-EU": 1.45,
    "UKMO 10km": 1.25,
    "ARPEGE EU": 1.25,
    "ECMWF AIFS": 1.2,
    "MET Norway": 1.15,
    "GEM 15km": 1.05,
    "GFS": 1.0,
}

VARSAYILAN_VADE_AGIRLIKLARI: dict[str, dict[str, float]] = {
    "kisa": {
        "icon_seamless": 1.6,
        "ecmwf_ifs": 1.5,
        "meteofrance_arpege_europe": 1.35,
        "ukmo_seamless": 1.3,
        "ecmwf_aifs025_single": 1.2,
        "gem_global": 1.0,
        "gfs_seamless": 1.0,
    },
    "orta": {
        "ecmwf_ifs": 1.6,
        "ecmwf_aifs025_single": 1.5,
        "icon_seamless": 1.3,
        "ukmo_seamless": 1.25,
        "meteofrance_arpege_europe": 1.1,
        "gem_global": 1.05,
        "gfs_seamless": 1.0,
    },
    "uzun": {
        "ecmwf_aifs025_single": 1.65,
        "ecmwf_ifs": 1.6,
        "ukmo_seamless": 1.2,
        "gem_global": 1.15,
        "gfs_seamless": 1.1,
        "icon_seamless": 1.05,
        "meteofrance_arpege_europe": 1.0,
    },
}

ENSEMBLE_MODELLERI = [
    "ecmwf_ifs025",
    "ecmwf_aifs025",
    "icon_seamless",
    "gfs025",
    "gem_global",
]

ENSEMBLE_AILE_META: dict[str, str] = {
    "ecmwf_ifs025_ensemble": "ECMWF IFS ENS",
    "ecmwf_aifs025_ensemble": "ECMWF AIFS ENS",
    "icon_seamless_eps": "ICON EPS",
    "ncep_gefs025": "NOAA GEFS",
    "gem_global_ensemble": "ECCC GEPS",
}

UST_HAVA_MODELLERI = ["ecmwf_ifs025", "icon_seamless", "gfs_seamless"]

PUSULA_YONLERI = [
    "K", "KKD", "KD", "DKD",
    "D", "DGD", "GD", "GGD",
    "G", "GGB", "GB", "BGB",
    "B", "BKB", "KB", "KKB",
]

GUN_ISIMLERI = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
AY_ISIMLERI = [
    "", "Oca", "Şub", "Mar", "Nis", "May", "Haz",
    "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara",
]

BASE_DIR = Path(__file__).resolve().parent
KONUMLAR_DOSYASI = BASE_DIR / "konumlar.json"
DOGRULAMA_DB = BASE_DIR / "dogrulama.db"
FIREBASE_CONFIG_DOSYASI = BASE_DIR / "firebase-applet-config.json"

HEADERS = {"User-Agent": "HavaMotoru/4.0 (+https://github.com/zoomibrahimc-wq/hava-motoru)"}
MGM_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Origin": "https://www.mgm.gov.tr",
    "Referer": "https://www.mgm.gov.tr/",
}

ONBELLEK_SURESI_SN = 900  # 15 dakika
DOGRULAMA_ONBELLEK_SN = 900
MGM_MERKEZ_ONBELLEK_SN = 86400  # 24 saat
YER_ONERI_ONBELLEK_SN = 600  # 10 dakika
AYKIRI_ESIK_C = 4.5

_cache_lock = threading.Lock()
_onbellek: dict[str, dict] = {}
_dogrulama_cache: dict[tuple[str, str], dict] = {}
_mgm_merkez_cache: dict[str, dict] = {}
_yer_oneri_cache: dict[str, dict] = {}

_http_lock = threading.Lock()
_session: requests.Session | None = None

_fs_lock = threading.Lock()
_fs_init_yapildi = False
_fs_client = None
_fs_hata: str | None = None


def simdi_tr() -> datetime:
    return datetime.now(TR_TZ)


def _guvenli_tz(tz_adi: str | None):
    if tz_adi:
        try:
            return ZoneInfo(tz_adi)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    return TR_TZ


def _http_session() -> requests.Session:
    global _session
    with _http_lock:
        if _session is None:
            s = requests.Session()
            adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
            s.mount("https://", adapter)
            s.mount("http://", adapter)
            _session = s
        return _session


def _http_get(url: str, **kwargs) -> requests.Response:
    return _http_session().get(url, **kwargs)


# --- KALICI DOĞRULAMA DEPOSU (FIRESTORE ÖNCELİKLİ, SQLITE WAL YEDEK) ---

def _firestore_ayarlari() -> tuple[str | None, str | None]:
    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("GCLOUD_PROJECT")
    database_id = os.environ.get("FIRESTORE_DATABASE_ID")

    if (not project_id or not database_id) and FIREBASE_CONFIG_DOSYASI.exists():
        try:
            cfg = json.loads(FIREBASE_CONFIG_DOSYASI.read_text(encoding="utf-8"))
            project_id = project_id or cfg.get("projectId")
            database_id = database_id or cfg.get("firestoreDatabaseId")
        except (OSError, json.JSONDecodeError, ValueError):
            pass

    return project_id, database_id


def _firestore_al():
    global _fs_init_yapildi, _fs_client, _fs_hata
    with _fs_lock:
        if _fs_init_yapildi:
            return _fs_client
        _fs_init_yapildi = True

        project_id, database_id = _firestore_ayarlari()
        if not project_id or not database_id:
            _fs_client = None
            return None

        try:
            from google.cloud import firestore  # lazy import

            _fs_client = firestore.Client(project=project_id, database=database_id)
            _fs_hata = None
            return _fs_client
        except Exception as exc:
            _fs_hata = str(exc)
            _fs_client = None
            return None


def depo_turu() -> str:
    if _firestore_al() is not None:
        return "firestore"
    if sqlite3 is not None:
        return "sqlite"
    return "yok"


def _doc_id_temizle(parca: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", str(parca)).strip("-") or "x"


def _db_baglan():
    if sqlite3 is None:
        raise RuntimeError("sqlite3 kullanılamıyor")
    conn = sqlite3.connect(DOGRULAMA_DB, timeout=10.0)
    conn.execute("PRAGMA journal_mode=WAL")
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
            olcum_sayisi INTEGER DEFAULT 1,
            kesin_gunluk INTEGER DEFAULT 0,
            PRIMARY KEY (konum_id, tarih)
        )
        """
    )
    # Eski SQLite şemalarından güvenli geçiş
    kolonlar = {row[1] for row in conn.execute("PRAGMA table_info(gerceklesenler)").fetchall()}
    if "olcum_sayisi" not in kolonlar:
        conn.execute("ALTER TABLE gerceklesenler ADD COLUMN olcum_sayisi INTEGER DEFAULT 1")
    if "kesin_gunluk" not in kolonlar:
        conn.execute("ALTER TABLE gerceklesenler ADD COLUMN kesin_gunluk INTEGER DEFAULT 0")
    return conn


def _dogrulama_cache_temizle(konum_id: str) -> None:
    with _cache_lock:
        silinecek = [k for k in _dogrulama_cache if k[0] == konum_id]
        for k in silinecek:
            _dogrulama_cache.pop(k, None)


def _vade_belirle(gun_farki: int) -> str:
    if gun_farki <= 2:
        return "kisa"
    if gun_farki <= 4:
        return "orta"
    return "uzun"


def _field_filter(alan: str, op: str, deger):
    try:
        from google.cloud.firestore_v1.base_query import FieldFilter

        return FieldFilter(alan, op, deger)
    except Exception:
        return None


def _fs_konum_sorgula(fs, koleksiyon: str, konum_id: str) -> list[dict]:
    ref = fs.collection(koleksiyon)
    flt = _field_filter("konum_id", "==", konum_id)
    if flt is not None:
        docs = ref.where(filter=flt).stream()
    else:
        docs = ref.where("konum_id", "==", konum_id).stream()
    return [doc.to_dict() or {} for doc in docs]


def gerceklesen_kaydet(konum_id: str, sicaklik: float | None, kaynak: str = "MGM") -> None:
    if sicaklik is None or not konum_id:
        return
    sic = round(float(sicaklik), 1)
    simdi_iso = simdi_tr().isoformat(timespec="seconds")
    bugun = simdi_tr().strftime("%Y-%m-%d")

    fs = _firestore_al()
    if fs is not None:
        try:
            doc_id = f"{_doc_id_temizle(konum_id)}__{bugun}"
            doc_ref = fs.collection("gerceklesenler").document(doc_id)
            snap = doc_ref.get()
            if not snap.exists:
                doc_ref.set({
                    "konum_id": konum_id,
                    "tarih": bugun,
                    "min_sic": sic,
                    "max_sic": sic,
                    "kaynak": kaynak,
                    "olcum_sayisi": 1,
                    "kesin_gunluk": False,
                    "guncellendi": simdi_iso,
                })
            else:
                mevcut = snap.to_dict() or {}
                if mevcut.get("kesin_gunluk"):
                    return
                eski_min = mevcut.get("min_sic")
                eski_max = mevcut.get("max_sic")
                yeni_min = min(float(eski_min), sic) if eski_min is not None else sic
                yeni_max = max(float(eski_max), sic) if eski_max is not None else sic
                olcum_sayisi = int(mevcut.get("olcum_sayisi") or 1) + 1
                doc_ref.set({
                    "konum_id": konum_id,
                    "tarih": bugun,
                    "min_sic": round(yeni_min, 1),
                    "max_sic": round(yeni_max, 1),
                    "kaynak": kaynak,
                    "olcum_sayisi": olcum_sayisi,
                    "kesin_gunluk": False,
                    "guncellendi": simdi_iso,
                })
            _dogrulama_cache_temizle(konum_id)
            return
        except Exception:
            pass

    try:
        with _db_baglan() as conn:
            row = conn.execute(
                "SELECT min_sic, max_sic, olcum_sayisi, kesin_gunluk FROM gerceklesenler WHERE konum_id = ? AND tarih = ?",
                (konum_id, bugun),
            ).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO gerceklesenler (konum_id, tarih, min_sic, max_sic, kaynak, olcum_sayisi, kesin_gunluk)
                    VALUES (?, ?, ?, ?, ?, 1, 0)
                    """,
                    (konum_id, bugun, sic, sic, kaynak),
                )
            elif not row[3]:
                yeni_min = min(float(row[0]), sic) if row[0] is not None else sic
                yeni_max = max(float(row[1]), sic) if row[1] is not None else sic
                olcum_sayisi = int(row[2] or 1) + 1
                conn.execute(
                    """
                    UPDATE gerceklesenler
                    SET min_sic = ?, max_sic = ?, kaynak = ?, olcum_sayisi = ?
                    WHERE konum_id = ? AND tarih = ?
                    """,
                    (round(yeni_min, 1), round(yeni_max, 1), kaynak, olcum_sayisi, konum_id, bugun),
                )
        _dogrulama_cache_temizle(konum_id)
    except (_SQLITE_ERROR, RuntimeError):
        pass


def gecmis_gerceklesen_tamamla(
    konum_id: str,
    tarih: str,
    min_sic: float | None,
    max_sic: float | None,
    kaynak: str = "Open-Meteo Gözlem",
) -> None:
    """Dünün gerçek gün içi min/max sıcaklığını eksik gözlemlerde otomatik tamamlar."""
    if not konum_id or not tarih or min_sic is None or max_sic is None:
        return
    g_min = round(float(min_sic), 1)
    g_max = round(float(max_sic), 1)
    simdi_iso = simdi_tr().isoformat(timespec="seconds")

    fs = _firestore_al()
    if fs is not None:
        try:
            doc_id = f"{_doc_id_temizle(konum_id)}__{tarih}"
            doc_ref = fs.collection("gerceklesenler").document(doc_id)
            snap = doc_ref.get()
            if snap.exists:
                mevcut = snap.to_dict() or {}
                if mevcut.get("kesin_gunluk"):
                    return
                if mevcut.get("kaynak") == "MGM" and int(mevcut.get("olcum_sayisi") or 0) >= 6:
                    return
            doc_ref.set({
                "konum_id": konum_id,
                "tarih": tarih,
                "min_sic": g_min,
                "max_sic": g_max,
                "kaynak": kaynak,
                "olcum_sayisi": 24,
                "kesin_gunluk": True,
                "guncellendi": simdi_iso,
            })
            _dogrulama_cache_temizle(konum_id)
            return
        except Exception:
            pass

    try:
        with _db_baglan() as conn:
            row = conn.execute(
                "SELECT kaynak, olcum_sayisi, kesin_gunluk FROM gerceklesenler WHERE konum_id = ? AND tarih = ?",
                (konum_id, tarih),
            ).fetchone()
            if row is not None:
                if row[2]:
                    return
                if row[0] == "MGM" and int(row[1] or 0) >= 6:
                    return
                conn.execute(
                    """
                    UPDATE gerceklesenler
                    SET min_sic = ?, max_sic = ?, kaynak = ?, olcum_sayisi = 24, kesin_gunluk = 1
                    WHERE konum_id = ? AND tarih = ?
                    """,
                    (g_min, g_max, kaynak, konum_id, tarih),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO gerceklesenler (konum_id, tarih, min_sic, max_sic, kaynak, olcum_sayisi, kesin_gunluk)
                    VALUES (?, ?, ?, ?, ?, 24, 1)
                    """,
                    (konum_id, tarih, g_min, g_max, kaynak),
                )
        _dogrulama_cache_temizle(konum_id)
    except (_SQLITE_ERROR, RuntimeError):
        pass


def tahminleri_kaydet(konum_id: str, coklu_model: dict) -> None:
    tarihler = coklu_model.get("tarihler") or []
    daily = coklu_model.get("daily") or {}
    modeller = coklu_model.get("modeller") or []
    if not konum_id or not tarihler or not daily:
        return

    simdi = simdi_tr()
    bugun_str = simdi.strftime("%Y-%m-%d")
    bugun_dt = datetime.strptime(bugun_str, "%Y-%m-%d")
    simdi_iso = simdi.isoformat(timespec="seconds")

    kayitlar: list[tuple[str, str, str, str, str, float | None, float | None]] = []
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
            kayitlar.append((konum_id, bugun_str, hedef_tarih, vade, m, t_min, t_max))

    if not kayitlar:
        return

    fs = _firestore_al()
    if fs is not None:
        try:
            batch = fs.batch()
            col = fs.collection("tahmin_kayitlari")
            for k_id, t_tarih, h_tarih, vade, m, t_min, t_max in kayitlar:
                doc_id = f"{_doc_id_temizle(k_id)}__{t_tarih}__{h_tarih}__{m}"
                batch.set(col.document(doc_id), {
                    "konum_id": k_id,
                    "tahmin_tarihi": t_tarih,
                    "hedef_tarih": h_tarih,
                    "vade": vade,
                    "model": m,
                    "min_sic": round(t_min, 1) if t_min is not None else None,
                    "max_sic": round(t_max, 1) if t_max is not None else None,
                    "guncellendi": simdi_iso,
                })
            batch.commit()
            return
        except Exception:
            pass

    try:
        with _db_baglan() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO tahmin_kayitlari
                (konum_id, tahmin_tarihi, hedef_tarih, vade, model, min_sic, max_sic)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                kayitlar,
            )
    except (_SQLITE_ERROR, RuntimeError):
        pass


def _tamamlanmis_gerceklesen_mi(g: dict) -> bool:
    if g.get("kesin_gunluk"):
        return True
    if int(g.get("olcum_sayisi") or 0) >= 4:
        return True
    g_min = g.get("min_sic")
    g_max = g.get("max_sic")
    return g_min is not None and g_max is not None and float(g_min) != float(g_max)


def _dogrulama_ozeti_getir(konum_id: str) -> dict:
    """Tek sorgu/geçiş ile hem vade ağırlıklarını hem de model karnesini hesaplar ve önbelleğe alır."""
    bugun_str = simdi_tr().strftime("%Y-%m-%d")
    cache_key = (konum_id, bugun_str)
    simdi_ts = time.time()

    with _cache_lock:
        cached = _dogrulama_cache.get(cache_key)
        if cached and (simdi_ts - cached["zaman"]) < DOGRULAMA_ONBELLEK_SN:
            return cached["veri"]

    gerceklesen_map: dict[str, dict] = {}
    tahmin_listesi: list[dict] = []

    if konum_id:
        fs = _firestore_al()
        if fs is not None:
            try:
                for g in _fs_konum_sorgula(fs, "gerceklesenler", konum_id):
                    tarih = g.get("tarih")
                    if tarih:
                        gerceklesen_map[str(tarih)] = g
                tahmin_listesi = _fs_konum_sorgula(fs, "tahmin_kayitlari", konum_id)
            except Exception:
                gerceklesen_map = {}
                tahmin_listesi = []
        elif DOGRULAMA_DB.exists():
            try:
                with _db_baglan() as conn:
                    for row in conn.execute(
                        "SELECT tarih, min_sic, max_sic, kaynak, olcum_sayisi, kesin_gunluk FROM gerceklesenler WHERE konum_id = ?",
                        (konum_id,),
                    ).fetchall():
                        gerceklesen_map[str(row[0])] = {
                            "tarih": row[0],
                            "min_sic": row[1],
                            "max_sic": row[2],
                            "kaynak": row[3],
                            "olcum_sayisi": row[4] or 1,
                            "kesin_gunluk": bool(row[5]),
                        }
                    for row in conn.execute(
                        "SELECT hedef_tarih, vade, model, min_sic, max_sic FROM tahmin_kayitlari WHERE konum_id = ?",
                        (konum_id,),
                    ).fetchall():
                        tahmin_listesi.append({
                            "hedef_tarih": row[0],
                            "vade": row[1],
                            "model": row[2],
                            "min_sic": row[3],
                            "max_sic": row[4],
                        })
            except (_SQLITE_ERROR, RuntimeError):
                pass

    hatalar: dict[tuple[str, str], list[float]] = {}
    sapmalar: dict[tuple[str, str], list[float]] = {}
    for t in tahmin_listesi:
        hedef = str(t.get("hedef_tarih") or "")
        if not hedef or hedef >= bugun_str:
            continue
        g = gerceklesen_map.get(hedef)
        if not g or not _tamamlanmis_gerceklesen_mi(g):
            continue
        g_min = g.get("min_sic")
        g_max = g.get("max_sic")
        if g_min is None or g_max is None:
            continue
        t_min = t.get("min_sic")
        t_max = t.get("max_sic")
        t_min_val = float(t_min) if t_min is not None else float(g_min)
        t_max_val = float(t_max) if t_max is not None else float(g_max)
        hata = (abs(t_min_val - float(g_min)) + abs(t_max_val - float(g_max))) / 2.0
        sapma = ((t_min_val - float(g_min)) + (t_max_val - float(g_max))) / 2.0
        ham_model = str(t.get("model") or "")
        m_kod = LEGACY_MODEL_HARITASI.get(ham_model, ham_model)
        anahtar = (str(t.get("vade") or "orta"), m_kod)
        hatalar.setdefault(anahtar, []).append(hata)
        sapmalar.setdefault(anahtar, []).append(sapma)

    vadeler_meta = [
        ("kisa", "Kısa Vade (1-2 Gün)"),
        ("orta", "Orta Vade (3-4 Gün)"),
        ("uzun", "Uzun Vade (5-7 Gün)"),
    ]

    vade_agirliklari: dict[str, dict[str, float]] = {}
    bias_duzeltmeler: dict[str, dict[str, float]] = {}
    karne_vadeler: list[dict] = []
    bias_aktif = False

    for vade_kod, vade_ad in vadeler_meta:
        taban = dict(VARSAYILAN_VADE_AGIRLIKLARI[vade_kod])
        vade_bias_map: dict[str, float] = {}
        satirlar = []
        for m_kod, m_ad in MODEL_ETIKETLERI.items():
            liste = hatalar.get((vade_kod, m_kod), [])
            sapma_liste = sapmalar.get((vade_kod, m_kod), [])
            adet = len(liste)
            mae = round(sum(liste) / adet, 2) if adet > 0 else None
            bias_ham = (sum(sapma_liste) / adet) if adet > 0 else None
            bias = round(bias_ham, 2) if bias_ham is not None else None
            bias_duzeltme = 0.0
            if adet >= 3 and mae is not None:
                taban[m_kod] = round(2.5 / (mae + 0.8), 3)
                bias_aktif = True
                if bias_ham is not None:
                    shrink = min(1.0, adet / 7.0)
                    bias_duzeltme = round(max(-3.0, min(3.0, -bias_ham * shrink)), 2)
            vade_bias_map[m_kod] = bias_duzeltme
            satirlar.append((m_kod, m_ad, adet, mae, bias, bias_duzeltme))

        vade_agirliklari[vade_kod] = taban
        bias_duzeltmeler[vade_kod] = vade_bias_map
        toplam_w = sum(taban.values()) or 1.0
        model_satirlari = []
        for m_kod, m_ad, adet, mae, bias, bias_duzeltme in satirlar:
            w = taban.get(m_kod, 1.0)
            model_satirlari.append({
                "model_kod": m_kod,
                "model": m_ad,
                "tur": MODEL_META.get(m_kod, {}).get("tur", "Fiziksel"),
                "adet": adet,
                "mae": mae,
                "bias": bias,
                "bias_duzeltme": bias_duzeltme,
                "agirlik": round(w, 2),
                "pay_yuzde": round((w / toplam_w) * 100),
                "aktif_dinamik": adet >= 3,
            })
        model_satirlari.sort(key=lambda x: x["agirlik"], reverse=True)
        karne_vadeler.append({"kod": vade_kod, "ad": vade_ad, "modeller": model_satirlari})

    ozet = {
        "agirliklar": vade_agirliklari,
        "bias_duzeltmeler": bias_duzeltmeler,
        "karne": {
            "toplam_gerceklesen": len(gerceklesen_map),
            "bias_aktif": bias_aktif,
            "vadeler": karne_vadeler,
        },
    }

    with _cache_lock:
        _dogrulama_cache[cache_key] = {"zaman": simdi_ts, "veri": ozet}
    return ozet


def vade_agirliklarini_getir(konum_id: str, vade: str) -> dict[str, float]:
    ozet = _dogrulama_ozeti_getir(konum_id)
    return dict(ozet["agirliklar"].get(vade, VARSAYILAN_VADE_AGIRLIKLARI["orta"]))


def model_karnesi_getir(konum_id: str) -> dict:
    return _dogrulama_ozeti_getir(konum_id)["karne"]


# --- YARDIMCI METEOROLOJİ FONKSİYONLARI ---

def hissedilen_hesapla(sicaklik: float | None, nem: float | None = None, ruzgar_kmh: float | None = None) -> float | None:
    if sicaklik is None:
        return None
    t = float(sicaklik)
    v = float(ruzgar_kmh) if ruzgar_kmh is not None else 0.0
    rh = float(nem) if nem is not None else 50.0

    if t <= 10.0 and v > 4.8:
        wc = 13.12 + 0.6215 * t - 11.37 * (v ** 0.16) + 0.3965 * t * (v ** 0.16)
        return round(wc, 1) + 0.0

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
        return round(hi, 1) + 0.0

    e = (rh / 100.0) * 6.105 * math.exp((17.27 * t) / (237.7 + t))
    ws = v / 3.6
    at = t + 0.33 * e - 0.70 * ws - 4.00
    return round(at, 1) + 0.0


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
            "lat": v["lat"],
            "lon": v["lon"],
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
    elif ulke and ulke.lower() not in ("türkiye", "turkey", "türkei"):
        gorunen_ad = f"{ad}, {ulke}"
    else:
        gorunen_ad = ad

    anahtar = gorunen_ad.lower()
    if anahtar in gorulen_adlar:
        return
    gorulen_adlar.add(anahtar)

    if ulke.lower() in ("turkey", "türkei"):
        ulke = "Türkiye"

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


def _geo_open_meteo(ana_terim: str, bolge_filtresi: str) -> list[dict]:
    sonuclar: list[dict] = []
    for deneme in [ana_terim, bolge_filtresi]:
        if not deneme or len(deneme) < 2:
            continue
        try:
            r = _http_get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": deneme, "count": 10, "language": "tr", "format": "json"},
                headers=HEADERS,
                timeout=6,
            )
            r.raise_for_status()
            for item in r.json().get("results") or []:
                sonuclar.append({
                    "ad": item.get("name") or "",
                    "il": item.get("admin1") or "",
                    "ulke": item.get("country") or "",
                    "lat": float(item["latitude"]),
                    "lon": float(item["longitude"]),
                    "ulke_kodu": item.get("country_code") or "",
                    "bonus": 4,
                })
        except (requests.RequestException, KeyError, TypeError, ValueError):
            pass
    return sonuclar


def _geo_nominatim(birlesik_sorgu: str) -> list[dict]:
    sonuclar: list[dict] = []
    try:
        r = _http_get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": birlesik_sorgu,
                "format": "json",
                "addressdetails": 1,
                "countrycodes": "tr",
                "limit": 8,
            },
            headers=HEADERS,
            timeout=6,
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
            sonuclar.append({
                "ad": ad,
                "il": il,
                "ulke": addr.get("country") or "Türkiye",
                "lat": float(item["lat"]),
                "lon": float(item["lon"]),
                "ulke_kodu": addr.get("country_code") or "TR",
                "bonus": 3,
            })
    except (requests.RequestException, KeyError, TypeError, ValueError):
        pass
    return sonuclar


def _geo_photon(birlesik_sorgu: str) -> list[dict]:
    sonuclar: list[dict] = []
    try:
        r = _http_get(
            "https://photon.komoot.io/api/",
            params={"q": birlesik_sorgu, "limit": 8, "lang": "en"},
            headers=HEADERS,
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
            ulke_kodu = "TR" if ulke.lower() in ("turkey", "türkiye", "türkei") else ""
            sonuclar.append({
                "ad": ad,
                "il": il,
                "ulke": ulke,
                "lat": float(coords[1]),
                "lon": float(coords[0]),
                "ulke_kodu": ulke_kodu,
                "bonus": 1,
            })
    except (requests.RequestException, KeyError, TypeError, ValueError):
        pass
    return sonuclar


def yer_onerileri_getir(yer_adi: str, limit: int = 6) -> list[dict]:
    ham = yer_adi.strip()
    if len(ham) < 2:
        return []

    cache_key = f"{_slug_yap(ham)}:{limit}"
    simdi_ts = time.time()
    with _cache_lock:
        cached = _yer_oneri_cache.get(cache_key)
        if cached and (simdi_ts - cached["zaman"]) < YER_ONERI_ONBELLEK_SN:
            return [dict(item) for item in cached["veri"]]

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

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_om = pool.submit(_geo_open_meteo, ana_terim, bolge_filtresi)
        f_nom = pool.submit(_geo_nominatim, birlesik_sorgu)
        f_pho = pool.submit(_geo_photon, birlesik_sorgu)

        for ham_liste in (f_om.result(), f_nom.result(), f_pho.result()):
            for item in ham_liste:
                _aday_ekle(
                    adaylar,
                    gorulen_adlar,
                    ad=item["ad"],
                    il=item["il"],
                    ulke=item["ulke"],
                    lat=item["lat"],
                    lon=item["lon"],
                    ulke_kodu=item["ulke_kodu"],
                    filtre_slug=filtre_slug,
                    kaynak_bonusu=item["bonus"],
                )

    adaylar.sort(key=lambda x: x["_puan"], reverse=True)
    for a in adaylar:
        a.pop("_puan", None)
    sonuc = adaylar[:limit]

    with _cache_lock:
        _yer_oneri_cache[cache_key] = {"zaman": simdi_ts, "veri": sonuc}
    return [dict(item) for item in sonuc]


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
    with _cache_lock:
        _onbellek.pop(konum_id, None)
    return f"'{silinen_ad}' listeden kaldırıldı."


def varsayilanlari_yukle() -> str:
    depo = _depo_oku()
    depo["silinenler"] = []
    _depo_yaz(depo)
    return "Varsayılan şehirler geri yüklendi."


# --- VERİ KAYNAKLARI ---

def _model_degeri(data: dict, alan: str, model: str, idx: int) -> float | None:
    dizi = data.get(f"{alan}_{model}") or []
    if idx < len(dizi) and dizi[idx] is not None:
        return float(dizi[idx])
    return None


def _yakin_non_null_indeks(hourly: dict, alan: str, model: str, merkez_idx: int, maks_sapma: int = 2) -> int | None:
    dizi = hourly.get(f"{alan}_{model}") or []
    if 0 <= merkez_idx < len(dizi) and dizi[merkez_idx] is not None:
        return merkez_idx
    for delta in range(1, maks_sapma + 1):
        for aday in (merkez_idx - delta, merkez_idx + delta):
            if 0 <= aday < len(dizi) and dizi[aday] is not None:
                return aday
    return None


def _persentil(degerler: list[float], p: float) -> float | None:
    if not degerler:
        return None
    sirali = sorted(float(x) for x in degerler)
    if len(sirali) == 1:
        return round(sirali[0], 1)
    konum = (max(0.0, min(100.0, float(p))) / 100.0) * (len(sirali) - 1)
    alt = int(math.floor(konum))
    ust = min(len(sirali) - 1, alt + 1)
    oran = konum - alt
    deger = sirali[alt] + (sirali[ust] - sirali[alt]) * oran
    return round(deger, 1)


def _ruzgar_yon_etiketi(derece: float | None) -> str | None:
    if derece is None:
        return None
    try:
        aci = float(derece) % 360.0
    except (TypeError, ValueError):
        return None
    idx = int((aci + 11.25) // 22.5) % 16
    return PUSULA_YONLERI[idx]


def _anlik_detay_hesapla(kaynaklar: list[dict], saatlik: list[dict]) -> dict:
    uygun = [v for v in kaynaklar if not v.get("aykiri")] or kaynaklar
    sum_sin = 0.0
    sum_cos = 0.0
    yon_aday: list[tuple[float, float]] = []
    for v in uygun:
        yon = v.get("ruzgar_yon_derece")
        if yon is None:
            continue
        try:
            rad = math.radians(float(yon))
            w = KAYNAK_AGIRLIKLARI.get(v.get("kaynak", ""), 1.0)
            sum_sin += math.sin(rad) * w
            sum_cos += math.cos(rad) * w
            yon_aday.append((w, float(yon)))
        except (TypeError, ValueError):
            continue

    ruzgar_yon_derece: int | None = None
    if yon_aday:
        if math.hypot(sum_sin, sum_cos) >= 1e-6:
            ruzgar_yon_derece = int(round(math.degrees(math.atan2(sum_sin, sum_cos)) % 360.0)) % 360
        else:
            yon_aday.sort(key=lambda item: item[0], reverse=True)
            ruzgar_yon_derece = int(round(yon_aday[0][1] % 360.0)) % 360

    basinc_degisim_6s: float | None = None
    basinc_egilim = "Sabit"
    if len(saatlik) >= 7:
        p0 = saatlik[0].get("basinc_hpa")
        p6 = saatlik[6].get("basinc_hpa")
        if p0 is not None and p6 is not None:
            basinc_degisim_6s = round(float(p6) - float(p0), 1)
            if basinc_degisim_6s >= 1.0:
                basinc_egilim = "Yükseliyor"
            elif basinc_degisim_6s <= -1.0:
                basinc_egilim = "Düşüyor"

    return {
        "nem": agirlikli_ortalama(kaynaklar, "nem"),
        "ciy_noktasi": agirlikli_ortalama(kaynaklar, "ciy_noktasi"),
        "basinc_hpa": agirlikli_ortalama(kaynaklar, "basinc_hpa"),
        "basinc_degisim_6s": basinc_degisim_6s,
        "basinc_egilim": basinc_egilim,
        "ruzgar_kmh": agirlikli_ortalama(kaynaklar, "ruzgar_kmh"),
        "ruzgar_hamle_kmh": agirlikli_ortalama(kaynaklar, "ruzgar_hamle_kmh"),
        "ruzgar_yon_derece": ruzgar_yon_derece,
        "ruzgar_yon_etiket": _ruzgar_yon_etiketi(ruzgar_yon_derece),
        "yagis_mm": agirlikli_ortalama(kaynaklar, "yagis_mm"),
    }


def _open_meteo_coklu_model_cek(lat: float, lon: float) -> tuple[list[dict], dict, int | None]:
    """Tek HTTP isteğinde 7 bağımsız model için anlık saat verisi, 7 günlük tahmin ve rakım çeker."""
    bos_cm = {"tarihler": [], "daily": {}, "modeller": list(MODEL_LISTESI)}
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": (
            "temperature_2m,apparent_temperature,relative_humidity_2m,dew_point_2m,"
            "precipitation,snowfall,weather_code,surface_pressure,"
            "wind_speed_10m,wind_direction_10m,wind_gusts_10m"
        ),
        "daily": (
            "temperature_2m_min,temperature_2m_max,precipitation_sum,snowfall_sum,"
            "wind_speed_10m_max,wind_gusts_10m_max,weather_code,precipitation_probability_max"
        ),
        "models": ",".join(MODEL_LISTESI),
        "timezone": "auto",
        "forecast_days": 7,
    }
    try:
        r = _http_get(url, params=params, headers=HEADERS, timeout=8)
        r.raise_for_status()
        payload = r.json()
        elev_raw = payload.get("elevation")
        rakim_m = int(round(float(elev_raw))) if elev_raw is not None else None
        tz = _guvenli_tz(payload.get("timezone"))
        hourly = payload.get("hourly") or {}
        daily = payload.get("daily") or {}
        h_zamanlar = hourly.get("time") or []
        d_tarihler = daily.get("time") or []

        simdi_str = datetime.now(tz).strftime("%Y-%m-%dT%H:00")
        merkez_idx = next((i for i, z in enumerate(h_zamanlar) if z >= simdi_str), 0)
        if merkez_idx > 0 and merkez_idx < len(h_zamanlar) and h_zamanlar[merkez_idx] > simdi_str:
            merkez_idx -= 1

        anlik_kaynaklar: list[dict] = []
        for m in MODEL_LISTESI:
            meta = MODEL_META[m]
            etiket = meta["etiket"]
            idx = _yakin_non_null_indeks(hourly, "temperature_2m", m, merkez_idx, maks_sapma=2)
            if idx is None:
                continue
            sicaklik = _model_degeri(hourly, "temperature_2m", m, idx)
            if sicaklik is None:
                continue
            kod_raw = _model_degeri(hourly, "weather_code", m, idx)
            kod = int(kod_raw) if kod_raw is not None else None
            durum_bilgi = hava_kodu_coz(kod)
            nem = _model_degeri(hourly, "relative_humidity_2m", m, idx)
            ruzgar = _model_degeri(hourly, "wind_speed_10m", m, idx)
            hissedilen = _model_degeri(hourly, "apparent_temperature", m, idx)
            if hissedilen is None:
                hissedilen = hissedilen_hesapla(sicaklik, nem, ruzgar)

            anlik_kaynaklar.append({
                "kod": m,
                "kaynak": etiket,
                "kisa": meta["kisa"],
                "tur": meta["tur"],
                "cozunurluk": meta["cozunurluk"],
                "aile": meta["aile"],
                "sicaklik": round(sicaklik, 1) + 0.0,
                "hissedilen": (round(hissedilen, 1) + 0.0) if hissedilen is not None else None,
                "nem": round(nem, 1) if nem is not None else None,
                "ciy_noktasi": (round(_model_degeri(hourly, "dew_point_2m", m, idx), 1) + 0.0) if _model_degeri(hourly, "dew_point_2m", m, idx) is not None else None,
                "basinc_hpa": round(_model_degeri(hourly, "surface_pressure", m, idx), 1) if _model_degeri(hourly, "surface_pressure", m, idx) is not None else None,
                "yagis_mm": round(_model_degeri(hourly, "precipitation", m, idx) or 0.0, 1) + 0.0,
                "kar_cm": round(_model_degeri(hourly, "snowfall", m, idx) or 0.0, 1) + 0.0,
                "ruzgar_kmh": round(ruzgar, 1) if ruzgar is not None else None,
                "ruzgar_hamle_kmh": _model_degeri(hourly, "wind_gusts_10m", m, idx),
                "ruzgar_yon_derece": _model_degeri(hourly, "wind_direction_10m", m, idx),
                "hava_kodu": kod,
                "ikon": durum_bilgi["ikon"],
                "durum": durum_bilgi["durum"],
            })

        return anlik_kaynaklar, {"tarihler": d_tarihler, "daily": daily, "modeller": list(MODEL_LISTESI)}, rakim_m
    except (requests.RequestException, ValueError, TypeError):
        return [], bos_cm, None


def _kar_seviyesi_sinifla(kar_siniri_m: int | None, rakim_m: int | None) -> tuple[str, str]:
    if kar_siniri_m is None:
        return "Veri Yok", "bilinmiyor"
    ref = rakim_m if rakim_m is not None else 0
    if kar_siniri_m <= ref + 100:
        return "Kar Seviyesi", "kar"
    if kar_siniri_m <= ref + 400:
        return "Karla Karışık Riski", "kky"
    return "Yağmur (Yükseklerde Kar)", "yagmur"


def _hava_kutlesi_sinifla(t850_c: float | None) -> tuple[str, str]:
    if t850_c is None:
        return "Veri Yok", "Üst atmosfer 850 hPa verisi alınamadı."
    if t850_c <= -6.0:
        return "Kutup / Çok Soğuk", "850 hPa kuvvetli kutup kökenli soğuk; kıyılara kadar kar ve sert don riski yüksek."
    if t850_c <= -2.0:
        return "Soğuk", "850 hPa soğuk hava kütlesi etkili; yağış halinde yükseklerde kar, alçaklarda KKY ihtimali."
    if t850_c <= 2.0:
        return "Serin", "850 hPa serin karakterli; kar sınırı genelde orta-yüksek rakımlarda seyreder."
    if t850_c <= 10.0:
        return "Ilıman", "850 hPa ılıman hava kütlesi hakim; yağışlar çoğunlukla yağmur şeklinde beklenir."
    return "Sıcak", "850 hPa sıcak hava kütlesi etkili; mevsim normalleri üzerinde sıcaklıklar görülebilir."


def _open_meteo_ust_hava_cek(lat: float, lon: float) -> dict | None:
    """850/500 hPa ve donma seviyesini 3 modelden (ECMWF, ICON, GFS) 3 günlük olarak çeker."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_850hPa,geopotential_height_500hPa,temperature_500hPa,freezing_level_height",
        "models": ",".join(UST_HAVA_MODELLERI),
        "forecast_days": 3,
        "timezone": "auto",
    }
    try:
        r = _http_get(url, params=params, headers=HEADERS, timeout=8)
        r.raise_for_status()
        payload = r.json()
        elev_raw = payload.get("elevation")
        rakim_m = int(round(float(elev_raw))) if elev_raw is not None else None
        tz = _guvenli_tz(payload.get("timezone"))
        hourly = payload.get("hourly") or {}
        zamanlar = hourly.get("time") or []
        if not zamanlar:
            return None

        simdi_str = datetime.now(tz).strftime("%Y-%m-%dT%H:00")
        merkez_idx = next((i for i, z in enumerate(zamanlar) if z >= simdi_str), 0)
        if merkez_idx > 0 and merkez_idx < len(zamanlar) and zamanlar[merkez_idx] > simdi_str:
            merkez_idx -= 1

        def _medyan(alan: str, idx: int) -> float | None:
            degerler = []
            for m in UST_HAVA_MODELLERI:
                v = _model_degeri(hourly, alan, m, idx)
                if v is not None:
                    degerler.append(v)
            if not degerler:
                return None
            return float(statistics.median(degerler))

        t850_now = _medyan("temperature_850hPa", merkez_idx)
        z500_now = _medyan("geopotential_height_500hPa", merkez_idx)
        t500_now = _medyan("temperature_500hPa", merkez_idx)
        donma_now = _medyan("freezing_level_height", merkez_idx)

        adimlar: list[dict] = []
        for offset in range(0, 48, 3):
            idx = merkez_idx + offset
            if idx >= len(zamanlar):
                break
            z_str = zamanlar[idx]
            tarih_parca, saat_parca = z_str.split("T")
            saat_str = saat_parca[:5]
            gun_adi, _ = _tarih_etiketle(tarih_parca)
            t850 = _medyan("temperature_850hPa", idx)
            z500 = _medyan("geopotential_height_500hPa", idx)
            donma = _medyan("freezing_level_height", idx)
            donma_m = int(round(donma)) if donma is not None else None
            kar_siniri_m = max(0, int(round(donma - 300.0))) if donma is not None else None
            adimlar.append({
                "saat_ofset": offset,
                "etiket": "Şimdi" if offset == 0 else f"{gun_adi} {saat_str}",
                "tarih": tarih_parca,
                "saat": saat_str,
                "donma_m": donma_m,
                "kar_siniri_m": kar_siniri_m,
                "t850_c": round(t850, 1) if t850 is not None else None,
                "z500_dam": round(z500 / 10.0, 1) if z500 is not None else None,
            })

        return {
            "rakim_m": rakim_m,
            "anlik_850hpa_c": round(t850_now, 1) if t850_now is not None else None,
            "anlik_500hpa_dam": round(z500_now / 10.0, 1) if z500_now is not None else None,
            "anlik_500hpa_c": round(t500_now, 1) if t500_now is not None else None,
            "anlik_donma_m": int(round(donma_now)) if donma_now is not None else None,
            "adimlar": adimlar,
        }
    except (requests.RequestException, ValueError, TypeError):
        return None


def _derin_analiz_olustur(ust_hava: dict | None, rakim_m: int | None) -> dict:
    uh = ust_hava or {}
    rakim = rakim_m if rakim_m is not None else uh.get("rakim_m")
    t850 = uh.get("anlik_850hpa_c")
    z500 = uh.get("anlik_500hpa_dam")
    t500 = uh.get("anlik_500hpa_c")
    donma_m = uh.get("anlik_donma_m")
    kar_siniri_m = max(0, int(round(donma_m - 300))) if donma_m is not None else None

    kutle_etiket, kutle_not = _hava_kutlesi_sinifla(t850)
    kar_etiket, kar_seviye = _kar_seviyesi_sinifla(kar_siniri_m, rakim)

    kar_siniri_48s: list[dict] = []
    for adim in (uh.get("adimlar") or []):
        durum, seviye = _kar_seviyesi_sinifla(adim.get("kar_siniri_m"), rakim)
        kar_siniri_48s.append({
            "saat_ofset": adim["saat_ofset"],
            "etiket": adim["etiket"],
            "tarih": adim["tarih"],
            "saat": adim["saat"],
            "donma_m": adim["donma_m"],
            "kar_siniri_m": adim["kar_siniri_m"],
            "t850_c": adim["t850_c"],
            "z500_dam": adim["z500_dam"],
            "durum": durum,
            "seviye": seviye,
        })

    sinir_aday = [a["kar_siniri_m"] for a in kar_siniri_48s if a.get("kar_siniri_m") is not None]
    min_kar_siniri_48s_m = min(sinir_aday) if sinir_aday else None

    return {
        "rakim_m": rakim,
        "anlik_850hpa_c": t850,
        "anlik_500hpa_dam": z500,
        "anlik_500hpa_c": t500,
        "hava_kutlesi_etiket": kutle_etiket,
        "hava_kutlesi_not": kutle_not,
        "anlik_donma_m": donma_m,
        "anlik_kar_siniri_m": kar_siniri_m,
        "kar_durumu_etiket": kar_etiket,
        "kar_durumu_seviye": kar_seviye,
        "min_kar_siniri_48s_m": min_kar_siniri_48s_m,
        "kar_siniri_48s": kar_siniri_48s,
    }


def _bos_ensemble_ozet() -> dict:
    return {
        "aktif": False,
        "toplam_senaryo": 0,
        "aileler": [],
        "gunler": [],
    }


def _open_meteo_ensemble_cek(lat: float, lon: float) -> dict:
    """5 topluluk ailesinden (194 üye) 7 günlük olasılıksal dağılımı tek istekte çeker."""
    url = "https://ensemble-api.open-meteo.com/v1/ensemble"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum",
        "models": ",".join(ENSEMBLE_MODELLERI),
        "forecast_days": 7,
        "timezone": "auto",
    }
    try:
        r = _http_get(url, params=params, headers=HEADERS, timeout=10)
        r.raise_for_status()
        payload = r.json()
        daily = payload.get("daily") or {}
        tarihler = daily.get("time") or []
        if not tarihler:
            return _bos_ensemble_ozet()

        def _aile_anahtarlari(alan: str, sfx: str) -> list[str]:
            tam = f"{alan}_{sfx}"
            on_ek = f"{alan}_"
            son_ek = f"_{sfx}"
            return [k for k in daily.keys() if k == tam or (k.startswith(on_ek) and k.endswith(son_ek))]

        tum_anahtarlar = {
            "temperature_2m_max": [],
            "temperature_2m_min": [],
            "precipitation_sum": [],
            "snowfall_sum": [],
        }
        aileler: list[dict] = []
        for sfx, aile_ad in ENSEMBLE_AILE_META.items():
            max_k = _aile_anahtarlari("temperature_2m_max", sfx)
            min_k = _aile_anahtarlari("temperature_2m_min", sfx)
            yag_k = _aile_anahtarlari("precipitation_sum", sfx)
            kar_k = _aile_anahtarlari("snowfall_sum", sfx)
            uye_sayisi = max(len(max_k), len(min_k))
            if uye_sayisi > 0:
                aileler.append({"ad": aile_ad, "uye": uye_sayisi})
            tum_anahtarlar["temperature_2m_max"].extend(max_k)
            tum_anahtarlar["temperature_2m_min"].extend(min_k)
            tum_anahtarlar["precipitation_sum"].extend(yag_k)
            tum_anahtarlar["snowfall_sum"].extend(kar_k)

        toplam_senaryo = sum(a["uye"] for a in aileler)
        if toplam_senaryo <= 0:
            return _bos_ensemble_ozet()

        gunler: list[dict] = []
        for idx, tarih in enumerate(tarihler):
            gun_adi, kisa_tarih = _tarih_etiketle(tarih)
            etiket = "Bugün" if idx == 0 else ("Yarın" if idx == 1 else gun_adi)

            def _gun_degerleri(alan: str) -> list[float]:
                vals: list[float] = []
                for k in tum_anahtarlar[alan]:
                    dizi = daily.get(k) or []
                    if idx < len(dizi) and dizi[idx] is not None:
                        vals.append(float(dizi[idx]))
                return vals

            max_vals = _gun_degerleri("temperature_2m_max")
            min_vals = _gun_degerleri("temperature_2m_min")
            yag_vals = _gun_degerleri("precipitation_sum")
            kar_vals = _gun_degerleri("snowfall_sum")

            uye_gun = max(len(max_vals), len(min_vals), len(yag_vals))
            if uye_gun <= 0:
                continue

            gunler.append({
                "tarih": tarih,
                "gun_adi": etiket,
                "kisa_tarih": kisa_tarih,
                "uye_sayisi": uye_gun,
                "max_ort": round(sum(max_vals) / len(max_vals), 1) if max_vals else None,
                "max_p10": _persentil(max_vals, 10),
                "max_p90": _persentil(max_vals, 90),
                "min_ort": round(sum(min_vals) / len(min_vals), 1) if min_vals else None,
                "min_p10": _persentil(min_vals, 10),
                "min_p90": _persentil(min_vals, 90),
                "yagis_yuzde": round(sum(1 for v in yag_vals if v >= 0.5) / len(yag_vals) * 100) if yag_vals else 0,
                "yagis_medyan": round(float(statistics.median(yag_vals)), 1) if yag_vals else 0.0,
                "yagis_p90": _persentil(yag_vals, 90) if yag_vals else 0.0,
                "don_yuzde": round(sum(1 for v in min_vals if v <= 0.0) / len(min_vals) * 100) if min_vals else 0,
                "kar_yuzde": round(sum(1 for v in kar_vals if v > 0.1) / len(kar_vals) * 100) if kar_vals else 0,
            })

        return {
            "aktif": bool(gunler and toplam_senaryo > 0),
            "toplam_senaryo": toplam_senaryo,
            "aileler": aileler,
            "gunler": gunler,
        }
    except (requests.RequestException, ValueError, TypeError):
        return _bos_ensemble_ozet()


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
        r = _http_get(url, params=params, headers=HEADERS, timeout=6)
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


MET_NO_SEMBOL_HARITASI: dict[str, tuple[str, str]] = {
    "clearsky": ("☀️", "Hava Açık"),
    "fair": ("🌤️", "Az Bulutlu"),
    "partlycloudy": ("⛅", "Parçalı Bulutlu"),
    "cloudy": ("☁️", "Çok Bulutlu"),
    "fog": ("🌫️", "Sisli"),
    "lightrainshowers": ("🌦️", "Hafif Sağanak Yağışlı"),
    "rainshowers": ("🌧️", "Sağanak Yağışlı"),
    "heavyrainshowers": ("⛈️", "Kuvvetli Sağanak"),
    "lightrainshowersandthunder": ("⛈️", "Gökgürültülü Hafif Sağanak"),
    "rainshowersandthunder": ("⚡", "Gökgürültülü Sağanak"),
    "heavyrainshowersandthunder": ("⚡", "Kuvvetli Gökgürültülü Sağanak"),
    "lightsleetshowers": ("🌨️", "Hafif Karla Karışık"),
    "sleetshowers": ("🌨️", "Karla Karışık Yağmur"),
    "heavysleetshowers": ("🌨️", "Kuvvetli Karla Karışık"),
    "lightsnowshowers": ("🌨️", "Hafif Kar Sağanağı"),
    "snowshowers": ("🌨️", "Kar Sağanağı"),
    "heavysnowshowers": ("❄️", "Yoğun Kar Sağanağı"),
    "lightrain": ("🌦️", "Hafif Yağmurlu"),
    "rain": ("🌧️", "Yağmurlu"),
    "heavyrain": ("⛈️", "Kuvvetli Yağmurlu"),
    "lightrainandthunder": ("⛈️", "Gökgürültülü Hafif Yağmur"),
    "rainandthunder": ("⚡", "Gökgürültülü Yağmur"),
    "heavyrainandthunder": ("⚡", "Kuvvetli Gökgürültülü Yağmur"),
    "lightsleet": ("🌨️", "Hafif Karla Karışık"),
    "sleet": ("🌨️", "Karla Karışık Yağmur"),
    "heavysleet": ("🌨️", "Kuvvetli Karla Karışık"),
    "lightsnow": ("❄️", "Hafif Kar Yağışlı"),
    "snow": ("❄️", "Kar Yağışlı"),
    "heavysnow": ("❄️", "Yoğun Kar Yağışlı"),
    "lightsleetshowersandthunder": ("⚡", "Gökgürültülü Karla Karışık"),
    "sleetshowersandthunder": ("⚡", "Gökgürültülü Karla Karışık"),
    "heavysleetshowersandthunder": ("⚡", "Gökgürültülü Karla Karışık"),
    "lightsnowshowersandthunder": ("⚡", "Gökgürültülü Kar"),
    "snowshowersandthunder": ("⚡", "Gökgürültülü Kar"),
    "heavysnowshowersandthunder": ("⚡", "Gökgürültülü Kar"),
    "lightsleetandthunder": ("⚡", "Gökgürültülü Karla Karışık"),
    "sleetandthunder": ("⚡", "Gökgürültülü Karla Karışık"),
    "heavysleetandthunder": ("⚡", "Gökgürültülü Karla Karışık"),
    "lightsnowandthunder": ("⚡", "Gökgürültülü Kar"),
    "snowandthunder": ("⚡", "Gökgürültülü Kar"),
    "heavysnowandthunder": ("⚡", "Gökgürültülü Kar"),
}


def _met_no_sembol_coz(symbol_code: str | None) -> tuple[str, str]:
    if not symbol_code:
        return "🌐", "-"
    temel = re.sub(r"_(day|night|polartwilight)$", "", symbol_code.strip().lower())
    return MET_NO_SEMBOL_HARITASI.get(temel, ("🌐", temel or "-"))


def met_no_cek(lat: float, lon: float) -> dict | None:
    url = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
    params = {"lat": round(lat, 4), "lon": round(lon, 4)}
    try:
        r = _http_get(url, params=params, headers=HEADERS, timeout=6)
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
        data = en_yakin.get("data", {})
        details = data.get("instant", {}).get("details", {})
        next_1h = data.get("next_1_hours", {})
        next_6h = data.get("next_6_hours", {})
        next_details = next_1h.get("details") or next_6h.get("details") or {}
        symbol_code = (
            (next_1h.get("summary") or {}).get("symbol_code")
            or (next_6h.get("summary") or {}).get("symbol_code")
        )
        ikon, durum = _met_no_sembol_coz(symbol_code)

        ruzgar_ms = details.get("wind_speed")
        sicaklik = details.get("air_temperature")
        nem = details.get("relative_humidity")
        ruzgar_kmh = round(ruzgar_ms * 3.6, 1) if ruzgar_ms is not None else None

        return {
            "kaynak": "MET Norway",
            "sicaklik": round(float(sicaklik), 1) if sicaklik is not None else None,
            "hissedilen": hissedilen_hesapla(sicaklik, nem, ruzgar_kmh),
            "nem": nem,
            "ciy_noktasi": None,
            "basinc_hpa": details.get("air_pressure_at_sea_level"),
            "yagis_mm": next_details.get("precipitation_amount", 0.0),
            "kar_cm": 0.0,
            "ruzgar_kmh": ruzgar_kmh,
            "ruzgar_hamle_kmh": None,
            "ruzgar_yon_derece": details.get("wind_from_direction"),
            "hava_kodu": None,
            "ikon": ikon,
            "durum": durum,
        }
    except (requests.RequestException, ValueError, TypeError):
        return None


MGM_HADISE_HARITASI: dict[str, tuple[str, str]] = {
    "A": ("☀️", "Açık"),
    "AB": ("🌤️", "Az Bulutlu"),
    "PB": ("⛅", "Parçalı Bulutlu"),
    "CB": ("☁️", "Çok Bulutlu"),
    "HY": ("🌦️", "Hafif Yağmurlu"),
    "Y": ("🌧️", "Yağmurlu"),
    "KY": ("⛈️", "Kuvvetli Yağmurlu"),
    "SY": ("🌧️", "Sağanak Yağışlı"),
    "HSY": ("🌦️", "Hafif Sağanak Yağışlı"),
    "KSY": ("⛈️", "Kuvvetli Sağanak Yağışlı"),
    "MSY": ("🌦️", "Mevzi Sağanak Yağışlı"),
    "GSY": ("⛈️", "Gökgürültülü Sağanak"),
    "KGY": ("⚡", "Kuvvetli Gökgürültülü Sağanak"),
    "K": ("❄️", "Kar Yağışlı"),
    "HKY": ("🌨️", "Hafif Kar Yağışlı"),
    "YKY": ("❄️", "Yoğun Kar Yağışlı"),
    "KKY": ("🌨️", "Karla Karışık Yağmur"),
    "DY": ("🧊", "Dolu"),
    "SIS": ("🌫️", "Sisli"),
    "PUS": ("🌫️", "Puslu"),
    "DMN": ("🌫️", "Dumanlı"),
    "R": ("💨", "Rüzgarlı"),
    "SCK": ("🔥", "Sıcak"),
    "SGK": ("🥶", "Soğuk"),
}


def _mgm_deger(val) -> float | None:
    if val is None:
        return None
    try:
        sayi = float(val)
        return None if sayi <= -999 else sayi
    except (TypeError, ValueError):
        return None


def _turkiye_icinde_mi(lat: float, lon: float) -> bool:
    return 35.5 <= lat <= 42.5 and 25.5 <= lon <= 45.0


def _mgm_merkez_id_getir(il: str, ilce: str) -> int | str | None:
    cache_key = _slug_yap(f"{il}|{ilce}")
    simdi_ts = time.time()
    with _cache_lock:
        cached = _mgm_merkez_cache.get(cache_key)
        if cached and (simdi_ts - cached["zaman"]) < MGM_MERKEZ_ONBELLEK_SN:
            return cached["merkez_id"]

    r_merkez = _http_get(
        "https://servis.mgm.gov.tr/web/merkezler",
        params={"il": il},
        headers=MGM_HEADERS,
        timeout=5,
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
    if merkez_id:
        with _cache_lock:
            _mgm_merkez_cache[cache_key] = {"zaman": simdi_ts, "merkez_id": merkez_id}
    return merkez_id


def mgm_cek(konum_adi: str) -> dict | None:
    parcalar = [p.strip() for p in konum_adi.split(",") if p.strip()]
    if not parcalar:
        return None

    if len(parcalar) >= 2:
        ilce, il = parcalar[0], parcalar[1]
    else:
        il, ilce = parcalar[0], ""

    try:
        merkez_id = _mgm_merkez_id_getir(il, ilce)
        if not merkez_id:
            return None

        r_son = _http_get(
            "https://servis.mgm.gov.tr/web/sondurumlar",
            params={"merkezid": merkez_id},
            headers=MGM_HEADERS,
            timeout=5,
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
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def _tarih_etiketle(iso_tarih: str) -> tuple[str, str]:
    dt = datetime.strptime(iso_tarih, "%Y-%m-%d")
    gun_adi = GUN_ISIMLERI[dt.weekday()]
    kisa_tarih = f"{dt.day:02d} {AY_ISIMLERI[dt.month]}"
    return gun_adi, kisa_tarih


def _bos_ozet() -> dict:
    return {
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


def _ozet_cikar(dilim: list[dict]) -> dict:
    if not dilim:
        return _bos_ozet()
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


def _open_meteo_saatlik_15gun_cek(
    lat: float,
    lon: float,
    saat_sayisi: int = 24,
) -> tuple[list[dict], dict | None, dict, dict, dict | None]:
    """Tek HTTP isteğinde 24 saatlik tahmin, 15 günlük özet ve dünün gerçek min/max gözlemini döndürür."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": (
            "temperature_2m,apparent_temperature,dew_point_2m,"
            "precipitation_probability,precipitation,snowfall,weather_code,"
            "surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m,"
            "soil_temperature_0cm,soil_temperature_6cm,"
            "soil_moisture_0_to_1cm,soil_moisture_3_to_9cm,uv_index"
        ),
        "daily": (
            "weather_code,temperature_2m_max,temperature_2m_min,"
            "apparent_temperature_max,apparent_temperature_min,"
            "precipitation_sum,snowfall_sum,precipitation_probability_max,"
            "wind_speed_10m_max,wind_gusts_10m_max,"
            "uv_index_max,et0_fao_evapotranspiration"
        ),
        "timezone": "auto",
        "past_days": 1,
        "forecast_days": 15,
    }
    try:
        r = _http_get(url, params=params, headers=HEADERS, timeout=7)
        r.raise_for_status()
        payload = r.json()
        tz = _guvenli_tz(payload.get("timezone"))
        simdi_dt = datetime.now(tz)
        bugun_str = simdi_dt.strftime("%Y-%m-%d")
        simdi_saat_str = simdi_dt.strftime("%Y-%m-%dT%H:00")

        # Saatlik veri
        hourly = payload.get("hourly") or {}
        zamanlar = hourly.get("time") or []
        sicakliklar = hourly.get("temperature_2m") or []
        hissedilenler = hourly.get("apparent_temperature") or []
        ciyler = hourly.get("dew_point_2m") or []
        yagis_ihtimalleri = hourly.get("precipitation_probability") or []
        yagislar = hourly.get("precipitation") or []
        karlar = hourly.get("snowfall") or []
        kodlar = hourly.get("weather_code") or []
        basinclar = hourly.get("surface_pressure") or []
        ruzgarlar = hourly.get("wind_speed_10m") or []
        yonler = hourly.get("wind_direction_10m") or []
        hamleler = hourly.get("wind_gusts_10m") or []

        baslangic = next((i for i, z in enumerate(zamanlar) if z >= simdi_saat_str), 0)
        saatlik: list[dict] = []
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

            saatlik.append({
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
                "ruzgar_yon_derece": yonler[idx] if idx < len(yonler) else None,
                "ruzgar_hamle_kmh": hamleler[idx] if idx < len(hamleler) else None,
                "kod": kod,
                "ikon": durum_bilgi["ikon"],
                "durum": durum_bilgi["durum"],
                "kar_var": durum_bilgi["kar"] or kar_cm > 0,
            })

        # Günlük veri + dünün gözlemi
        daily = payload.get("daily") or {}
        tarihler = daily.get("time") or []
        d_kodlar = daily.get("weather_code") or []
        t_max = daily.get("temperature_2m_max") or []
        t_min = daily.get("temperature_2m_min") or []
        app_max = daily.get("apparent_temperature_max") or []
        app_min = daily.get("apparent_temperature_min") or []
        yagis = daily.get("precipitation_sum") or []
        kar = daily.get("snowfall_sum") or []
        yagis_prob = daily.get("precipitation_probability_max") or []
        ruzgar = daily.get("wind_speed_10m_max") or []
        hamle = daily.get("wind_gusts_10m_max") or []

        dun_gozlem = None
        gunler: list[dict] = []
        onceki_max = None

        for i, tarih in enumerate(tarihler):
            g_max = t_max[i] if i < len(t_max) else None
            g_min = t_min[i] if i < len(t_min) else None
            if tarih < bugun_str:
                if g_min is not None and g_max is not None:
                    dun_gozlem = {
                        "tarih": tarih,
                        "min_sic": round(float(g_min), 1),
                        "max_sic": round(float(g_max), 1),
                    }
                continue

            gun_idx = len(gunler)
            if gun_idx >= 15:
                break
            gun_adi, kisa_tarih = _tarih_etiketle(tarih)
            kod = d_kodlar[i] if i < len(d_kodlar) else None
            durum_bilgi = hava_kodu_coz(kod)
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
                "gun_adi": "Bugün" if gun_idx == 0 else ("Yarın" if gun_idx == 1 else gun_adi),
                "kisa_tarih": kisa_tarih,
                "kod": kod,
                "ikon": durum_bilgi["ikon"],
                "durum": durum_bilgi["durum"],
                "kar_var": durum_bilgi["kar"] or k_cm > 0,
                "min": (round(float(g_min), 1) + 0.0) if g_min is not None else None,
                "max": (round(float(g_max), 1) + 0.0) if g_max is not None else None,
                "degisim": degisim,
                "hissedilen_min": (round(float(app_min[i]), 1) + 0.0) if (i < len(app_min) and app_min[i] is not None) else None,
                "hissedilen_max": (round(float(app_max[i]), 1) + 0.0) if (i < len(app_max) and app_max[i] is not None) else None,
                "yagis_mm": y_mm,
                "kar_cm": k_cm,
                "yagis_ihtimali": y_prob,
                "olay_yuzdesi": olay_yuzdesi_hesapla(kod, y_prob, y_mm, k_cm, None, gun_idx),
                "ruzgar_kmh": ruzgar[i] if i < len(ruzgar) else None,
                "ruzgar_hamle_kmh": hamle[i] if i < len(hamle) else None,
                "model_sapma": None,
                "model_sayisi": 1,
            })

        gunluk_ozet = gunler[0] if gunler else None
        haftalik_ozet = _ozet_cikar(gunler[:7])
        on_bes_gun_ozet = _ozet_cikar(gunler[:15])

        # Toprak / UV / ET0 özeti
        def _h_val(dizi_ad: str):
            arr = hourly.get(dizi_ad) or []
            if baslangic < len(arr) and arr[baslangic] is not None:
                return float(arr[baslangic])
            return None

        bugun_d_idx = next((idx for idx, t in enumerate(tarihler) if t == bugun_str), None)
        uv_max_arr = daily.get("uv_index_max") or []
        et0_arr = daily.get("et0_fao_evapotranspiration") or []
        toprak_0 = _h_val("soil_temperature_0cm")
        toprak_6 = _h_val("soil_temperature_6cm")
        nem_0 = _h_val("soil_moisture_0_to_1cm")
        nem_kok = _h_val("soil_moisture_3_to_9cm")
        uv_an = _h_val("uv_index")
        uv_max = float(uv_max_arr[bugun_d_idx]) if (bugun_d_idx is not None and bugun_d_idx < len(uv_max_arr) and uv_max_arr[bugun_d_idx] is not None) else None
        et0_val = float(et0_arr[bugun_d_idx]) if (bugun_d_idx is not None and bugun_d_idx < len(et0_arr) and et0_arr[bugun_d_idx] is not None) else None

        toprak_uv = {
            "toprak_0cm_c": (round(toprak_0, 1) + 0.0) if toprak_0 is not None else None,
            "toprak_6cm_c": (round(toprak_6, 1) + 0.0) if toprak_6 is not None else None,
            "toprak_nem_yuzde": round(nem_0 * 100) if nem_0 is not None else None,
            "toprak_nem_kok_yuzde": round(nem_kok * 100) if nem_kok is not None else None,
            "uv_anlik": (round(uv_an, 1) + 0.0) if uv_an is not None else None,
            "uv_maks": (round(uv_max, 1) + 0.0) if uv_max is not None else None,
            "et0_mm": (round(et0_val, 2) + 0.0) if et0_val is not None else None,
        }
        return saatlik, gunluk_ozet, haftalik_ozet, on_bes_gun_ozet, dun_gozlem, toprak_uv
    except (requests.RequestException, ValueError, TypeError):
        return [], None, _bos_ozet(), _bos_ozet(), None, {}


def saatlik_tahmin_getir(lat: float, lon: float, saat_sayisi: int = 24) -> list[dict]:
    saatlik, *_ = _open_meteo_saatlik_15gun_cek(lat, lon, saat_sayisi=saat_sayisi)
    return saatlik


def gunluk_haftalik_15gun_getir(lat: float, lon: float) -> tuple[dict | None, dict, dict]:
    _, gunluk_ozet, haftalik_ozet, on_bes_gun_ozet, _, _ = _open_meteo_saatlik_15gun_cek(lat, lon)
    return gunluk_ozet, haftalik_ozet, on_bes_gun_ozet


def coklu_model_7gun_cek(lat: float, lon: float) -> dict:
    _, coklu_model, _ = _open_meteo_coklu_model_cek(lat, lon)
    return coklu_model


# --- ÇOKLU MODEL (7 MODEL + ENSEMBLE) HARMANLAMA VE UYARI MOTORU ---

def _agirlikli_sozluk_ortalamasi(degerler: dict[str, float], agirliklar: dict[str, float]) -> float | None:
    if not degerler:
        return None
    toplam = 0.0
    w_toplam = 0.0
    for m, val in degerler.items():
        w = agirliklar.get(m, 1.0)
        toplam += float(val) * w
        w_toplam += w
    if w_toplam <= 0:
        return None
    return round(toplam / w_toplam, 1)


def _haftalik_coklu_model_harmanla(
    haftalik_ozet: dict,
    coklu_model: dict,
    vade_agirliklari: dict,
    bias_duzeltmeler: dict | None = None,
    ensemble_ozet: dict | None = None,
) -> dict:
    gunler = haftalik_ozet.get("gunler") or []
    daily_cm = coklu_model.get("daily") or {}
    cm_tarihler = coklu_model.get("tarihler") or []
    modeller = coklu_model.get("modeller") or []
    ens_map = {
        str(eg.get("tarih")): eg
        for eg in ((ensemble_ozet or {}).get("gunler") or [])
        if eg.get("tarih")
    }
    if not gunler:
        return haftalik_ozet

    tarih_indeks = {t: idx for idx, t in enumerate(cm_tarihler)}
    yeni_gunler: list[dict] = []
    onceki_max = None

    for i, gun in enumerate(gunler):
        g = dict(gun)
        tarih = str(g.get("tarih") or "")
        cm_idx = tarih_indeks.get(tarih)
        ens_g = ens_map.get(tarih)
        if cm_idx is not None and daily_cm and modeller:
            vade = _vade_belirle(i)
            w_map = dict(vade_agirliklari.get(vade, VARSAYILAN_VADE_AGIRLIKLARI["orta"]))
            b_map = (bias_duzeltmeler or {}).get(vade, {})

            raw_min_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "temperature_2m_min", m, cm_idx)) is not None}
            raw_max_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "temperature_2m_max", m, cm_idx)) is not None}
            min_map = {m: v + float(b_map.get(m, 0.0)) for m, v in raw_min_map.items()}
            max_map = {m: v + float(b_map.get(m, 0.0)) for m, v in raw_max_map.items()}
            yag_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "precipitation_sum", m, cm_idx)) is not None}
            kar_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "snowfall_sum", m, cm_idx)) is not None}
            ruz_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "wind_speed_10m_max", m, cm_idx)) is not None}
            ham_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "wind_gusts_10m_max", m, cm_idx)) is not None}

            min_map_blend = dict(min_map)
            max_map_blend = dict(max_map)
            w_map_blend = dict(w_map)
            if i >= 3 and ens_g is not None:
                w_ens = 1.6 if i <= 4 else 2.2
                if ens_g.get("min_ort") is not None:
                    min_map_blend["_ensemble"] = float(ens_g["min_ort"])
                    w_map_blend["_ensemble"] = w_ens
                if ens_g.get("max_ort") is not None:
                    max_map_blend["_ensemble"] = float(ens_g["max_ort"])
                    w_map_blend["_ensemble"] = w_ens

            ort_min = _agirlikli_sozluk_ortalamasi(min_map_blend, w_map_blend)
            ort_max = _agirlikli_sozluk_ortalamasi(max_map_blend, w_map_blend)
            if ort_min is not None:
                g["min"] = ort_min
            if ort_max is not None:
                g["max"] = ort_max

            if yag_map:
                y_degerler = list(yag_map.values())
                veren = sum(1 for v in y_degerler if v >= 0.5)
                toplam_y = len(y_degerler)
                g["yagis_mm"] = round(float(statistics.median(y_degerler)), 1)
                g["yagis_maks_mm"] = round(max(y_degerler), 1)
                g["yagis_veren_model"] = veren
                g["yagis_toplam_model"] = toplam_y
                g["yagis_mutabakat_yuzde"] = round((veren / toplam_y) * 100) if toplam_y > 0 else 0
            else:
                g["yagis_maks_mm"] = g.get("yagis_mm", 0.0)
                g["yagis_veren_model"] = 0
                g["yagis_toplam_model"] = 0
                g["yagis_mutabakat_yuzde"] = 0

            if kar_map:
                g["kar_cm"] = _agirlikli_sozluk_ortalamasi(kar_map, w_map) or 0.0
            if ruz_map:
                g["ruzgar_kmh"] = _agirlikli_sozluk_ortalamasi(ruz_map, w_map)
            if ham_map:
                g["ruzgar_hamle_kmh"] = _agirlikli_sozluk_ortalamasi(ham_map, w_map)

            if min_map:
                g["min_aralik"] = [round(min(min_map.values()), 1), round(max(min_map.values()), 1)]
            else:
                g["min_aralik"] = None
            if max_map:
                g["max_aralik"] = [round(min(max_map.values()), 1), round(max(max_map.values()), 1)]
            else:
                g["max_aralik"] = None

            sapma_aday = []
            if len(max_map) >= 2:
                sapma_aday.append((max(max_map.values()) - min(max_map.values())) / 2.0)
            if len(min_map) >= 2:
                sapma_aday.append((max(min_map.values()) - min(min_map.values())) / 2.0)
            g["model_sapma"] = round(sum(sapma_aday) / len(sapma_aday), 1) if sapma_aday else None
            g["model_sayisi"] = max(len(max_map), len(min_map), 1)
        else:
            g.setdefault("yagis_maks_mm", g.get("yagis_mm", 0.0))
            g.setdefault("yagis_veren_model", 0)
            g.setdefault("yagis_toplam_model", 0)
            g.setdefault("yagis_mutabakat_yuzde", 0)
            g.setdefault("min_aralik", None)
            g.setdefault("max_aralik", None)

        g["ens_uye_sayisi"] = ens_g.get("uye_sayisi") if ens_g else None
        g["ens_max_p10"] = ens_g.get("max_p10") if ens_g else None
        g["ens_max_p90"] = ens_g.get("max_p90") if ens_g else None
        g["ens_min_p10"] = ens_g.get("min_p10") if ens_g else None
        g["ens_min_p90"] = ens_g.get("min_p90") if ens_g else None
        g["ens_yagis_yuzde"] = ens_g.get("yagis_yuzde") if ens_g else None
        g["ens_don_yuzde"] = ens_g.get("don_yuzde") if ens_g else None
        g["ens_kar_yuzde"] = ens_g.get("kar_yuzde") if ens_g else None

        if onceki_max is not None and g.get("max") is not None:
            fark = round(float(g["max"]) - float(onceki_max), 1)
            g["degisim"] = f"+{fark}°" if fark > 0 else (f"{fark}°" if fark < 0 else "0°")
        else:
            g["degisim"] = "-"
        onceki_max = g.get("max")
        yeni_gunler.append(g)

    return _ozet_cikar(yeni_gunler)


def _model_matrisi_olustur(
    haftalik_ozet: dict,
    coklu_model: dict,
    ensemble_ozet: dict | None = None,
) -> dict:
    gunler_ham = (haftalik_ozet or {}).get("gunler") or []
    daily_cm = (coklu_model or {}).get("daily") or {}
    cm_tarihler = (coklu_model or {}).get("tarihler") or []
    cm_indeks = {t: idx for idx, t in enumerate(cm_tarihler)}

    gunler = [
        {
            "tarih": g.get("tarih"),
            "gun_adi": g.get("gun_adi"),
            "kisa_tarih": g.get("kisa_tarih"),
        }
        for g in gunler_ham[:7]
    ]

    satirlar: list[dict] = []
    for m_kod in MODEL_LISTESI:
        meta = MODEL_META[m_kod]
        hucreler: list[dict | None] = []
        for g in gunler:
            cm_idx = cm_indeks.get(str(g.get("tarih") or ""))
            if cm_idx is None:
                hucreler.append(None)
                continue
            t_min = _model_degeri(daily_cm, "temperature_2m_min", m_kod, cm_idx)
            t_max = _model_degeri(daily_cm, "temperature_2m_max", m_kod, cm_idx)
            if t_min is None and t_max is None:
                hucreler.append(None)
                continue
            yag = _model_degeri(daily_cm, "precipitation_sum", m_kod, cm_idx)
            kar = _model_degeri(daily_cm, "snowfall_sum", m_kod, cm_idx)
            kod_raw = _model_degeri(daily_cm, "weather_code", m_kod, cm_idx)
            kod = int(kod_raw) if kod_raw is not None else None
            durum_bilgi = hava_kodu_coz(kod)
            hucreler.append({
                "min": round(t_min, 1) if t_min is not None else None,
                "max": round(t_max, 1) if t_max is not None else None,
                "yagis_mm": round(yag, 1) if yag is not None else None,
                "kar_cm": round(kar, 1) if kar is not None else None,
                "ikon": durum_bilgi["ikon"],
                "durum": durum_bilgi["durum"],
            })
        satirlar.append({
            "kod": m_kod,
            "etiket": meta["etiket"],
            "kisa": meta["kisa"],
            "tur": meta["tur"],
            "cozunurluk": meta["cozunurluk"],
            "hucreler": hucreler,
        })

    if ensemble_ozet and ensemble_ozet.get("aktif"):
        ens_map = {
            str(eg.get("tarih")): eg
            for eg in (ensemble_ozet.get("gunler") or [])
            if eg.get("tarih")
        }
        ens_hucreler: list[dict | None] = []
        for g in gunler:
            eg = ens_map.get(str(g.get("tarih") or ""))
            if not eg or (eg.get("min_ort") is None and eg.get("max_ort") is None):
                ens_hucreler.append(None)
                continue
            ens_hucreler.append({
                "min": eg.get("min_ort"),
                "max": eg.get("max_ort"),
                "yagis_mm": eg.get("yagis_medyan"),
                "kar_cm": None,
                "ikon": "📊",
                "durum": f"Yağış %{eg.get('yagis_yuzde', 0)}",
            })
        toplam_uye = int(ensemble_ozet.get("toplam_senaryo") or 0)
        satirlar.append({
            "kod": "ensemble_ort",
            "etiket": "Topluluk Ort.",
            "kisa": "ENS",
            "tur": "Topluluk",
            "cozunurluk": f"{toplam_uye} üye",
            "hucreler": ens_hucreler,
        })

    return {"gunler": gunler, "satirlar": satirlar}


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


def _risk_etiketi(yuzde: int) -> str:
    if yuzde >= 75:
        return "Yüksek Risk"
    if yuzde >= 50:
        return "Orta Risk"
    return "Düşük Risk"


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
    cm_tarihler = (coklu_model or {}).get("tarihler") or []
    cm_indeks = {t: idx for idx, t in enumerate(cm_tarihler)}
    modeller = (coklu_model or {}).get("modeller") or []

    # 0. ANLIK KUVVETLİ RÜZGAR / HAMLE UYARISI (kaynak verilerinden)
    anlik_hamleler = [
        float(v["ruzgar_hamle_kmh"])
        for v in veriler
        if not v.get("aykiri") and v.get("ruzgar_hamle_kmh") is not None
    ]
    anlik_ruzgarlar = [
        float(v["ruzgar_kmh"])
        for v in veriler
        if not v.get("aykiri") and v.get("ruzgar_kmh") is not None
    ]
    tepe_anlik_hamle = max(anlik_hamleler, default=0.0)
    tepe_anlik_ruzgar = max(anlik_ruzgarlar, default=0.0)
    if tepe_anlik_hamle >= 55.0 or tepe_anlik_ruzgar >= 40.0:
        deger = max(tepe_anlik_hamle, tepe_anlik_ruzgar)
        uyarilar.append({
            "tur": "firtina" if deger >= 70.0 else "ruzgar",
            "ikon": "🌪️" if deger >= 70.0 else "💨",
            "baslik": "ANLIK KUVVETLİ RÜZGAR UYARISI",
            "mesaj": f"Ölçüm/model kaynaklarında anlık tepe hız {deger:.0f} km/sa seviyesinde.",
            "yuzde": 82 if deger >= 65.0 else 70,
        })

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
    vade_onbellek = _dogrulama_ozeti_getir(konum_id)["agirliklar"]
    don_gunleri, kar_gunleri, firtina_gunleri, yagis_gunleri = [], [], [], []

    for i, g in enumerate(hafta_gunleri):
        vade = _vade_belirle(i)
        agirliklar = vade_onbellek[vade]
        cm_idx = cm_indeks.get(g.get("tarih", ""))

        if modeller and daily_cm and cm_idx is not None:
            min_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "temperature_2m_min", m, cm_idx)) is not None}
            kar_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "snowfall_sum", m, cm_idx)) is not None}
            yag_map = {m: v for m in modeller if (v := _model_degeri(daily_cm, "precipitation_sum", m, cm_idx)) is not None}
            ham_map = {
                m: v for m in modeller
                if (v := (_model_degeri(daily_cm, "wind_gusts_10m_max", m, cm_idx) or _model_degeri(daily_cm, "wind_speed_10m_max", m, cm_idx))) is not None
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
            "tur": "yagis",
            "ikon": "⛈️",
            "baslik": "KUVVETLİ YAĞIŞ / SAĞANAK UYARISI (7 GÜN)",
            "mesaj": f"Yüksek yağış riski: {detay}.",
            "yuzde": en_yuksek,
        })

    for u in uyarilar:
        u["risk"] = _risk_etiketi(u["yuzde"])

    uyarilar.sort(key=lambda x: x["yuzde"], reverse=True)
    return uyarilar


def _aykiri_isaretle(veriler: list[dict], alan: str = "sicaklik", esik: float = AYKIRI_ESIK_C) -> None:
    degerler = [float(v[alan]) for v in veriler if v.get(alan) is not None]
    for v in veriler:
        v["aykiri"] = False
    if len(degerler) < 3:
        return
    medyan = statistics.median(degerler)
    for v in veriler:
        val = v.get(alan)
        if val is not None and abs(float(val) - medyan) > esik:
            v["aykiri"] = True


def agirlikli_ortalama(veriler: list[dict], alan: str) -> float | None:
    uygun = [v for v in veriler if v.get(alan) is not None and not v.get("aykiri")]
    if not uygun:
        uygun = [v for v in veriler if v.get(alan) is not None]
    toplam = 0.0
    agirlik_toplam = 0.0
    for v in uygun:
        w = KAYNAK_AGIRLIKLARI.get(v.get("kaynak", ""), 1.0)
        toplam += float(v[alan]) * w
        agirlik_toplam += w
    if agirlik_toplam == 0:
        return None
    return round(toplam / agirlik_toplam, 1)


def _guven_ozeti_hesapla(veriler: list[dict]) -> dict:
    gecerli = [float(v["sicaklik"]) for v in veriler if v.get("sicaklik") is not None and not v.get("aykiri")]
    aykiri_sayisi = sum(1 for v in veriler if v.get("aykiri"))
    if not gecerli:
        return {"kaynak_sayisi": 0, "aykiri_sayisi": aykiri_sayisi, "sapma": None, "seviye": "Düşük", "min": None, "max": None}
    min_s = min(gecerli)
    max_s = max(gecerli)
    sapma = round((max_s - min_s) / 2.0, 1)
    if len(gecerli) >= 3 and sapma <= 1.2:
        seviye = "Yüksek"
    elif len(gecerli) >= 2 and sapma <= 2.5:
        seviye = "Orta"
    else:
        seviye = "Düşük"
    return {
        "kaynak_sayisi": len(gecerli),
        "aykiri_sayisi": aykiri_sayisi,
        "sapma": sapma,
        "seviye": seviye,
        "min": round(min_s, 1),
        "max": round(max_s, 1),
    }


def _anlik_durum_sec(kaynaklar: list[dict]) -> tuple[str, str]:
    mgm = next((k for k in kaynaklar if k.get("kaynak") == "MGM"), None)
    if mgm and mgm.get("durum") and mgm["durum"] != "-" and mgm.get("ikon") != "🇹🇷":
        return mgm["ikon"], mgm["durum"]

    oylar: dict[str, float] = {}
    ikon_map: dict[str, str] = {}
    for k in kaynaklar:
        if k.get("aykiri"):
            continue
        durum = k.get("durum") or ""
        ikon = k.get("ikon") or ""
        if not durum or durum == "-" or durum == "Bilinmiyor":
            continue
        w = KAYNAK_AGIRLIKLARI.get(k.get("kaynak", ""), 1.0)
        oylar[durum] = oylar.get(durum, 0.0) + w
        ikon_map.setdefault(durum, ikon)

    if oylar:
        secilen = max(oylar.items(), key=lambda item: item[1])[0]
        return ikon_map[secilen], secilen
    return "🌤️", "-"


def _koordinat_gecerli_mi(lat, lon) -> tuple[float, float] | None:
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat_f) and math.isfinite(lon_f)):
        return None
    if -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0:
        return round(lat_f, 4), round(lon_f, 4)
    return None


_reverse_geo_cache: dict[tuple[float, float], dict] = {}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def konum_adi_coz(lat: float, lon: float) -> tuple[str, str]:
    en_yakin_id = None
    en_yakin_ad = None
    en_yakin_km = 999999.0
    for kid, info in VARSAYILAN_KONUMLAR.items():
        d = _haversine_km(lat, lon, float(info["lat"]), float(info["lon"]))
        if d < en_yakin_km:
            en_yakin_km = d
            en_yakin_id = kid
            en_yakin_ad = info["ad"]
    if en_yakin_id is not None and en_yakin_km <= 12.0:
        return en_yakin_id, en_yakin_ad

    ckey = (round(lat, 2), round(lon, 2))
    simdi_ts = time.time()
    with _cache_lock:
        cached = _reverse_geo_cache.get(ckey)
        if cached and (simdi_ts - cached["zaman"]) < MGM_MERKEZ_ONBELLEK_SN:
            return cached["id"], cached["ad"]

    try:
        r = _http_get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "format": "json",
                "zoom": 10,
                "accept-language": "tr",
            },
            headers=HEADERS,
            timeout=5,
        )
        r.raise_for_status()
        addr = (r.json() or {}).get("address") or {}
        ilce = (
            addr.get("town")
            or addr.get("district")
            or addr.get("city_district")
            or addr.get("city")
            or addr.get("county")
            or addr.get("village")
            or ""
        ).strip()
        il = (addr.get("province") or addr.get("state") or "").strip()
        if ilce and il and il.lower() != ilce.lower():
            ad = f"{ilce}, {il}"
        else:
            ad = ilce or il or "Konumum"
        cid = (_slug_yap(ad) or "konumum")[:120]
        with _cache_lock:
            _reverse_geo_cache[ckey] = {"zaman": simdi_ts, "id": cid, "ad": ad}
        return cid, ad
    except (requests.RequestException, ValueError, TypeError):
        return "konumum", "Konumum"


def _bos_tarim_hava() -> dict:
    return {
        "aktif": False,
        "aqi": None,
        "aqi_etiket": "-",
        "aqi_seviye": "bilinmiyor",
        "pm2_5": None,
        "pm10": None,
        "toz": None,
        "uv_anlik": None,
        "uv_maks": None,
        "uv_etiket": "-",
        "toprak_0cm_c": None,
        "toprak_6cm_c": None,
        "toprak_nem_yuzde": None,
        "toprak_nem_kok_yuzde": None,
        "et0_mm": None,
        "tarim_not": "",
    }


def _open_meteo_hava_kalitesi_cek(lat: float, lon: float) -> dict:
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "european_aqi,pm10,pm2_5,dust,uv_index",
        "timezone": "auto",
    }
    try:
        r = _http_get(url, params=params, headers=HEADERS, timeout=6)
        r.raise_for_status()
        cur = (r.json() or {}).get("current") or {}
        if not cur:
            return {}
        return {
            "aqi": int(round(float(cur["european_aqi"]))) if cur.get("european_aqi") is not None else None,
            "pm10": (round(float(cur["pm10"]), 1) + 0.0) if cur.get("pm10") is not None else None,
            "pm2_5": (round(float(cur["pm2_5"]), 1) + 0.0) if cur.get("pm2_5") is not None else None,
            "toz": (round(float(cur["dust"]), 1) + 0.0) if cur.get("dust") is not None else None,
            "uv_anlik": (round(float(cur["uv_index"]), 1) + 0.0) if cur.get("uv_index") is not None else None,
        }
    except (requests.RequestException, ValueError, TypeError):
        return {}


def _tarim_hava_olustur(aqi_veri: dict | None, toprak_uv: dict | None) -> dict:
    sonuc = _bos_tarim_hava()
    a = aqi_veri or {}
    t = toprak_uv or {}

    aqi = a.get("aqi")
    if aqi is not None:
        if aqi <= 20:
            etiket, seviye = "İyi", "iyi"
        elif aqi <= 40:
            etiket, seviye = "Makul", "makul"
        elif aqi <= 60:
            etiket, seviye = "Orta", "orta"
        elif aqi <= 80:
            etiket, seviye = "Zayıf", "kotu"
        elif aqi <= 100:
            etiket, seviye = "Çok Zayıf", "kotu"
        else:
            etiket, seviye = "Tehlikeli", "kotu"
        sonuc["aqi"] = aqi
        sonuc["aqi_etiket"] = etiket
        sonuc["aqi_seviye"] = seviye

    sonuc["pm2_5"] = a.get("pm2_5")
    sonuc["pm10"] = a.get("pm10")
    sonuc["toz"] = a.get("toz")

    uv_an = a.get("uv_anlik") if a.get("uv_anlik") is not None else t.get("uv_anlik")
    uv_maks = t.get("uv_maks")
    uv_ref = uv_maks if uv_maks is not None else uv_an
    if uv_ref is not None:
        if uv_ref < 3:
            uv_etiket = "Düşük"
        elif uv_ref < 6:
            uv_etiket = "Orta"
        elif uv_ref < 8:
            uv_etiket = "Yüksek"
        elif uv_ref < 11:
            uv_etiket = "Çok Yüksek"
        else:
            uv_etiket = "Aşırı"
    else:
        uv_etiket = "-"

    sonuc["uv_anlik"] = uv_an
    sonuc["uv_maks"] = uv_maks
    sonuc["uv_etiket"] = uv_etiket

    sonuc["toprak_0cm_c"] = t.get("toprak_0cm_c")
    sonuc["toprak_6cm_c"] = t.get("toprak_6cm_c")
    sonuc["toprak_nem_yuzde"] = t.get("toprak_nem_yuzde")
    sonuc["toprak_nem_kok_yuzde"] = t.get("toprak_nem_kok_yuzde")
    sonuc["et0_mm"] = t.get("et0_mm")

    notlar = []
    if sonuc["toprak_0cm_c"] is not None and sonuc["toprak_0cm_c"] <= 0.5:
        notlar.append("Zirai don riski: toprak yüzeyi donma noktasına yakın.")
    if sonuc["toprak_nem_yuzde"] is not None:
        if sonuc["toprak_nem_yuzde"] < 15:
            notlar.append("Toprak yüzeyi kuru; sulama ihtiyacı artabilir.")
        elif sonuc["toprak_nem_yuzde"] >= 40:
            notlar.append("Toprak doygun / ıslak; tarla sürümü için elverişsiz olabilir.")
    if sonuc["toz"] is not None and sonuc["toz"] >= 25:
        notlar.append("Belirgin toz taşınımı mevcut; hassas gruplar dikkatli olmalı.")
    sonuc["tarim_not"] = " ".join(notlar) if notlar else "Hava kalitesi ve toprak koşulları dış mekan ve tarım için genel olarak normal."
    sonuc["aktif"] = any(
        sonuc.get(k) is not None
        for k in ("aqi", "pm2_5", "uv_maks", "toprak_0cm_c", "toprak_nem_yuzde")
    )
    return sonuc


def analiz_getir(
    konum_id: str | None = None,
    zorla_yenile: bool = False,
    lat: float | str | None = None,
    lon: float | str | None = None,
    konum_adi: str | None = None,
) -> dict:
    tum_konumlar = tum_konumlari_getir()
    gecerli_koord = _koordinat_gecerli_mi(lat, lon) if (lat is not None and lon is not None) else None
    bilinen_konum_mu = False

    if gecerli_koord is not None and konum_adi:
        temiz_ad = str(konum_adi).strip()[:80]
        secili_id = (_slug_yap(konum_id or temiz_ad) or "ozel-konum")[:120]
        lat_val, lon_val = gecerli_koord
        konum_adi_son = temiz_ad
        bilinen_konum_mu = False
    elif gecerli_koord is not None:
        lat_val, lon_val = gecerli_koord
        coz_id, coz_ad = konum_adi_coz(lat_val, lon_val)
        secili_id = str(coz_id)[:120]
        konum_adi_son = coz_ad
        bilinen_konum_mu = secili_id in tum_konumlar
    elif konum_id and konum_id in tum_konumlar:
        secili_id = konum_id[:120]
        konum_bilgi = tum_konumlar[konum_id]
        lat_val = konum_bilgi["lat"]
        lon_val = konum_bilgi["lon"]
        konum_adi_son = konum_bilgi["ad"]
        bilinen_konum_mu = True
    elif not tum_konumlar:
        return {
            "konum_id": "",
            "konum": "Kayıtlı Konum Yok",
            "koordinat": "-",
            "guncelleme": simdi_tr().strftime("%d.%m.%Y %H:%M:%S"),
            "rakim_m": None,
            "ortalama_sicaklik": None,
            "ortalama_hissedilen": None,
            "anlik_ikon": "🌡️",
            "anlik_durum": "-",
            "anlik_detay": _anlik_detay_hesapla([], []),
            "guven_ozeti": {"kaynak_sayisi": 0, "aykiri_sayisi": 0, "sapma": None, "seviye": "Düşük", "min": None, "max": None},
            "uyarilar": [],
            "gunluk": None,
            "haftalik": _bos_ozet(),
            "onbes_gun": _bos_ozet(),
            "kaynaklar": [],
            "saatlik": [],
            "derin_analiz": _derin_analiz_olustur(None, None),
            "tarim_hava": _bos_tarim_hava(),
            "ensemble_ozet": _bos_ensemble_ozet(),
            "model_matrisi": {"gunler": [], "satirlar": []},
            "karne": {"toplam_gerceklesen": 0, "bias_aktif": False, "vadeler": []},
            "onbellekten": False,
        }
    elif "tekirdag-suleymanpasa" in tum_konumlar:
        secili_id = "tekirdag-suleymanpasa"
        konum_bilgi = tum_konumlar[secili_id]
        lat_val = konum_bilgi["lat"]
        lon_val = konum_bilgi["lon"]
        konum_adi_son = konum_bilgi["ad"]
        bilinen_konum_mu = True
    else:
        secili_id = next(iter(tum_konumlar.keys()))[:120]
        konum_bilgi = tum_konumlar[next(iter(tum_konumlar.keys()))]
        lat_val = konum_bilgi["lat"]
        lon_val = konum_bilgi["lon"]
        konum_adi_son = konum_bilgi["ad"]
        bilinen_konum_mu = True

    secili_id = str(secili_id)[:120]
    cache_key = f"{secili_id}:{lat_val:.3f}:{lon_val:.3f}"
    simdi_ts = time.time()
    with _cache_lock:
        kayit = _onbellek.get(cache_key)
        if (
            not zorla_yenile
            and kayit is not None
            and kayit.get("veri") is not None
            and (simdi_ts - kayit.get("zaman", 0.0)) < ONBELLEK_SURESI_SN
        ):
            kopya = dict(kayit["veri"])
            kopya["onbellekten"] = True
            return kopya

    mgm_kullan = (secili_id in VARSAYILAN_KONUMLAR) or _turkiye_icinde_mi(lat_val, lon_val)

    with ThreadPoolExecutor(max_workers=7) as pool:
        f_cm = pool.submit(_open_meteo_coklu_model_cek, lat_val, lon_val)
        f_s15 = pool.submit(_open_meteo_saatlik_15gun_cek, lat_val, lon_val, 24)
        f_uh = pool.submit(_open_meteo_ust_hava_cek, lat_val, lon_val)
        f_ens = pool.submit(_open_meteo_ensemble_cek, lat_val, lon_val)
        f_aqi = pool.submit(_open_meteo_hava_kalitesi_cek, lat_val, lon_val)
        f_met = pool.submit(met_no_cek, lat_val, lon_val)
        f_mgm = pool.submit(mgm_cek, konum_adi_son) if mgm_kullan else None

        cm_anlik, coklu_model, rakim_cm = f_cm.result()
        saatlik, gunluk_ozet, haftalik_ozet, on_bes_gun_ozet, dun_gozlem, toprak_uv = f_s15.result()
        ust_hava = f_uh.result()
        ensemble_ozet = f_ens.result()
        aqi_veri = f_aqi.result()
        met_veri = f_met.result()
        mgm_veri = f_mgm.result() if f_mgm is not None else None

    rakim_m = rakim_cm if rakim_cm is not None else ((ust_hava or {}).get("rakim_m"))

    kaynaklar = [k for k in cm_anlik if k]
    if met_veri:
        kaynaklar.append(met_veri)
    if mgm_veri:
        kaynaklar.append(mgm_veri)
    kaynaklar.sort(key=lambda x: KAYNAK_AGIRLIKLARI.get(x.get("kaynak", ""), 1.0), reverse=True)

    _aykiri_isaretle(kaynaklar, alan="sicaklik", esik=AYKIRI_ESIK_C)

    ort_sicaklik = agirlikli_ortalama(kaynaklar, "sicaklik")
    ort_hissedilen = agirlikli_ortalama(kaynaklar, "hissedilen")
    guven_ozeti = _guven_ozeti_hesapla(kaynaklar)

    if bilinen_konum_mu and secili_id in tum_konumlar:
        if mgm_veri and mgm_veri.get("sicaklik") is not None and not mgm_veri.get("aykiri"):
            gerceklesen_kaydet(secili_id, mgm_veri["sicaklik"], "MGM")
        elif ort_sicaklik is not None:
            gerceklesen_kaydet(secili_id, ort_sicaklik, "Ortalama")

        if dun_gozlem is not None:
            gecmis_gerceklesen_tamamla(
                secili_id,
                dun_gozlem["tarih"],
                dun_gozlem["min_sic"],
                dun_gozlem["max_sic"],
                "Open-Meteo Gözlem",
            )

        tahminleri_kaydet(secili_id, coklu_model)

    dogrulama = _dogrulama_ozeti_getir(secili_id)
    haftalik_harmanli = _haftalik_coklu_model_harmanla(
        haftalik_ozet,
        coklu_model,
        dogrulama["agirliklar"],
        bias_duzeltmeler=dogrulama.get("bias_duzeltmeler"),
        ensemble_ozet=ensemble_ozet,
    )
    anlik_ikon, anlik_durum = _anlik_durum_sec(kaynaklar)
    anlik_detay = _anlik_detay_hesapla(kaynaklar, saatlik)
    derin_analiz = _derin_analiz_olustur(ust_hava, rakim_m)
    tarim_hava = _tarim_hava_olustur(aqi_veri, toprak_uv)
    model_matrisi = _model_matrisi_olustur(haftalik_harmanli, coklu_model, ensemble_ozet)

    paket = {
        "konum_id": secili_id,
        "konum": konum_adi_son,
        "koordinat": f"{lat_val}, {lon_val}",
        "lat": lat_val,
        "lon": lon_val,
        "rakim_m": rakim_m,
        "guncelleme": simdi_tr().strftime("%d.%m.%Y %H:%M:%S"),
        "ortalama_sicaklik": ort_sicaklik,
        "ortalama_hissedilen": ort_hissedilen,
        "anlik_ikon": anlik_ikon,
        "anlik_durum": anlik_durum,
        "anlik_detay": anlik_detay,
        "guven_ozeti": guven_ozeti,
        "uyarilar": uyari_uret(secili_id, kaynaklar, saatlik, haftalik_harmanli, coklu_model),
        "gunluk": haftalik_harmanli["gunler"][0] if haftalik_harmanli.get("gunler") else gunluk_ozet,
        "haftalik": haftalik_harmanli,
        "onbes_gun": on_bes_gun_ozet,
        "kaynaklar": kaynaklar,
        "saatlik": saatlik,
        "derin_analiz": derin_analiz,
        "tarim_hava": tarim_hava,
        "ensemble_ozet": ensemble_ozet,
        "model_matrisi": model_matrisi,
        "karne": dogrulama["karne"],
        "onbellekten": False,
    }
    with _cache_lock:
        _onbellek[cache_key] = {"zaman": simdi_ts, "veri": paket}
    return paket


def tum_konumlari_kaydet(konum_id_listesi: list[str] | None = None) -> dict:
    baslangic = time.time()
    tum = tum_konumlari_getir()
    hedefler = konum_id_listesi if konum_id_listesi is not None else list(tum.keys())
    basarili = 0
    hatalar: list[str] = []

    for kid in hedefler:
        try:
            analiz_getir(konum_id=kid, zorla_yenile=True)
            basarili += 1
        except Exception as exc:
            hatalar.append(f"{kid}: {exc}")

    return {
        "depo": depo_turu(),
        "toplam": len(hedefler),
        "basarili": basarili,
        "hatali": len(hatalar),
        "hatalar": hatalar,
        "sure_sn": round(time.time() - baslangic, 2),
    }


def ikon_kodu_coz(
    hava_kodu: int | None,
    durum: str | None = None,
    saat: str | None = None,
    gece_destegi: bool = True,
) -> str:
    gece = False
    if gece_destegi:
        try:
            saat_val = int(str(saat).split(":")[0]) if saat else simdi_tr().hour
        except (TypeError, ValueError):
            saat_val = simdi_tr().hour
        gece = saat_val < 6 or saat_val >= 19

    if hava_kodu is not None:
        k = int(hava_kodu)
        if k == 0:
            return "clear_night" if gece else "clear_day"
        if k in (1, 2):
            return "partly_cloudy_night" if gece else "partly_cloudy_day"
        if k == 3:
            return "cloudy"
        if k in (45, 48):
            return "fog"
        if k in (51, 53, 55, 56, 57):
            return "drizzle"
        if k in (61, 63):
            return "rain"
        if k in (65, 66, 67, 80, 81, 82):
            return "heavy_rain"
        if k in (71, 73, 75, 77, 85, 86):
            return "snow"
        if k in (95, 96, 99):
            return "storm"

    metin = (durum or "").strip().lower()
    if "gök" in metin or "fırtına" in metin or "yıldırım" in metin:
        return "storm"
    if "karla karışık" in metin or "kky" in metin:
        return "sleet"
    if "kar" in metin:
        return "snow"
    if "kuvvetli yağ" in metin or "sağanak" in metin:
        return "heavy_rain"
    if "çise" in metin or "hafif yağ" in metin:
        return "drizzle"
    if "yağmur" in metin or "yağış" in metin:
        return "rain"
    if "sis" in metin or "pus" in metin or "duman" in metin:
        return "fog"
    if "çok bulut" in metin or "kapalı" in metin:
        return "cloudy"
    if "parçalı" in metin or "az bulut" in metin:
        return "partly_cloudy_night" if gece else "partly_cloudy_day"
    if "açık" in metin or "güneş" in metin:
        return "clear_night" if gece else "clear_day"
    return "partly_cloudy_night" if gece else "partly_cloudy_day"


def widget_verisi_olustur(veri: dict) -> dict:
    anlik_detay = veri.get("anlik_detay") or {}
    guven = veri.get("guven_ozeti") or {}
    guncelleme = str(veri.get("guncelleme") or "")
    saat_parca = guncelleme.split(" ")[1][:5] if " " in guncelleme else simdi_tr().strftime("%H:%M")

    # Anlık hava kodu varsa onu kullan, yoksa Türkçe durum metninden çöz
    birincil_kod = None
    for k in veri.get("kaynaklar") or []:
        if k.get("hava_kodu") is not None and not k.get("aykiri"):
            birincil_kod = k.get("hava_kodu")
            break

    gunler_ham = (veri.get("haftalik") or {}).get("gunler") or []
    gunler = []
    for g in gunler_ham[:5]:
        try:
            gun_kisa = GUN_ISIMLERI[datetime.strptime(g["tarih"], "%Y-%m-%d").weekday()]
        except (KeyError, ValueError, TypeError):
            gun_kisa = str(g.get("gun_adi") or "")[:3]
        gunler.append({
            "gun": gun_kisa,
            "ikon_kodu": ikon_kodu_coz(g.get("kod"), g.get("durum"), gece_destegi=False),
            "min": round(float(g["min"])) if g.get("min") is not None else None,
            "max": round(float(g["max"])) if g.get("max") is not None else None,
            "yagis_mm": round(float(g.get("yagis_mm") or 0.0), 1),
        })

    saatlik_ham = veri.get("saatlik") or []
    saatler = []
    for idx in (0, 3, 6, 9, 12):
        if idx >= len(saatlik_ham):
            break
        s = saatlik_ham[idx]
        saatler.append({
            "saat": s.get("saat", ""),
            "ikon_kodu": ikon_kodu_coz(s.get("kod"), s.get("durum"), saat=s.get("saat"), gece_destegi=True),
            "sicaklik": round(float(s["sicaklik"])) if s.get("sicaklik") is not None else None,
            "yagis_mm": round(float(s.get("yagis_mm") or 0.0), 1),
        })

    sic = veri.get("ortalama_sicaklik")
    his = veri.get("ortalama_hissedilen")
    ruz = anlik_detay.get("ruzgar_kmh")
    nem = anlik_detay.get("nem")

    uyari_ozet = None
    aday_uyarilar = [u for u in (veri.get("uyarilar") or []) if int(u.get("yuzde") or 0) >= 60]
    if aday_uyarilar:
        en_ust = aday_uyarilar[0]
        tur = str(en_ust.get("tur") or "don-risk")
        yuzde = int(en_ust.get("yuzde") or 0)
        ham_baslik = str(en_ust.get("baslik") or "Hava Uyarısı")
        ham_kisa = ham_baslik.split("(")[0].strip()
        tr_kucuk = ham_kisa.replace("İ", "i").replace("I", "ı").lower()
        kelimeler = []
        for k in tr_kucuk.split():
            ilk = k[0]
            ilk_buyuk = "İ" if ilk == "i" else ("I" if ilk == "ı" else ilk.upper())
            kelimeler.append(ilk_buyuk + k[1:])
        kisa_baslik = " ".join(kelimeler)
        uyari_ozet = {
            "tur": tur,
            "baslik": ham_baslik,
            "kisa_mesaj": f"{kisa_baslik} • %{yuzde}",
            "mesaj": str(en_ust.get("mesaj") or ""),
            "yuzde": yuzde,
            "risk": str(en_ust.get("risk") or ""),
            "kritik": (yuzde >= 75) or (tur in ("firtina", "don", "kar")),
        }
    else:
        derin = veri.get("derin_analiz") or {}
        if derin.get("kar_durumu_seviye") == "kar":
            kar_m = derin.get("anlik_kar_siniri_m")
            rakim_m = derin.get("rakim_m")
            uyari_ozet = {
                "tur": "kar",
                "baslik": "KAR SEVİYESİ KONUMA İNDİ",
                "kisa_mesaj": f"Kar Sınırı {kar_m} m • Konum {rakim_m} m" if (kar_m is not None and rakim_m is not None) else "Kar Seviyesi Konuma İndi",
                "mesaj": "Kar sınırı bulunduğunuz rakım seviyesine ulaştı.",
                "yuzde": 80,
                "risk": "Yüksek Risk",
                "kritik": True,
            }

    return {
        "konum_id": veri.get("konum_id", ""),
        "konum": veri.get("konum", ""),
        "guncelleme_saat": saat_parca,
        "sicaklik": (round(float(sic), 1) + 0.0) if sic is not None else None,
        "hissedilen": (round(float(his), 1) + 0.0) if his is not None else None,
        "durum": veri.get("anlik_durum") or "-",
        "ikon_kodu": ikon_kodu_coz(birincil_kod if (veri.get("anlik_durum") in (None, "-", "")) else None, veri.get("anlik_durum"), saat=saat_parca, gece_destegi=True),
        "ruzgar_yon": anlik_detay.get("ruzgar_yon_etiket") or "-",
        "ruzgar_kmh": round(float(ruz)) if ruz is not None else None,
        "nem": round(float(nem)) if nem is not None else None,
        "kaynak_sayisi": guven.get("kaynak_sayisi", 0),
        "uyum_seviye": guven.get("seviye", ""),
        "gunler": gunler,
        "saatler": saatler,
        "uyari": uyari_ozet,
    }


if __name__ == "__main__":
    t0 = time.time()
    sonuc = analiz_getir(zorla_yenile=True)
    sure = round(time.time() - t0, 2)
    ens = sonuc.get("ensemble_ozet") or {}
    da = sonuc.get("derin_analiz") or {}
    print(
        f"\n=== {sonuc['konum']} ({sonuc['ortalama_sicaklik']}°C) | "
        f"Rakım: {sonuc.get('rakim_m')} m | Kaynak: {len(sonuc['kaynaklar'])} | "
        f"ENS: {ens.get('toplam_senaryo', 0)} | Depo: {depo_turu()} | Süre: {sure} sn ===\n"
    )
    for k in sonuc["kaynaklar"]:
        bayrak = " [AYKIRI]" if k.get("aykiri") else ""
        print(f"- {k['kaynak']:12s} | {k['sicaklik']}°C | {k['durum']}{bayrak}")
    print(
        f"\nÜst Hava: 850hPa={da.get('anlik_850hpa_c')}°C ({da.get('hava_kutlesi_etiket')}) | "
        f"500hPa={da.get('anlik_500hpa_dam')} dam | "
        f"Kar Sınırı={da.get('anlik_kar_siniri_m')} m ({da.get('kar_durumu_etiket')})\n"
    )
    for u in sonuc["uyarilar"]:
        print(f"- {u['baslik']} (%{u['yuzde']} • {u['risk']}): {u['mesaj']}")
