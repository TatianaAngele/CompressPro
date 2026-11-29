import os, wave, time
import numpy as np
from PIL import Image, ImageDraw
from core.utils import FFMPEG_ENCS, HAS_LZ4, executer_commande, get_duree_media, comp_sans_perte, emballer_bin

AC3_BITRATES = [32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384, 448, 512, 640]

def lister_taches_audio() -> list:
    taches = []
    for c, enc in [("Opus", "libopus"), ("AC-3", "ac3"), ("WMA", "wmav2"), ("AMR", "libopencore_amrnb")]:
        if enc in FFMPEG_ENCS:
            taches.append((c, c, "Aucun"))
            if c == "Opus" and HAS_LZ4: taches.append(("Opus + LZ4", "Opus", "LZ4"))
    return taches

def preparer_wav_reference(chemin_in: str, tmpdir: str, duree_max=None, deadline=None):
    ref_wav = os.path.join(tmpdir, "ref_audio.wav")
    cmd = ["ffmpeg", "-y", "-i", chemin_in] + (["-t", str(duree_max)] if duree_max else []) + ["-ac", "1", "-ar", "48000", "-sample_fmt", "s16", ref_wav]
    executer_commande(cmd, deadline)
    return ref_wav, (get_duree_media(chemin_in) or get_duree_media(ref_wav) or 1.0)

def psnr_audio_aligne(so: np.ndarray, sd: np.ndarray):
    n_seg = min(16384, len(so), len(sd))
    if n_seg > 512:
        cc = np.fft.irfft(np.fft.rfft(sd[:n_seg].astype(np.float64), n=32768) * np.conj(np.fft.rfft(so[:n_seg].astype(np.float64), n=32768)))
        lag = int(np.argmax(cc))
        if lag > 16384: lag -= 32768
        if lag > 0: sd = sd[lag:]
        elif lag < 0: so = so[-lag:]
    m = min(len(so), len(sd))
    mse = float(np.mean((so[:m].astype(np.float64) - sd[:m].astype(np.float64)) ** 2))
    return mse, (float("inf") if mse == 0.0 else float(10.0 * np.log10((32768.0 ** 2) / mse))), sd[:m]

def dessiner_visuel_audio(samples_int16: np.ndarray, sr=48000, col_o=(37, 99, 235), col_f=(2, 132, 199), w=410, h=230) -> Image.Image:
    img = Image.new("RGB", (w, h), (255, 255, 255)); draw = ImageDraw.Draw(img)
    n, mid = len(samples_int16), h // 4
    if n > 0:
        sf, st = samples_int16.astype(np.float32), max(1, n // (w - 4))
        for x in range(2, w - 2):
            seg = sf[(x - 2) * st:(x - 1) * st]
            if len(seg): draw.line([(x, int(mid - np.max(seg) / 32768.0 * (mid - 12))), (x, int(mid - np.min(seg) / 32768.0 * (mid - 12)))], fill=col_o)
    if n >= 32:
        seg_fft = samples_int16[:min(n, 32768)]
        mag = 20.0 * np.log10(np.abs(np.fft.rfft(seg_fft * np.hanning(len(seg_fft)))) + 1e-3)
        mag = np.clip((mag - mag.min()) / max(1e-6, mag.max() - mag.min()), 0.0, 1.0)
        sb = max(1, len(mag) // (w - 8))
        for x in range(w - 8):
            seg = mag[x * sb:(x + 1) * sb]
            if len(seg): draw.line([(4 + x, h - 8), (4 + x, h - 8 - int(seg.max() * (h // 2 - 20)))], fill=col_f)
    draw.text((6, 4), f"Forme d'onde & Fréquences (0 - {sr // 2:,} Hz)", fill=(30, 41, 59))
    return img

def executer_tache_audio(ref_wav: str, ext_orig: str, c1: str, c2: str, duree: float, cible_octets: float, taille_orig: int, tmpdir: str, idx: int, deadline: float, cache: dict) -> dict:
    t0 = time.perf_counter()
    if c1 in cache and c2 != "Aucun":
        p1, mse, psnr, visu, out_p = cache[c1]
    else:
        kb_cible = max(16, int(((cible_octets * 8.0) / (max(0.1, duree) * 1000.0)) * 0.96))
        out_p, dec_tmp = os.path.join(tmpdir, f"aud_{idx}.{c1.lower().replace('-', '')}"), os.path.join(tmpdir, f"tmp_eval_{idx}.wav")
        so_raw = np.frombuffer(wave.open(ref_wav, "rb").readframes(10**8), dtype="<i2")
        p1, mse, psnr, sd_al = b"", 0.0, 0.0, so_raw
        for mult in (1.0, 1.4):
            if time.perf_counter() > deadline: break
            kb = int(kb_cible * mult)
            cmds = {"Opus": ["-c:a", "libopus", "-vbr", "off", "-b:a", f"{min(510, kb)}k"],
                    "WMA": ["-c:a", "wmav2", "-b:a", f"{min(320, max(24, kb))}k"],
                    "AC-3": ["-c:a", "ac3", "-b:a", f"{max([b for b in AC3_BITRATES if b <= kb] or [32])}k"],
                    "AMR": ["-c:a", "libopencore_amrnb", "-ar", "8000", "-ac", "1", "-b:a", "12.2k"]}
            executer_commande(["ffmpeg", "-y", "-i", ref_wav] + cmds[c1] + [out_p], deadline); p1 = open(out_p, "rb").read()
            executer_commande(["ffmpeg", "-y", "-i", out_p, "-ac", "1", "-ar", "48000", "-sample_fmt", "s16", dec_tmp], deadline)
            sd_raw = np.frombuffer(wave.open(dec_tmp, "rb").readframes(10**8), dtype="<i2")
            mse, psnr, sd_al = psnr_audio_aligne(so_raw, sd_raw)
            if psnr >= 35.0 or c1 == "AMR": break
        visu = dessiner_visuel_audio(sd_al, 48000, col_o=(5, 150, 105), col_f=(13, 148, 136))
        try: os.remove(dec_tmp)
        except Exception: pass
        cache[c1] = (p1, mse, psnr, visu, out_p)

    b_bin = emballer_bin("audio", ext_orig, c1, c2, comp_sans_perte(p1, c2) if c2 != "Aucun" else p1, int(cible_octets))
    return {"bin": b_bin, "tb": len(b_bin), "pct": (len(b_bin) / max(1, taille_orig)) * 100.0, "t": time.perf_counter() - t0,
            "mse": mse, "psnr": "∞ dB" if np.isinf(psnr) else f"{psnr:.2f} dB", "ssim": "Audio", "ok": (psnr >= 35.0),
            "visu": visu, "comp_path": out_p, "fr": None}
