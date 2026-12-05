from datetime import datetime
import hava_motoru

print(f"[{datetime.now().isoformat()}] Kayit basladi")
if hasattr(hava_motoru, "dogrulama_kaydet"):
    hava_motoru.dogrulama_kaydet()
elif hasattr(hava_motoru, "tum_konumlari_kaydet"):
    hava_motoru.tum_konumlari_kaydet()
elif hasattr(hava_motoru, "veri_getir"):
    hava_motoru.veri_getir("tekirdag-suleymanpasa", yenile=True)
print(f"[{datetime.now().isoformat()}] Kayit bitti")
