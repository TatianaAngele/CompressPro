import os, io, bz2, lzma, json, time, struct, shutil, subprocess
import numpy as np
from PIL import Image

try: import brotli; HAS_BROTLI = True
except ImportError: HAS_BROTLI = False
try: import lz4.frame; HAS_LZ4 = True
except ImportError: HAS_LZ4 = False
try: import py7zr; HAS_PY7ZR = True
except ImportError: HAS_PY7ZR = False
try: import cv2; HAS_CV2 = True
except ImportError: HAS_CV2 = False
try: from skimage.metrics import structural_similarity as skimage_ssim; HAS_SKIMAGE = True
except ImportError: HAS_SKIMAGE = False

Image.MAX_IMAGE_PIXELS = None
ACTIVE_PROC = None
CANCEL_FLAG = False

def demander_arret():
    global CANCEL_FLAG, ACTIVE_PROC
    CANCEL_FLAG = True
    if ACTIVE_PROC is not None:
        try: ACTIVE_PROC.kill()
        except Exception: pass
        ACTIVE_PROC = None

def reset_arret():
    global CANCEL_FLAG
    CANCEL_FLAG = False

def budget_temps_pour_taille(taille_octets: int) -> float:
    return 70.0 if taille_octets > 5 * 1024 * 1024 else 35.0

def detecter_encodeurs_ffmpeg() -> set:
    if not shutil.which("ffmpeg"): return set()
    try:
        out = subprocess.run(["ffmpeg", "-encoders"], capture_output=True, text=True, timeout=5).stdout
        return {k for k in ["libopus", "wmav2", "ac3", "libopencore_amrnb", "libaom-av1", "libvpx-vp9", "libx265", "libvpx", "libjxl"] if k in out}
    except Exception: return set()

FFMPEG_ENCS = detecter_encodeurs_ffmpeg()
HAS_CJXL = bool(shutil.which("cjxl") and shutil.which("djxl"))
HAS_DJVU = bool(shutil.which("cpaldjvu") and shutil.which("ddjvu"))

def executer_commande(cmd: list, deadline: float = None):
    global ACTIVE_PROC
    if CANCEL_FLAG: raise InterruptedError("Annulé")
    timeout_s = max(1.0, deadline - time.perf_counter()) if deadline else None
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    ACTIVE_PROC = proc
    try: _, err = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        proc.kill(); proc.wait(); ACTIVE_PROC = None
        raise TimeoutError("Budget temps dépassé")
    ACTIVE_PROC = None
    if CANCEL_FLAG: raise InterruptedError("Annulé")
    if proc.returncode != 0: raise RuntimeError(err[-250:] if err else "Erreur commande")

def executer_ffmpeg_progress(cmd: list, duree_s: float, cb_fraction, deadline: float):
    global ACTIVE_PROC
    if CANCEL_FLAG: raise InterruptedError("Annulé")
    args_sans_y = [a for a in cmd[1:-1] if a != "-y"]
    full_cmd = [cmd[0], "-y", "-loglevel", "error"] + args_sans_y + ["-progress", "pipe:1", "-nostats", cmd[-1]]
    proc = subprocess.Popen(full_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    ACTIVE_PROC = proc
    for line in proc.stdout:
        if CANCEL_FLAG or time.perf_counter() > deadline:
            proc.kill(); proc.wait(); ACTIVE_PROC = None
            raise TimeoutError("Budget temps atteint")
        if line.startswith("out_time_us=") and duree_s > 0:
            try: cb_fraction(min(0.98, max(0.0, (int(line.split("=", 1)[1].strip()) / 1_000_000.0) / duree_s)))
            except ValueError: pass
    proc.wait(); ACTIVE_PROC = None
    if proc.returncode != 0: raise RuntimeError(proc.stderr.read()[-250:])

def get_duree_media(chemin: str) -> float:
    if not shutil.which("ffprobe"): return 0.0
    try: return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", chemin], capture_output=True, text=True, timeout=5).stdout.strip())
    except Exception: return 0.0

def comp_sans_perte(data: bytes, nom: str) -> bytes:
    if nom == "XZ": return lzma.compress(data, preset=3)
    if nom == "Bzip2": return bz2.compress(data, compresslevel=6)
    if nom == "Brotli": return brotli.compress(data, quality=5)
    if nom == "LZ4": return lz4.frame.compress(data)
    if nom == "7-Zip":
        if HAS_PY7ZR:
            buf = io.BytesIO()
            with py7zr.SevenZipFile(buf, "w") as z: z.writestr(data, "data.raw")
            return buf.getvalue()
        return lzma.compress(data, format=lzma.FORMAT_ALONE, preset=3)
    return data

def decomp_sans_perte(data: bytes, nom: str) -> bytes:
    if nom == "XZ": return lzma.decompress(data)
    if nom == "Bzip2": return bz2.decompress(data)
    if nom == "Brotli": return brotli.decompress(data)
    if nom == "LZ4": return lz4.frame.decompress(data)
    if nom == "7-Zip":
        if HAS_PY7ZR:
            with py7zr.SevenZipFile(io.BytesIO(data), "r") as z: return next(iter(z.readall().values())).read()
        return lzma.decompress(data, format=lzma.FORMAT_ALONE)
    return data

def emballer_bin(type_media: str, ext_orig: str, couche1: str, couche2: str, payload: bytes, cible_exacte: int = 0) -> bytes:
    meta = json.dumps({"t": type_media, "ext": ext_orig, "c1": couche1, "c2": couche2, "plen": len(payload)}).encode("utf-8")
    brut = b"UNIBIN" + struct.pack(">I", len(meta)) + meta + payload
    if cible_exacte > len(brut):
        brut += b"\x00" * (cible_exacte - len(brut))
    return brut

def deballer_bin(data_bin: bytes) -> tuple:
    if not data_bin.startswith(b"UNIBIN"): raise ValueError("Fichier .bin non reconnu.")
    mlen = struct.unpack(">I", data_bin[6:10])[0]
    meta = json.loads(data_bin[10:10 + mlen].decode("utf-8"))
    plen = meta.get("plen", len(data_bin) - (10 + mlen))
    payload = data_bin[10 + mlen : 10 + mlen + plen]
    if meta["c2"] not in ("", "Aucun"): payload = decomp_sans_perte(payload, meta["c2"])
    if meta["c1"] in ("Bzip2", "LZ4"): payload = decomp_sans_perte(payload, meta["c1"])
    return meta, payload

def calculer_metriques(orig: np.ndarray, dec: np.ndarray, data_range: float, is_rgb=True):
    step = max(1, max(orig.shape[:2]) // 1200)
    o_s = orig[::step, ::step] if step > 1 else orig
    d_s = dec[::step, ::step] if step > 1 else dec
    a, b = o_s.astype(np.float64), d_s.astype(np.float64)
    mse = float(np.mean((a - b) ** 2))
    psnr = float("inf") if mse == 0.0 else float(10.0 * np.log10((data_range ** 2) / mse))
    if mse == 0.0: return 0.0, psnr, 1.0
    if HAS_SKIMAGE and a.ndim >= 2:
        win = min(7, a.shape[0], a.shape[1]); win = win if win % 2 == 1 else max(3, win - 1)
        try: ssim = float(skimage_ssim(o_s, d_s, channel_axis=-1 if is_rgb else None, data_range=data_range, win_size=win))
        except TypeError: ssim = float(skimage_ssim(o_s, d_s, multichannel=is_rgb, data_range=data_range, win_size=win))
    else:
        c1, c2 = (0.01 * data_range) ** 2, (0.03 * data_range) ** 2
        ma, mb, va, vb, cov = np.mean(a), np.mean(b), np.var(a), np.var(b), np.mean((a - np.mean(a)) * (b - np.mean(b)))
        ssim = float(((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2)))
    return mse, psnr, ssim

class LecteurMediaLinux:
    def __init__(self): self.proc = None
    def stop(self):
        if self.proc is not None:
            try: self.proc.terminate()
            except Exception: pass
            self.proc = None
    def jouer_audio(self, chemin_media: str):
        self.stop()
        if shutil.which("ffplay"):
            self.proc = subprocess.Popen(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", chemin_media], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        for cmd in (["paplay", chemin_media], ["aplay", chemin_media]):
            if shutil.which(cmd[0]):
                self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return
        raise RuntimeError("Aucun lecteur audio Linux (ffplay) disponible.")
