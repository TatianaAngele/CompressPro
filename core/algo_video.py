import os, time
import numpy as np
from PIL import Image
from core.utils import FFMPEG_ENCS, HAS_LZ4, HAS_CV2, executer_ffmpeg_progress, comp_sans_perte, emballer_bin, calculer_metriques
if HAS_CV2: import cv2

def lire_frames_rapides(chemin: str, max_frames=24, max_dim=240):
    if not HAS_CV2: return None, 25.0
    cap = cv2.VideoCapture(chemin); fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0); step = max(1, tot // max_frames) if tot > max_frames else 1
    frames, i = [], 0
    while len(frames) < max_frames:
        ok, bgr = cap.read()
        if not ok: break
        if i % step == 0:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB); h, w = rgb.shape[:2]
            if max(h, w) > max_dim: r = max_dim / max(h, w); rgb = cv2.resize(rgb, (max(1, int(w * r)), max(1, int(h * r))))
            frames.append(rgb)
        i += 1
    cap.release()
    return (np.stack(frames, axis=0) if frames else None), float(fps)

def lister_taches_video() -> list:
    taches = []
    if "libx265" in FFMPEG_ENCS:
        taches.append(("H.265 (Ultrafast)", "H.265", "Aucun"))
        if HAS_LZ4: taches.append(("H.265 + LZ4", "H.265", "LZ4"))
    if "libvpx-vp9" in FFMPEG_ENCS: taches.append(("VP9 (Realtime)", "VP9", "Aucun"))
    if "libvpx" in FFMPEG_ENCS: taches.append(("VP8 (Realtime)", "VP8", "Aucun"))
    return taches

def executer_tache_video(chemin_in: str, ext_orig: str, c1: str, c2: str, duree: float, cible_octets: float, taille_orig: int, frames_orig, tmpdir: str, idx: int, cb_prog, deadline: float, cache: dict) -> dict:
    t0 = time.perf_counter()
    if c1 in cache and c2 != "Aucun":
        p1, mse, psnr, ssim, visu, frames_comp, out_p = cache[c1]
    else:
        total_kbps = max(48, int((cible_octets * 8.0) / (max(0.1, duree) * 1000.0)))
        ak = max(24, min(64, int(total_kbps * 0.18)))
        vk = max(32, int(total_kbps * 0.74))
        out_p = os.path.join(tmpdir, f"vid_{idx}." + ("mp4" if c1 == "H.265" else "webm"))
        args = {
            "H.265": ["-c:v", "libx265", "-preset", "ultrafast", "-threads", "0", "-b:v", f"{vk}k", "-maxrate", f"{vk}k", "-bufsize", f"{vk*2}k", "-c:a", "aac", "-b:a", f"{ak}k"],
            "VP9": ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1", "-threads", "0", "-b:v", f"{vk}k", "-maxrate", f"{vk}k", "-bufsize", f"{vk*2}k", "-c:a", "libopus", "-vbr", "off", "-b:a", f"{ak}k"],
            "VP8": ["-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8", "-threads", "0", "-b:v", f"{vk}k", "-maxrate", f"{vk}k", "-bufsize", f"{vk*2}k", "-c:a", "libopus", "-vbr", "off", "-b:a", f"{ak}k"],
        }[c1]
        executer_ffmpeg_progress(["ffmpeg", "-y", "-i", chemin_in] + args + [out_p], duree, cb_prog, deadline)
        p1 = open(out_p, "rb").read()
        mse, psnr, ssim, visu, frames_comp = 0.0, float("inf"), 0.0, None, None
        fd, _ = lire_frames_rapides(out_p, 24, 240)
        if frames_orig is not None and fd is not None:
            nf, (h, w) = min(len(frames_orig), len(fd)), frames_orig.shape[1:3]
            f2 = np.stack([cv2.resize(fr, (w, h)) for fr in fd[:nf]]); step_m = max(1, nf // 5)
            mses = [calculer_metriques(frames_orig[i], f2[i], 255.0, True)[0] for i in range(0, nf, step_m)]
            ssims = [calculer_metriques(frames_orig[i], f2[i], 255.0, True)[2] for i in range(0, nf, step_m)]
            mse, ssim = float(np.mean(mses)), float(np.mean(ssims))
            psnr = float("inf") if mse == 0 else float(10.0 * np.log10((255.0 ** 2) / mse))
            visu, frames_comp = Image.fromarray(f2[0], mode="RGB"), f2
        cache[c1] = (p1, mse, psnr, ssim, visu, frames_comp, out_p)

    b_bin = emballer_bin("video", ext_orig, c1, c2, comp_sans_perte(p1, c2) if c2 != "Aucun" else p1, int(cible_octets))
    return {"bin": b_bin, "tb": len(b_bin), "pct": (len(b_bin) / max(1, taille_orig)) * 100.0, "t": time.perf_counter() - t0,
            "mse": mse, "psnr": "∞ dB" if np.isinf(psnr) else f"{psnr:.2f} dB", "ssim": f"{ssim:.4f}" if visu is not None else "-",
            "ok": (0.95 <= ssim < 1.0), "visu": visu, "comp_path": out_p, "fr": frames_comp}
