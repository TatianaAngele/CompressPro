import time, hashlib
from core.utils import HAS_BROTLI, HAS_LZ4, comp_sans_perte, deballer_bin, emballer_bin

def lister_taches_texte() -> list:
    taches = []
    if HAS_BROTLI: taches.append(("Brotli", "BRUT", "Brotli"))
    taches += [("XZ (LZMA2)", "BRUT", "XZ"), ("Bzip2", "BRUT", "Bzip2"), ("7-Zip", "BRUT", "7-Zip")]
    if HAS_LZ4: taches.append(("LZ4 + XZ", "LZ4", "XZ"))
    if HAS_BROTLI: taches.append(("Bzip2 + Brotli", "Bzip2", "Brotli"))
    return taches

def executer_tache_texte(donnees_orig: bytes, type_media: str, ext_orig: str, c1: str, c2: str, cible_octets: int = 0) -> dict:
    t0 = time.perf_counter()
    p1 = donnees_orig if c1 == "BRUT" else comp_sans_perte(donnees_orig, c1)
    b_bin = emballer_bin(type_media, ext_orig, c1, c2, comp_sans_perte(p1, c2), int(cible_octets))
    _, relu = deballer_bin(b_bin)
    ok = hashlib.sha256(relu).digest() == hashlib.sha256(donnees_orig).digest()
    return {"bin": b_bin, "tb": len(b_bin), "pct": (len(b_bin) / max(1, len(donnees_orig))) * 100.0,
            "t": time.perf_counter() - t0, "mse": 0.0, "psnr": "∞ dB", "ssim": "✅ Exact" if ok else "❌ Erreur",
            "ok": ok, "visu": None, "comp_path": None, "fr": None}
