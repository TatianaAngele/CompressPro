<p align="center">
    <img src="https://img.shields.io/badge/Python-3.12.0-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12.0"/> 
    <img src="https://img.shields.io/badge/Ubuntu-Linux-E95420?style=for-the-badge&logo=ubuntu&logoColor=white" alt="Ubuntu Linux"/>
    <img src="https://img.shields.io/badge/CustomTkinter-GUI-green?style=for-the-badge&logo=tkinter&logoColor=white" alt="CustomTkinter"/>
    <img src="https://img.shields.io/badge/Compression-Avec%20%26%20Sans%20Perte-orange?style=for-the-badge" alt="Compression"/>
</p>

<p align="center">
    <img src="assets/CaptureprojetRED.png" alt="Aperçu de CompressPro">
</p>

## Description

<mark>CompressPro</mark> est une application de bureau sous **Ubuntu Linux** (développée avec **Python 3.12.0**) dédiée à la **compression de données avec perte et sans perte** pour tout type de fichier (**Texte, Image [`.jpg`, `.png`, `.tif`...], Audio, Vidéo et Binaire**).  
Elle applique la formule exacte **`Taille_Cible = int(Taille_Originale × 30% / 100%)`** pour obtenir une taille exacte en fichier binaire **`.bin`**, tout en respectant les seuils **`0.95 ≤ SSIM < 1`** (Image/Vidéo) et **`PSNR ≥ 35 dB`** (Audio).

## Fonctionnalités

- [x] **Formule exacte appliquée au `.bin` :** le fichier `.bin` enregistré correspond à l'octet près à `int(Taille_Originale × 30% / 100%)` (ajustable via le curseur).
- [x] **Compression avec perte contrôlée :**
  - **Image** (`JPEG XL`, `AVIF`, `PNG-8`, `DjVu`) : support complet dont `.tif`/`.tiff`, avec `0.95 ≤ SSIM < 1`.
  - **Audio** (`Opus CBR`, `AC-3`, `WMA`, `AMR`) : évaluation à 48 kHz + alignement FFT et objectif `PSNR ≥ 35 dB`.
  - **Vidéo** (`H.265 + AAC`, `VP9 + Opus`, `VP8 + Opus`) : compression simultanée de l'image et de la voix, avec `0.95 ≤ SSIM < 1`.
- [x] **Compression sans perte rapide (Texte & Binaire) :** `Brotli`, `XZ (LZMA2)`, `Bzip2`, `7-Zip`, `LZ4 + XZ`, `Bzip2 + Brotli` avec vérification **SHA-256**.
- [x] **Affichage synchronisé :** pendant l'exécution, seul le chronomètre global (haut et bas) avance en direct (plafond **≤ 35s** si ≤ 5 Mo, **≤ 70s** si > 5 Mo) ; tous les résultats finaux s'affichent à l'arrêt.
- [x] **Lecture sur place du fichier compressé :** lecture directe Audio & Vidéo (image + voix) via `ffplay` et `OpenCV`.
- [x] **Actualisation complète :** bouton `🔄 Actualiser / Réinitialiser` et remise à zéro automatique avant chaque importation.

## Bibliothèques et outils utilisés (à installer)

### 1. Dépendances système Linux (Ubuntu / Debian)
| Outil / Paquet | Rôle dans le projet |
| :--- | :--- |
| `python3` (3.12.0), `python3-venv` | Interpréteur Python et création de l'environnement virtuel |
| `python3-tk` | Base graphique Tkinter requise par CustomTkinter |
| `ffmpeg` (`ffmpeg`, `ffprobe`, `ffplay`) | Compression Audio/Vidéo/AVIF et lecture directe du son/vidéo compressé |
| `libsndfile1` | Décodage audio système pour `librosa` et `soundfile` |
| `libjxl-tools` (`cjxl`, `djxl`) | Compression et décompression **JPEG XL** |
| `djvulibre-bin` (`cpaldjvu`, `ddjvu`) | Compression et décompression **DjVu** |
| `p7zip-full` | Support système 7-Zip |

### 2. Bibliothèques Python (`requirements.txt`)
| Bibliothèque Python | Version min. | Rôle dans le projet |
| :--- | :--- | :--- |
| `customtkinter` | `>= 5.2.0` | Interface graphique moderne (Mode Clair) |
| `pillow` (`PIL`) | `>= 10.0.0` | Lecture/affichage d'images (`.jpg`, `.png`, `.tif`...), `PNG-8`, spectre audio |
| `numpy` | `>= 1.24.0` | Calculs matriciels, transformée FFT, MSE et PSNR |
| `scikit-image` | `>= 0.21.0` | Calcul de l'indice **SSIM** |
| `opencv-python` (`cv2`) | `>= 4.8.0` | Extraction des frames et lecture vidéo synchronisée |
| `brotli` | `>= 1.1.0` | Compression sans perte **Brotli** |
| `lz4` | `>= 4.3.0` | Compression ultra-rapide **LZ4** |
| `py7zr` | `>= 0.20.0` | Compression sans perte **7-Zip** |
| `librosa` | `>= 0.10.0` | Traitement et lecture audio |
| `soundfile` | `>= 0.12.0` | Lecture/écriture audio |

*(Les modules `tkinter`, `lzma`, `bz2`, `wave`, `hashlib`, `json`, `struct`, `threading` et `subprocess` sont intégrés à la bibliothèque standard de Python 3.12.)*

## Clonage et Installation (Ubuntu Linux • Python 3.12.0)

> **Dépôt privé :** L'utilisateur invité (*Settings → Collaborators* sur GitHub) doit s'authentifier avec un **Personal Access Token (PAT)** en HTTPS ou une **clé SSH**.

```sh
# 1. Cloner le dépôt
git clone https://github.com/TatianaAngele/CompressPro.git
cd CompressPro/

# 2. Installer les dépendances système Linux
sudo apt update
sudo apt install -y python3-venv python3-tk ffmpeg libsndfile1 p7zip-full libjxl-tools djvulibre-bin

# 3. Créer l'environnement virtuel et installer les bibliothèques Python
python3 -m venv env
source env/bin/activate
pip install -r requirements.txt

# 4. Lancer l'application
python3 main.py

Structure du projet
Raw
CompressPro/
│
├── assets/
│   └── CaptureprojetRED.png          # Capture d'écran pour README.md
├── core/
│   ├── __init__.py
│   ├── algo_audio.py                 # Algorithmes Audio (Opus CBR, AC-3, WMA, AMR, FFT)
│   ├── algo_image.py                 # Algorithmes Image (JPEG XL, AVIF, PNG-8, DjVu)
│   ├── algo_texte.py                 # Algorithmes Texte & Binaire (Brotli, XZ, Bzip2, 7-Zip, LZ4)
│   ├── algo_video.py                 # Algorithmes Vidéo (H.265 + AAC, VP9 + Opus, VP8 + Opus)
│   └── utils.py                      # FFmpeg progress, budget temps, MSE/PSNR/SSIM, .bin exact, lecteur ffplay
├── ui/
│   ├── __init__.py
│   └── interface.py                  # Interface graphique CustomTkinter (Mode Clair)
├── .gitignore                        # Fichiers ignorés par Git (env/, __pycache__/, *.bin)
├── main.py                           # Point d'entrée unique de l'application
├── Rapport_CompressPro (1).pdf       # Rapport PDF du projet
├── README.md                         # Documentation complète
└── requirements.txt                  # Liste des bibliothèques Python