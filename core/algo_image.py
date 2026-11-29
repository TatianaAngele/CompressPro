import os, time
import numpy as np
from PIL import Image
from core.utils import FFMPEG_ENCS, HAS_CJXL, HAS_DJVU, HAS_BROTLI, executer_commande, comp_sans_perte, emballer_bin, calculer_metriques

def lister_taches_image(taille_orig: int) -> list:
    taches = []
    if HAS_CJXL or "libjxl" in FFMPEG_ENCS: taches.append(("JPEG XL", "JPEG XL", "Aucun"))
    if "libaom-av1" in FFMPEG_ENCS: taches.append(("AVIF", "AVIF", "Aucun"))
    c2 = "Brotli" if HAS_BROTLI else "XZ"
    taches += [(f"PNG-8 + {c2}", "PNG-8", c2), ("PNG-8", "PNG-8", "Aucun")]
    if HAS_DJVU and taille_orig <= 2 * 1024 * 1024: taches.append(("DjVu", "DjVu", "Aucun"))
    return taches

def executer_tache_image(chemin_in: str, ext_orig: str, c1: str, c2: str, cible_octets: float, taille_orig: int, tmpdir: str, deadline: float, cache: dict) -> dict:
    t0 = time.perf_counter()
    if "src" not in cache:
        img = Image.open(chemin_in).convert("RGB")
        orig_arr = np.array(img, dtype=np.uint8)
        src_png = os.path.join(tmpdir, "src_img.png"); img.save(src_png, "PNG")
        cache["src"] = (img, orig_arr, src_png)
    img, orig_arr, src_png = cache["src"]

    if c1 == "PNG-8" and "PNG-8" in cache:
        p1, rec_arr = cache["PNG-8"]
    elif c1 == "PNG-8":
        p1, rec_arr = None, orig_arr
        for cols in (256, 128, 64, 32):
            if time.perf_counter() > deadline: break
            out_p = os.path.join(tmpdir, f"out_png8_{cols}.png")
            img.quantize(colors=cols, method=Image.Quantize.MEDIANCUT).save(out_p, "PNG", optimize=False)
            b = open(out_p, "rb").read(); ra = np.array(Image.open(out_p).convert("RGB"), dtype=np.uint8)
            _, _, ss = calculer_metriques(orig_arr, ra, 255.0, True)
            if p1 is None or (ss >= 0.95 and len(b) <= cible_octets): p1, rec_arr = b, ra
            if len(b) <= cible_octets and ss >= 0.95: break
        cache["PNG-8"] = (p1, rec_arr)
    elif c1 == "AVIF":
        out_p, dec_p, lo, hi, p1, rec_arr, ss_best = os.path.join(tmpdir, "out.avif"), os.path.join(tmpdir, "dec_avif.png"), 10, 48, None, orig_arr, 0.0
        for _ in range(3):
            if time.perf_counter() > deadline: break
            crf = (lo + hi) // 2
            executer_commande(["ffmpeg", "-y", "-i", src_png, "-c:v", "libaom-av1", "-still-picture", "1", "-cpu-used", "8", "-threads", "0", "-crf", str(crf), out_p], deadline)
            b = open(out_p, "rb").read(); executer_commande(["ffmpeg", "-y", "-i", out_p, dec_p], deadline)
            ra_t = np.array(Image.open(dec_p).convert("RGB"), dtype=np.uint8)
            _, _, ss_t = calculer_metriques(orig_arr, ra_t, 255.0, True)
            if ss_t >= 0.95 and ss_t < 1.0:
                p1, rec_arr, ss_best = b, ra_t, ss_t
                if len(b) <= cible_octets: lo = crf + 1
                else: lo = crf + 1
            else:
                hi = crf - 1
                if p1 is None: p1, rec_arr, ss_best = b, ra_t, ss_t
    elif c1 == "JPEG XL":
        out_p, dec_p, lo, hi, p1, rec_arr, ss_best = os.path.join(tmpdir, "out.jxl"), os.path.join(tmpdir, "dec_jxl.png"), 45, 92, None, orig_arr, 0.0
        for _ in range(3):
            if time.perf_counter() > deadline: break
            q = (lo + hi) // 2
            executer_commande(["cjxl", src_png, out_p, "-q", str(q), "-e", "1"] if HAS_CJXL else ["ffmpeg", "-y", "-i", src_png, "-c:v", "libjxl", "-distance", f"{max(0.5,(100-q)*0.15):.2f}", out_p], deadline)
            b = open(out_p, "rb").read()
            executer_commande(["djxl", out_p, dec_p] if HAS_CJXL else ["ffmpeg", "-y", "-i", out_p, dec_p], deadline)
            ra_t = np.array(Image.open(dec_p).convert("RGB"), dtype=np.uint8)
            _, _, ss_t = calculer_metriques(orig_arr, ra_t, 255.0, True)
            if ss_t >= 0.95 and ss_t < 1.0:
                p1, rec_arr, ss_best = b, ra_t, ss_t
                if len(b) <= cible_octets: hi = q - 1 if len(b) < cible_octets * 0.7 else q
                else: hi = q - 1
            else:
                lo = q + 1
                if p1 is None: p1, rec_arr, ss_best = b, ra_t, ss_t
    elif c1 == "DjVu":
        sppm, out_p, dppm = os.path.join(tmpdir, "src.ppm"), os.path.join(tmpdir, "out.djvu"), os.path.join(tmpdir, "dec.ppm")
        img.save(sppm, "PPM"); executer_commande(["cpaldjvu", "-colors", "128", sppm, out_p], deadline)
        p1 = open(out_p, "rb").read(); executer_commande(["ddjvu", "-format=ppm", out_p, dppm], deadline)
        rec_arr = np.array(Image.open(dppm).convert("RGB"), dtype=np.uint8)
    else: raise ValueError(c1)

    b_bin = emballer_bin("image", ext_orig, c1, c2, comp_sans_perte(p1, c2) if c2 != "Aucun" else p1, int(cible_octets))
    mse, psnr, ssim = calculer_metriques(orig_arr, rec_arr, 255.0, True)
    return {"bin": b_bin, "tb": len(b_bin), "pct": (len(b_bin) / max(1, taille_orig)) * 100.0,
            "t": time.perf_counter() - t0, "mse": mse, "psnr": "∞ dB" if np.isinf(psnr) else f"{psnr:.2f} dB",
            "ssim": f"{ssim:.4f}", "ok": (0.95 <= ssim < 1.0), "visu": Image.fromarray(rec_arr, mode="RGB"), "comp_path": None, "fr": None}
