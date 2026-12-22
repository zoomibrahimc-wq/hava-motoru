from datetime import datetime
from zoneinfo import ZoneInfo
import hava_motoru

TR_TZ = ZoneInfo("Europe/Istanbul")

if __name__ == "__main__":
    print(f"[{datetime.now(TR_TZ).isoformat()}] Kayit basladi ({hava_motoru.depo_turu()})")
    ozet = hava_motoru.tum_konumlari_kaydet()
    print(
        f"[{datetime.now(TR_TZ).isoformat()}] Kayit bitti | "
        f"Toplam: {ozet['toplam']}, Basarili: {ozet['basarili']}, "
        f"Hatali: {ozet['hatali']}, Sure: {ozet['sure_sn']} sn"
    )
    if ozet["hatalar"]:
        for hata in ozet["hatalar"]:
            print(f"  - Hata: {hata}")
