<p align="center">
    <img src="https://img.shields.io/badge/Python-3.8%2B-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python"/> 
    <img src="https://img.shields.io/badge/CustomTkinter-GUI-green?style=for-the-badge&logo=tkinter&logoColor=white" alt="CustomTkinter"/>
    <img src="https://img.shields.io/badge/Linux-Ubuntu-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux"/>
    <img src="https://img.shields.io/badge/Compression-Avec%20%26%20Sans%20Perte-orange?style=for-the-badge" alt="Compression"/>
</p>

<p align="center">
    <img src="assets/CaptureprojetRED.png" alt="Aperçu de CompressionDeDonnees">
</p>

## Description

<mark>CompressionDeDonnees</mark> est une application de bureau sous **Linux** conçue pour la **compression de données avec perte et sans perte** sur tout type de fichier (**Texte, Image, Audio, Vidéo et Binaire**).  
Réalisée par **TATIANA Marie Angèle** (M2 – GL, Matricule **7068**), elle détecte automatiquement le type du fichier importé, applique les meilleurs algorithmes et combinaisons adaptés pour viser la formule cible (`Taille_Originale × 30% / 100%`), et enregistre le résultat dans un fichier binaire unifié `.bin`.

## Fonctionnalités

- [x] **Compression avec perte contrôlée :**
  - **Image & Vidéo** (`JPEG XL`, `AVIF`, `PNG-8`, `DjVu`, `H.265`, `VP9`, `VP8`) avec garantie **`0.95 ≤ SSIM < 1`**.
  - **Audio** (`Opus`, `AC-3`, `WMA`, `AMR`) avec alignement FFT du délai codec et garantie **`PSNR ≥ 35 dB`**.
- [x] **Compression sans perte & hybride :** `Brotli`, `XZ (LZMA2)`, `Bzip2`, `7-Zip`, `LZ4` et combinaisons (`LZ4 + XZ`, `Bzip2 + Brotli`, `PNG-8 + Brotli`, `Opus + LZ4`, `H.265 + LZ4`).
- [x] **Actualisation automatique :** remise à zéro complète de l'interface avant chaque nouvelle importation.
- [x] **Formule de cible précise :** calcul en direct de `Original × 30% / 100%` (ajustable).
- [x] **Performance vidéo :** barre de progression FFmpeg en temps réel, chronomètre logique et plafond d'exécution à **65 secondes max**.
- [x] **Visualisation & Écoute :** affichage du spectre des fréquences FFT pour l'audio, lecteur audio natif Linux (`paplay`/`aplay`/`ffplay`) et lecteur vidéo animé.
- [x] **Conteneur binaire `.bin` :** enregistrement et décompression complète depuis le `.bin` avec vérification **SHA-256** pour les fichiers sans perte.
- [x] **Architecture modulaire multi-thread** pour éviter tout blocage de l'interface.

## Clonage du dépôt (Dépôt Privé)

Ce dépôt étant **privé**, l'utilisateur invité (collaborateur sur GitHub) doit s'authentifier via un **Personal Access Token (PAT)** ou une **clé SSH** pour le cloner :

```sh
# Option 1 : Via HTTPS (saisissez votre identifiant GitHub et votre Personal Access Token comme mot de passe)
git clone https://github.com/TatianaAngele/CompressPro.git

# Option 2 : Via SSH (recommandé si votre clé SSH est associée à votre compte GitHub)
git clone git@github.com:TatianaAngele/CompressPro.git