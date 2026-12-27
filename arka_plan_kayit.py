from datetime import datetime
from zoneinfo import ZoneInfo
import hava_motoru

TR_TZ = ZoneInfo("Europe/Istanbul")

if __name__ == "__main__":
    depo = hava_motoru.depo_turu()
    print(
        f"[{datetime.now(TR_TZ).isoformat()}] Kayit basladi "
        f"(depo={depo}, model_sayisi={len(hava_motoru.MODEL_LISTESI)})",
        flush=True,
    )
    ozet = hava_motoru.tum_konumlari_kaydet()
    print(
        f"[{datetime.now(TR_TZ).isoformat()}] Kayit bitti | "
        f"Depo: {ozet.get('depo', depo)}, Toplam: {ozet['toplam']}, "
        f"Basarili: {ozet['basarili']}, Hatali: {ozet['hatali']}, "
        f"Sure: {ozet['sure_sn']} sn",
        flush=True,
    )
    if ozet["hatalar"]:
        for hata in ozet["hatalar"]:
            print(f"  - Hata: {hata}", flush=True)
