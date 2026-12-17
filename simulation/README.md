# Simulation — Tests sur ordinateur (PC / Mac)

Tous les scripts pour développer et tester le projet **sans Raspberry Pi**,
avec émulation des performances du Pi 5.

## Installation

```bash
# Depuis la racine du projet
python3 -m venv .venv
source .venv/bin/activate          # Linux/Mac  |  .\.venv\Scripts\activate.bat  # Windows
pip install -r requirements.txt

# Pour les fenêtres vidéo (remplace opencv-headless)
pip uninstall -y opencv-python-headless && pip install opencv-python
```

## Scripts

| Script | Description | Exemple |
|---|---|---|
| `demo_webcam.py` | Démo temps réel webcam avec émulation Pi 5 | `python demo_webcam.py` |
| `demo_video.py` | Démo sur fichier vidéo MP4 | `python demo_video.py --video ma_video.mp4` |
| `detect.py` | Détection console (sans fenêtre) | `python detect.py --model ../models/yolo26n_640.onnx` |
| `benchmark.py` | Mesure FPS / latence | `python benchmark.py --model ../models/yolo26n_640.onnx` |
| `check_camera.py` | Test de la caméra | `python check_camera.py` |
| `train.py` | Fine-tuning YOLO (HERIDAL) | `python train.py --data ... --model ../models/yolo26n.pt` |
| `train_monitor.py` | Monitoring TensorBoard | `tensorboard --logdir runs/tensorboard` |
| `photo_mail.py` | Test envoi mail photo + GPS | `python photo_mail.py` |
| `enhance_detection.py` / `_v2.py` | Fusion détections multi-rotations | (importés par les démos) |
| `filter.py` | Filtre "personnes" (classe 0) | (importé par les démos) |

## Émulation du Pi 5

Les démos (`demo_webcam.py`, `demo_video.py`) brident l'ordinateur comme un Pi 5 :
4 threads, 8 Go RAM max, et cadence d'images du Pi.

```bash
python demo_webcam.py --no-pi                        # pleine vitesse du PC
python demo_webcam.py --pi-profile pi_profile.json   # avec tes vraies mesures Pi
# (générer pi_profile.json sur le Pi avec benchmark.py --save-profile)
```

## Contrôles clavier (dans les fenêtres OpenCV)

| Touche | Action |
|---|---|
| `m` | Changer de modèle (640 ↔ 320) |
| `p` | Activer / désactiver l'émulation Pi |
| `s` | Capture d'écran dans `captures/` |
| `espace` | Pause (demo_video) |
| `q` / Échap | Quitter |
