import os, wave, time, tempfile, threading
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
import numpy as np
from PIL import Image
from core.utils import HAS_CV2, budget_temps_pour_taille, demander_arret, reset_arret, LecteurMediaLinux, deballer_bin, get_duree_media, executer_commande
from core.algo_texte import lister_taches_texte, executer_tache_texte
from core.algo_image import lister_taches_image, executer_tache_image
from core.algo_audio import lister_taches_audio, preparer_wav_reference, dessiner_visuel_audio, executer_tache_audio
from core.algo_video import lister_taches_video, lire_frames_rapides, executer_tache_video
if HAS_CV2: import cv2

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")
EXT_IMG = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".ppm", ".pgm", ".gif", ".tga"}
EXT_AUD = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac"}
EXT_VID = {".mp4", ".avi", ".mkv", ".mov", ".webm"}
EXT_TXT = {".txt", ".csv", ".json", ".py", ".md", ".html", ".xml", ".log", ".c", ".cpp", ".java"}

class CompresseurApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CompressionDeDonnees • TATIANA Marie Angèle (M2 – GL)")
        self.geometry("1380x880")
        self.lecteur = LecteurMediaLinux()
        self.anim_job, self.cap_lecture, self.t_lec_deb = None, None, 0.0
        self.en_cours, self.t_deb, self.p_val, self.budget_max, self.st_txt = False, 0.0, 0.0, 35.0, "Prêt."
        self.chemin, self.type_m, self.orig_bytes, self.orig_sz = None, None, b"", 0
        self.res_map, self.best_bin, self.best_nom = {}, None, ""
        self.comp_media_path, self.fr_o, self.fr_d, self.fps = None, None, None, 25.0
        self.ctk_o, self.ctk_d = None, None
        self._construire_ui()
        self.protocol("WM_DELETE_WINDOW", lambda: (demander_arret(), self._stop_lecture(), self.destroy()))

    def _construire_ui(self):
        self.grid_columnconfigure(1, weight=1); self.grid_rowconfigure(0, weight=1)
        sb = ctk.CTkFrame(self, width=300, corner_radius=0, fg_color="#ffffff"); sb.grid(row=0, column=0, sticky="nsew")
        ctk.CTkLabel(sb, text="⚡ CompressPro", font=ctk.CTkFont(size=22, weight="bold")).pack(pady=(18, 2), padx=18, anchor="w")
        ctk.CTkLabel(sb, text="Formule exacte : Orig × 30% / 100%", font=ctk.CTkFont(size=11), text_color="#059669").pack(pady=(0, 12), padx=18, anchor="w")
        ctk.CTkButton(sb, text="📂  Importer Tout Fichier", height=40, corner_radius=10, font=ctk.CTkFont(size=13, weight="bold"), command=self.importer).pack(fill="x", padx=18, pady=(4, 4))
        ctk.CTkButton(sb, text="🔄  Actualiser / Réinitialiser", height=32, corner_radius=8, fg_color="#e2e8f0", text_color="#0f172a", hover_color="#cbd5e1", command=self.actualiser_page).pack(fill="x", padx=18, pady=(0, 10))
        self.var_pct = ctk.IntVar(value=30)
        self.lbl_pct = ctk.CTkLabel(sb, text="Formule : Original × 30% / 100%", text_color="#7c3aed", font=ctk.CTkFont(weight="bold"))
        self.lbl_pct.pack(padx=18, pady=(6, 2), anchor="w")
        sl = ctk.CTkSlider(sb, from_=10, to=80, number_of_steps=70, command=self._on_pct); sl.set(30); sl.pack(fill="x", padx=18, pady=(0, 12))
        self.btn_go = ctk.CTkButton(sb, text="🚀  Compresser (Auto)", height=42, corner_radius=10, fg_color="#059669", hover_color="#047857", font=ctk.CTkFont(size=13, weight="bold"), command=self.lancer)
        self.btn_go.pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkLabel(sb, text="Lecture Audio / Vidéo (avec voix) :", font=ctk.CTkFont(size=12, weight="bold")).pack(padx=18, anchor="w")
        self.btn_po = ctk.CTkButton(sb, text="▶  Lire Original", state="disabled", fg_color="#0284c7", command=lambda: self._lire(True)); self.btn_po.pack(fill="x", padx=18, pady=(6, 4))
        self.btn_pd = ctk.CTkButton(sb, text="▶  Lire Fichier Compressé", state="disabled", fg_color="#0d9488", command=lambda: self._lire(False)); self.btn_pd.pack(fill="x", padx=18, pady=4)
        ctk.CTkButton(sb, text="⏹  Stop", fg_color="#dc2626", hover_color="#b91c1c", command=self._stop_lecture).pack(fill="x", padx=18, pady=(4, 14))
        ctk.CTkLabel(sb, text="Fichier Binaire (.bin) :", font=ctk.CTkFont(size=12, weight="bold")).pack(padx=18, anchor="w")
        self.btn_sb = ctk.CTkButton(sb, text="💾  Enregistrer (.bin)", state="disabled", fg_color="#475569", command=self.sauver_bin); self.btn_sb.pack(fill="x", padx=18, pady=(6, 4))
        ctk.CTkButton(sb, text="📂  Ouvrir / Lire un (.bin)", fg_color="#475569", command=self.ouvrir_bin).pack(fill="x", padx=18, pady=4)

        main = ctk.CTkFrame(self, fg_color="transparent"); main.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        main.grid_columnconfigure((0, 1), weight=1); main.grid_rowconfigure(2, weight=1)
        self.lbl_info = ctk.CTkLabel(main, text="Importez un fichier (Audio, Vidéo, Image ou Texte).", font=ctk.CTkFont(size=13, weight="bold"), fg_color="#ffffff", corner_radius=8, height=40)
        self.lbl_info.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        kpis = ctk.CTkFrame(main, fg_color="transparent"); kpis.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10)); kpis.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.k_cible = self._kpi(kpis, 0, "Cible Formule", "—", "#7c3aed"); self.k_obtenu = self._kpi(kpis, 1, "Obtenu (.bin)", "—", "#059669")
        self.k_tps = self._kpi(kpis, 2, "Temps Global", "0.0 s", "#0284c7"); self.k_qual = self._kpi(kpis, 3, "PSNR / SSIM", "—", "#d97706")

        c1 = ctk.CTkFrame(main, fg_color="#ffffff", corner_radius=12); c1.grid(row=2, column=0, sticky="nsew", padx=(0, 6), pady=(0, 10))
        self.vo = ctk.CTkLabel(c1, text="Original (100 %)", text_color="#64748b"); self.vo.pack(expand=True, fill="both", padx=10, pady=10)
        c2 = ctk.CTkFrame(main, fg_color="#ffffff", corner_radius=12); c2.grid(row=2, column=1, sticky="nsew", padx=(6, 0), pady=(0, 10))
        self.vd = ctk.CTkLabel(c2, text="Fichier Compressé", text_color="#64748b"); self.vd.pack(expand=True, fill="both", padx=10, pady=10)

        cp = ctk.CTkFrame(main, fg_color="#ffffff", corner_radius=10); cp.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.prog = ctk.CTkProgressBar(cp, height=10); self.prog.set(0); self.prog.pack(fill="x", padx=12, pady=(10, 4))
        lc = ctk.CTkFrame(cp, fg_color="transparent"); lc.pack(fill="x", padx=12, pady=(0, 8))
        self.lbl_st = ctk.CTkLabel(lc, text="Prêt.", text_color="#475569"); self.lbl_st.pack(side="left")
        self.lbl_chr = ctk.CTkLabel(lc, text="0.0 % | 0.0 s", font=ctk.CTkFont(weight="bold")); self.lbl_chr.pack(side="right")

        ct = ctk.CTkFrame(main, fg_color="#ffffff", corner_radius=10); ct.grid(row=4, column=0, columnspan=2, sticky="ew")
        ttk.Style().theme_use("clam")
        cols = ("#", "Algorithme", "Original", "Cible", "Obtenu .bin", "%", "Temps", "MSE", "PSNR", "SSIM", "Seuil")
        self.tree = ttk.Treeview(ct, columns=cols, show="headings", height=6)
        for c, w in zip(cols, [30, 175, 90, 85, 90, 60, 65, 70, 80, 75, 70]):
            self.tree.heading(c, text=c); self.tree.column(c, width=w, anchor="center")
        self.tree.pack(fill="x", padx=8, pady=8); self.tree.bind("<<TreeviewSelect>>", self._on_sel)

    def _kpi(self, p, col, t, v, c):
        f = ctk.CTkFrame(p, fg_color="#ffffff", corner_radius=10); f.grid(row=0, column=col, sticky="ew", padx=4)
        ctk.CTkLabel(f, text=t, font=ctk.CTkFont(size=11), text_color="#64748b").pack(padx=12, pady=(8, 0), anchor="w")
        l = ctk.CTkLabel(f, text=v, font=ctk.CTkFont(size=15, weight="bold"), text_color=c); l.pack(padx=12, pady=(0, 8), anchor="w"); return l

    def _on_pct(self, v):
        p = int(round(v)); self.var_pct.set(p); self.lbl_pct.configure(text=f"Formule : Original × {p}% / 100%")
        if self.orig_sz: self.k_cible.configure(text=f"{int(self.orig_sz * p / 100.0):,.0f} o")

    def _show(self, lbl, pil: Image.Image, attr: str):
        r = min(400 / pil.width, 230 / pil.height)
        im = ctk.CTkImage(light_image=pil, dark_image=pil, size=(max(1, int(pil.width * r)), max(1, int(pil.height * r))))
        lbl.configure(image=im, text=""); setattr(self, attr, im)

    def _clear(self, lbl, attr: str, txt: str):
        try: lbl._label.configure(image="")
        except Exception: pass
        lbl.configure(image=None, text=txt); setattr(self, attr, None)

    def _stop_lecture(self):
        if self.anim_job: self.after_cancel(self.anim_job); self.anim_job = None
        if self.cap_lecture is not None:
            try: self.cap_lecture.release()
            except Exception: pass
            self.cap_lecture = None
        self.lecteur.stop()

    def actualiser_page(self):
        demander_arret(); self._reinitialiser_interface()
        self.chemin = None; self.type_m = None; self.orig_bytes = b""; self.orig_sz = 0
        self.lbl_info.configure(text="Page actualisée. Importez un nouveau fichier (Audio, Vidéo, Image ou Texte).")
        self.lbl_st.configure(text="Prêt."); self.btn_go.configure(state="normal")

    def _reinitialiser_interface(self):
        self._stop_lecture(); self.en_cours = False; self.res_map.clear(); self.best_bin = None; self.best_nom = ""
        self.comp_media_path = None; self.fr_o = None; self.fr_d = None; self.tree.delete(*self.tree.get_children())
        self.btn_po.configure(state="disabled"); self.btn_pd.configure(state="disabled"); self.btn_sb.configure(state="disabled")
        self.k_cible.configure(text="—"); self.k_obtenu.configure(text="—"); self.k_tps.configure(text="0.0 s"); self.k_qual.configure(text="—")
        self.prog.set(0); self.lbl_chr.configure(text="0.0 % | 0.0 s")
        self._clear(self.vo, "ctk_o", "Original (100 %)"); self._clear(self.vd, "ctk_d", "Fichier Compressé"); self.update_idletasks()

    def importer(self):
        p = filedialog.askopenfilename(title="Importer un fichier (Image, Audio, Vidéo, Texte)")
        if not p: return
        demander_arret(); self._reinitialiser_interface()
        self.chemin = p; self.orig_sz = os.path.getsize(p); self.orig_bytes = open(p, "rb").read()
        self.budget_max = budget_temps_pour_taille(self.orig_sz); ext, nom = os.path.splitext(p)[1].lower(), os.path.basename(p)
        pct = self.var_pct.get(); co = int(self.orig_sz * pct / 100.0); self.k_cible.configure(text=f"{co:,.0f} o")
        if ext in EXT_IMG: self.type_m = "image"; self._show(self.vo, Image.open(p).convert("RGB"), "ctk_o")
        elif ext in EXT_AUD:
            self.type_m = "audio"; self.btn_po.configure(state="normal")
            try:
                tw, _ = preparer_wav_reference(p, tempfile.gettempdir(), duree_max=5)
                self._show(self.vo, dessiner_visuel_audio(np.frombuffer(wave.open(tw, "rb").readframes(10**8), dtype="<i2")), "ctk_o")
            except Exception: self._clear(self.vo, "ctk_o", f"🎵 Audio : {nom}")
        elif ext in EXT_VID:
            self.type_m = "video"; self.fr_o, self.fps = lire_frames_rapides(p); self.btn_po.configure(state="normal")
            if self.fr_o is not None: self._show(self.vo, Image.fromarray(self.fr_o[0]), "ctk_o")
        elif ext in EXT_TXT: self.type_m = "texte"; self._clear(self.vo, "ctk_o", self.orig_bytes[:350].decode("utf-8", errors="replace"))
        else: self.type_m = "binaire"; self._clear(self.vo, "ctk_o", f"📦 Binaire : {nom}\n({self.orig_sz:,} octets)")
        self.lbl_info.configure(text=f"{self.type_m.upper()} | {nom} | Original = {self.orig_sz:,} o | Cible ({pct}%) = {co:,.0f} o | Max {int(self.budget_max)}s")
        self.lbl_st.configure(text="Interface actualisée. Prêt à compresser.")

    def _tick_video_sync(self, lbl, attr: str):
        if self.cap_lecture is None or not self.cap_lecture.isOpened(): return
        elapsed_s = time.perf_counter() - self.t_lec_deb; fps_v = self.cap_lecture.get(cv2.CAP_PROP_FPS) or 25.0
        target = int(elapsed_s * fps_v); curr = int(self.cap_lecture.get(cv2.CAP_PROP_POS_FRAMES))
        while curr < target:
            if not self.cap_lecture.grab(): self._stop_lecture(); return
            curr += 1
        ok, bgr = self.cap_lecture.read()
        if not ok: self._stop_lecture(); return
        self._show(lbl, Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)), attr)
        self.anim_job = self.after(30, lambda: self._tick_video_sync(lbl, attr))

    def _lire(self, orig=True):
        self._stop_lecture(); cible = self.chemin if orig else self.comp_media_path
        if not cible or not os.path.exists(cible): return
        if self.type_m == "audio":
            self.lbl_st.configure(text=f"🔊 Lecture directe Audio {'ORIGINAL' if orig else 'COMPRESSÉ'}..."); self.lecteur.jouer_audio(cible)
        elif self.type_m == "video":
            self.lbl_st.configure(text=f"🎬 Lecture sur place (Image + Voix) {'ORIGINALE' if orig else 'COMPRESSÉE'}...")
            self.lecteur.jouer_audio(cible)
            if HAS_CV2:
                self.cap_lecture = cv2.VideoCapture(cible); self.t_lec_deb = time.perf_counter()
                self._tick_video_sync(self.vo if orig else self.vd, "ctk_o" if orig else "ctk_d")

    def _chrono(self):
        if not self.en_cours: return
        ec = time.perf_counter() - self.t_deb; p = min(0.99, max(0.01, max(self.p_val, ec / self.budget_max * 0.90))); self.prog.set(p)
        self.k_tps.configure(text=f"{ec:.1f} s"); self.lbl_chr.configure(text=f"{p*100:5.1f}% | {ec:.1f}s / Max {int(self.budget_max)}s | Reste ≤ {max(0.0, self.budget_max-ec):.1f}s")
        self.lbl_st.configure(text=self.st_txt); self.after(100, self._chrono)

    def _on_sel(self, _):
        s = self.tree.selection()
        if not s: return
        nom = self.tree.item(s[0], "values")[1]
        if nom in self.res_map:
            r = self.res_map[nom]; self.best_bin, self.best_nom = r["bin"], nom
            self.k_obtenu.configure(text=f"{len(self.best_bin):,} o ({r['pct']:.1f}%)"); self.k_qual.configure(text=f"{r['psnr']} / {r['ssim']}")
            if r["visu"]: self._show(self.vd, r["visu"], "ctk_d")
            if r.get("comp_path"): self.comp_media_path = r["comp_path"]; self.btn_pd.configure(state="normal")
            if self.type_m == "video" and r.get("fr") is not None: self.fr_d = r["fr"]; self.btn_pd.configure(state="normal")

    def _afficher_resultats_finaux(self, co):
        self.tree.delete(*self.tree.get_children())
        tries = sorted(self.res_map.items(), key=lambda x: (0 if (x[1]["ok"] and x[1]["tb"] <= co) else (1 if x[1]["ok"] else 2), abs(x[1]["tb"] - co), x[1]["mse"], x[1]["t"]))
        for rk, (n, r) in enumerate(tries, 1):
            self.tree.insert("", "end", values=(rk, n, f"{self.orig_sz:,}", f"{co:,.0f}", f"{len(r['bin']):,}", f"{r['pct']:.1f}%", f"{r['t']:.2f}s", f"{r['mse']:.1f}", r["psnr"], r["ssim"], "✅ OK" if r["ok"] else "⚠️ Lim"))
        if tries:
            n, r = tries[0]; self.best_bin, self.best_nom = r["bin"], n
            self.k_obtenu.configure(text=f"{len(self.best_bin):,} o ({r['pct']:.1f}%)"); self.k_qual.configure(text=f"{r['psnr']} / {r['ssim']}")
            if r["visu"]: self._show(self.vd, r["visu"], "ctk_d")
            if r.get("comp_path"): self.comp_media_path = r["comp_path"]; self.btn_pd.configure(state="normal")
            if self.type_m == "video" and r.get("fr") is not None: self.fr_d = r["fr"]; self.btn_pd.configure(state="normal")

    def lancer(self):
        if not self.chemin: return messagebox.showwarning("Attention", "Importez d'abord un fichier.")
        reset_arret(); self._stop_lecture(); self.tree.delete(*self.tree.get_children()); self.res_map.clear()
        self.k_obtenu.configure(text="⏳ ..."); self.k_qual.configure(text="⏳ ...")
        self._clear(self.vd, "ctk_d", "⏳ Traitement en cours...\nLes résultats s'afficheront à la fin.")
        self.btn_go.configure(state="disabled"); self.btn_sb.configure(state="disabled"); self.btn_pd.configure(state="disabled")
        co = int(self.orig_sz * self.var_pct.get() / 100.0); ext = os.path.splitext(self.chemin)[1].lower()
        self.budget_max = budget_temps_pour_taille(self.orig_sz); self.en_cours, self.t_deb, self.p_val, self.st_txt = True, time.perf_counter(), 0.02, "Analyse..."
        self._chrono()
        def worker():
            tmpdir = tempfile.mkdtemp(); cache = {}; deadline = self.t_deb + self.budget_max
            try:
                if self.type_m in ("texte", "binaire"): taches = lister_taches_texte()
                elif self.type_m == "image": taches = lister_taches_image(self.orig_sz)
                elif self.type_m == "audio": ref_wav, dur_a = preparer_wav_reference(self.chemin, tmpdir, deadline=deadline); taches = lister_taches_audio()
                else: dur_v = get_duree_media(self.chemin) or 1.0; taches = lister_taches_video()
                tot = max(1, len(taches))
                for idx, (nom, c1, c2) in enumerate(taches):
                    if time.perf_counter() >= deadline: break
                    self.st_txt, self.p_val = f"⏳ [{idx+1}/{tot}] {nom}...", max(self.p_val, idx / tot)
                    try:
                        if self.type_m in ("texte", "binaire"): res = executer_tache_texte(self.orig_bytes, self.type_m, ext, c1, c2, co)
                        elif self.type_m == "image": res = executer_tache_image(self.chemin, ext, c1, c2, co, self.orig_sz, tmpdir, deadline, cache)
                        elif self.type_m == "audio": res = executer_tache_audio(ref_wav, ext, c1, c2, dur_a, co, self.orig_sz, tmpdir, idx, deadline, cache)
                        else: res = executer_tache_video(self.chemin, ext, c1, c2, dur_v, co, self.orig_sz, self.fr_o, tmpdir, idx, lambda f, i=idx: setattr(self, "p_val", (i + f) / tot), deadline, cache)
                        self.res_map[nom] = res
                    except (TimeoutError, InterruptedError): break
                    except Exception: pass
                    self.p_val = (idx + 1) / tot
            except Exception: pass
            def fin():
                self.en_cours = False; duree_tot = time.perf_counter() - self.t_deb
                self.prog.set(1.0); self.btn_go.configure(state="normal")
                self._afficher_resultats_finaux(co)
                self.k_tps.configure(text=f"{duree_tot:.2f} s"); self.lbl_chr.configure(text=f"100.0% | Total : {duree_tot:.2f} s")
                if self.best_bin: self.btn_sb.configure(state="normal"); self.lbl_st.configure(text=f"✅ Terminé en {duree_tot:.2f} s • Meilleur : {self.best_nom} ({len(self.best_bin):,} o)")
                else: self.lbl_st.configure(text="Traitement interrompu ou aucun algorithme disponible.")
            self.after(0, fin)
        threading.Thread(target=worker, daemon=True).start()

    def sauver_bin(self):
        if not self.best_bin: return
        p = filedialog.asksaveasfilename(defaultextension=".bin", initialfile=f"comp_{self.var_pct.get()}pct.bin", filetypes=[("Binaire", "*.bin")])
        if p:
            open(p, "wb").write(self.best_bin)
            sz = os.path.getsize(p)
            messagebox.showinfo("OK", f"Enregistré ({self.best_nom})\nTaille exacte sur disque : {sz:,} octets (identique à Obtenu .bin)")

    def ouvrir_bin(self):
        p = filedialog.askopenfilename(title="Ouvrir & Lire un fichier compressé (.bin)", filetypes=[("Binaire", "*.bin")])
        if not p: return
        try:
            self._stop_lecture(); meta, pay = deballer_bin(open(p, "rb").read())
            ext = meta["ext"] if meta["c1"] == "BRUT" else {"PNG-8": ".png", "AVIF": ".avif", "JPEG XL": ".jxl", "DjVu": ".djvu", "Opus": ".opus", "WMA": ".wma", "AC-3": ".ac3", "AMR": ".amr", "H.265": ".mp4"}.get(meta["c1"], ".webm")
            td = tempfile.mkdtemp(); tmp_comp = os.path.join(td, f"fichier_compresse{ext}"); open(tmp_comp, "wb").write(pay)
            self.type_m = meta["t"]; self.comp_media_path = tmp_comp
            self.lbl_info.configure(text=f"📦 .BIN CHARGÉ | Type : {self.type_m.upper()} | Méthode : {meta['c1']} + {meta['c2']} | Taille : {len(pay):,} o")
            if self.type_m == "audio":
                tmp_visu = os.path.join(td, "visu.wav"); executer_commande(["ffmpeg", "-y", "-i", tmp_comp, "-t", "5", "-ac", "1", "-ar", "44100", "-sample_fmt", "s16", tmp_visu])
                self._show(self.vd, dessiner_visuel_audio(np.frombuffer(wave.open(tmp_visu, "rb").readframes(10**8), dtype="<i2"), 44100, (5, 150, 105), (13, 148, 136)), "ctk_d")
                self.btn_pd.configure(state="normal"); self._lire(orig=False)
            elif self.type_m == "video": self.btn_pd.configure(state="normal"); self._lire(orig=False)
            elif self.type_m == "image": self._show(self.vd, Image.open(tmp_comp).convert("RGB"), "ctk_d")
            elif self.type_m == "texte": self._clear(self.vd, "ctk_d", pay[:350].decode("utf-8", errors="replace"))
        except Exception as e: messagebox.showerror("Erreur", str(e))
