# rpi5 — Programme embarqué du drone (Raspberry Pi 5)

Détection de victimes depuis le drone : caméra → YOLO → suivi + GPS + test visuel
→ **photo + mail UNIQUEMENT pour chaque NOUVELLE victime** (une victime déjà vue
n'est jamais renvoyée).

## Deux programmes disponibles

| Programme | Description | Quand l'utiliser |
|---|---|---|
| `drone_victimes.py` | **Programme complet** (recommandé) : YOLOv8n + Hailo-8, GPS ATGM336H, suivi, photos EXIF, mail, reprise après crash | En vol, avec systemd au boot |
| `main.py` | Version simplifiée : YOLO26n, alerte mail + Drive sur nouvelle personne | Tests rapides, sans GPS complexe |

## Contenu

```
rpi5/
├── drone_victimes.py          ← programme principal complet (systemd)
├── main.py                    ← version simplifiée (alerte basique)
├── alert.py                   ← photo + JSON + mail + upload Drive (pour main.py)
├── config.json                ← credentials mail + Drive (ignoré par git)
├── filter.py                  ← ne garde que les personnes (classe 0 COCO)
├── enhance_detection.py       ← fusion des détections sur rotations 45°
├── victims/                   ← suivi des victimes (GPS, visuel, photo, mail)
│   ├── registry.py            décision : test GPS puis test visuel
│   ├── matcher.py             test visuel (recalage SIFT)
│   ├── tracker.py / motion.py  suivi image à image
│   ├── geo.py / gps.py        géoréférencement + lecture NMEA (ATGM336H)
│   ├── pipeline.py            assemblage
│   ├── photosend.py           photo PNG + mail à chaque nouvelle victime
│   └── output.py / config.py  écritures (victimes.json, csv, EXIF) / réglages
├── yolo_pi/                   ← bibliothèque détection (copie locale)
├── models/                    ← modèles locaux (yolov8n_640.onnx, yolo26n_*)
├── mail/mail_config.json      ← identifiants mail (ignoré par git)
├── deploy/                    ← service systemd (démarrage auto au boot)
└── requirements.txt           ← pip install sur le Pi
```

## Installation sur le Raspberry Pi 5

```bash
# Paquets système
sudo apt install -y python3-picamera2 python3-opencv python3-numpy python3-pil \
    gpsd gpsd-clients jq rclone

# Venv avec accès aux paquets apt
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configurer le mail (obligatoire pour les alertes)
# Éditer mail/mail_config.json avec tes identifiants

# Démarrage automatique au boot
sudo bash deploy/install_service.sh
journalctl -u drone-victimes -f     # logs en direct
```

## Lancement manuel

```bash
source .venv/bin/activate

# Programme complet (recommandé)
python drone_victimes.py --gps /dev/serial0 --gps-configure --agl 30

# Version simplifiée
python main.py --model models/yolo26n_320.onnx --conf 0.35

# Test sans GPS, sur une vidéo
python drone_victimes.py --camera video_test.mp4 --gps none --max-frames 300
```

## Format du mail envoyé

```json
{
  "Nombre de victimes": 1,
  "Localisation": [48.8520570, 2.3522000],
  "Heure": "2025-12-17-14-03-22",
  "Etat": "en_attente"
}
```

Le mail contient la photo annotée `photo_<HH>_<MM>_<SS>.png` (EXIF date + GPS)
et le JSON `victimes.json` en pièces jointes. `Etat` passe à `"secouru"` depuis
l'application `gestion_donnees/appli/appli_victime.py`.

## Sorties produites (sur la carte SD)

- `gestion_donnees/appli/image_victime/victime_<id>_<date>/` : photo + victimes.json
- `gestion_donnees/appli/image_victime/victimes.json` : liste complète (reprise après redémarrage)
- `gestion_donnees/appli/image_victime/victimes.csv` : une ligne par victime
- `logs/` : journal du programme + journal NMEA du GPS
