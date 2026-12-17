# Projet Horus — Détection de victimes par drone (Raspberry Pi 5)

Système de détection de personnes en détresse depuis un drone, avec envoi d'alertes
par mail (photo + données GPS) et interface de suivi des victimes secourues.

Le projet utilise **YOLO** (YOLO26n / YOLOv8n) pour détecter les personnes depuis
la caméra du drone, un **GPS** pour géolocaliser chaque victime, et un système de
**mail automatique** pour transmettre les alertes en temps réel.

---

## Structure du projet

```
Projet_Horus/
├── README.md                  ← ce fichier
├── .gitignore                 ← vidéos et fichiers sensibles ignorés
├── CAO                        ← lien vers la CAO du support drone (Onshape)
├── models/                    ← modèles YOLO partagés (.onnx, .pt)
├── yolo_pi/                   ← bibliothèque de détection (caméra, inférence, NMS…)
├── requirements.txt           ← dépendances Python de base (PC)
├── requirements-pi.txt        ← dépendances pour le Raspberry Pi (CSI)
├── requirements-export.txt    ← dépendances pour exporter les modèles (PC avec GPU)
│
├── rpi5/                      ══ CODE EMBARQUÉ SUR LE RASPBERRY PI 5 ══
│   ├── drone_victimes.py      ← programme principal (détection + victimes + mail)
│   ├── main.py                ← version simplifiée (alerte basique)
│   ├── alert.py               ← envoi de mail + upload Google Drive
│   ├── config.json            ← identifiants mail et Drive (ignoré par git)
│   ├── filter.py              ← filtre "personnes" (classe 0 COCO)
│   ├── victims/               ← suivi des victimes (GPS, visuel, photo, mail)
│   ├── yolo_pi/               ← copie locale de la bibliothèque de détection
│   ├── models/                ← modèles locaux pour le Pi
│   ├── mail/mail_config.json  ← identifiants mail (ignoré par git)
│   ├── deploy/                ← service systemd (démarrage auto au boot)
│   ├── requirements.txt       ← pip install sur le Pi
│   └── README.md              ← doc détaillée du dossier rpi5
│
├── simulation/                ══ TESTS SUR ORDINATEUR (PC / Mac) ══
│   ├── demo_webcam.py         ← démo temps réel avec webcam (émulation Pi 5)
│   ├── demo_video.py          ← démo sur fichier vidéo MP4
│   ├── detect.py              ← détection console (sans fenêtre)
│   ├── benchmark.py           ← mesure des FPS et latence
│   ├── check_camera.py        ← test de la caméra
│   ├── train.py               ← fine-tuning YOLO sur dataset HERIDAL
│   ├── train_monitor.py       ← monitoring TensorBoard de l'entraînement
│   ├── enhance_detection.py   ← fusion des détections (rotations)
│   ├── enhance_detection_v2.py ← version optimisée (threads parallèles)
│   ├── filter.py              ← filtre "personnes"
│   ├── photo_mail.py          ← test d'envoi de mail avec photo + GPS
│   └── pi_profile.json        ← profil de performance mesuré sur le Pi
│
└── gestion_donnees/           ══ GESTION DES VICTIMES (application + mail) ══
    ├── appli/
    │   ├── appli_victime.py   ← interface graphique de suivi des victimes
    │   └── img/               ← icônes de l'application
    └── mail/
        ├── mail.py            ← extraction des pièces jointes d'un mail (.eml)
        ├── envoi_mail.py      ← envoi de mail avec photo + JSON
        └── connexion_mail.py  ← connexion IMAP et téléchargement des mails
```

---

## Deux modes d'utilisation

| Mode | Dossier | Matériel | Usage |
|---|---|---|---|
| **Sur le drone (RPi5)** | `rpi5/` | Raspberry Pi 5 + caméra CSI + GPS | Détection embarquée, alertes mail automatiques |
| **Sur ordinateur (test)** | `simulation/` | PC / Mac + webcam | Développement, tests, démos avec émulation Pi 5 |
| **Suivi des victimes** | `gestion_donnees/` | N'importe quel PC | Interface graphique de gestion des alertes reçues |

---

## 1. Utilisation sur ordinateur (tests et développement)

### Installation

```bash
# Créer un environnement virtuel
python3 -m venv .venv
source .venv/bin/activate        # Linux/Mac
# .\.venv\Scripts\activate.bat   # Windows

# Installer les dépendances
pip install -r requirements.txt

# Pour afficher les fenêtres vidéo (remplace opencv-headless)
pip uninstall -y opencv-python-headless
pip install opencv-python
```

### Lancer une démo avec la webcam

```bash
cd simulation/
python demo_webcam.py                          # émulation Pi 5 (par défaut)
python demo_webcam.py --no-pi                  # pleine vitesse du PC
python demo_webcam.py --pi-profile pi_profile.json   # avec tes vraies mesures Pi
python demo_webcam.py --models ../models/yolo26n_640.onnx ../models/yolo26n_320.onnx
```

**Contrôles clavier :** `m` = changer de modèle · `p` = activer/désactiver émulation Pi · `s` = capture d'écran · `q` = quitter

### Lancer une démo sur une vidéo

```bash
cd simulation/
python demo_video.py --video ma_video.mp4           # émulation Pi 5
python demo_video.py --video ma_video.mp4 --no-pi   # pleine vitesse
python demo_video.py --video ma_video.mp4 --loop   # boucle infinie
```

**Contrôles :** `espace` = pause · `m` = modèle · `p` = mode Pi · `s` = capture · `q` = quitter

### Détection console (sans fenêtre)

```bash
cd simulation/
python detect.py --model ../models/yolo26n_640.onnx --camera 0
python detect.py --model ../models/yolo26n_320.onnx --conf 0.4 --save-dir out
```

### Benchmark (mesurer les performances)

```bash
cd simulation/
python benchmark.py --model ../models/yolo26n_640.onnx --source image
python benchmark.py --model ../models/yolo26n_320.onnx --source camera
# Sur le Pi, enregistrer le profil pour l'émulation :
python benchmark.py --model ../models/yolo26n_640.onnx --save-profile pi_profile.json
```

### Entraîner un modèle personnalisé (fine-tuning HERIDAL)

```bash
# Sur PC avec GPU (ou Google Colab)
cd simulation/
pip install -r ../requirements-export.txt
python train.py --data "Heridal Human Detection.v14i.yolo26/data.yaml" \
    --model ../models/yolo26n.pt --epochs 100 --name heridal
```

---

## 2. Utilisation sur le Raspberry Pi 5 (drone)

### Installation sur le Pi

```bash
# Paquets système
sudo apt install -y python3-picamera2 python3-opencv python3-numpy python3-pil \
    gpsd gpsd-clients jq rclone

# Environnement virtuel avec accès aux paquets système
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r rpi5/requirements.txt

# Vérifier la caméra
cd rpi5/
python check_camera.py
```

### Configuration du mail (obligatoire pour les alertes)

Crée le fichier `rpi5/mail/mail_config.json` (ignoré par git) :

```json
{
  "user": "ton_email@gmail.com",
  "password": "mot_de_passe_application",
  "to": "destinataire@gmail.com"
}
```

> Le mot de passe doit être un **mot de passe d'application** Google (pas le mot de passe du compte).
> Voir : [https://myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)

### Lancer le programme embarqué

```bash
cd rpi5/
source .venv/bin/activate

# Programme complet (recommandé) : détection + GPS + mail pour chaque nouvelle victime
python drone_victimes.py --gps /dev/serial0 --gps-configure --agl 30

# Version simplifiée : alerte mail + Drive quand une nouvelle personne apparaît
python main.py --model models/yolo26n_320.onnx --conf 0.35

# Test sur PC avec une vidéo (sans GPS)
python drone_victimes.py --camera video_test.mp4 --gps none --max-frames 300
```

### Démarrage automatique au boot (systemd)

```bash
cd rpi5/
sudo bash deploy/install_service.sh
journalctl -u drone-victimes -f    # voir les logs en direct
```

---

## 3. Fonctionnement des alertes mail

Quand le drone détecte une **nouvelle victime** :

```
Caméra → YOLO détecte une personne → GPS donne la position →
    → Photo annotée sauvegardée (EXIF date + GPS)
    → JSON de la détection créé :
        {
          "Nombre de victimes": 1,
          "Localisation": [48.8520570, 2.3522000],
          "Heure": "2025-12-17-14-03-22",
          "Etat": "en_attente"
        }
    → Mail envoyé avec la photo + le JSON en pièces jointes
    → Dossier uploadé sur Google Drive (si rclone configuré)
```

**Format du mail reçu :**
- **Objet** : date et heure de la détection
- **Corps** : nombre de victimes, état, localisation GPS (avec lien Google Maps)
- **Pièces jointes** : `photo_HH-MM-SS.png` + `victimes.json`

**Côté réception**, le mail peut être :
- Lu directement dans la boîte mail
- Extrait automatiquement avec `gestion_donnees/mail/mail.py` (décompresse un .eml)
- Visualisé dans l'application `gestion_donnees/appli/appli_victime.py`

---

## 4. Application de suivi des victimes (`gestion_donnees/`)

Interface graphique (Tkinter) pour visualiser les alertes reçues :

```bash
cd gestion_donnees/appli/
python appli_victime.py                    # lit le dossier image_victime/ à côté
python appli_victime.py /chemin/vers/dossier # un autre dossier d'images
```

**Fonctionnalités :**
- Miniatures des photos avec données EXIF (date, GPS)
- Deux onglets : **En attente** / **Secourues**
- Bouton « Victimes secourues » pour marquer une victime comme prise en charge
- Tri par urgence (ancienneté de la détection)
- Rafraîchissement automatique toutes les 30 secondes
- Clic sur le GPS → ouvre Google Maps

**Dépendance :** `pip install Pillow`

---

## 5. Gestion des mails (`gestion_donnees/mail/`)

| Script | Rôle |
|---|---|
| `mail.py` | Extrait les pièces jointes d'un fichier .eml dans un dossier |
| `envoi_mail.py` | Envoie un mail avec photo + JSON (test manuel) |
| `connexion_mail.py` | Se connecte à la boîte IMAP et télécharge les pièces jointes |

```bash
# Extraire un mail reçu (.eml) dans un dossier
python gestion_donnees/mail/mail.py -d mon_dossier mail_recu.eml

# Tester l'envoi d'un mail
python gestion_donnees/mail/envoi_mail.py
```

---

## 6. Modèles disponibles (`models/`)

| Modèle | Taille | Usage |
|---|---|---|
| `yolo26n_640.onnx` | 640×640 | Précision max (défaut Pi) |
| `yolo26n_320.onnx` | 320×320 | Rapide (objets proches) |
| `yolov8n_640.onnx` | 640×640 | Alternative YOLOv8n |
| `heridal_v1_640.onnx` | 640×640 | Fine-tuné HERIDAL (personnes vues de drone) |
| `*_ncnn_model_*/` | NCNN | Backend NCNN (plus rapide sur ARM) |

Pour exporter un nouveau modèle : voir `simulation/train.py` et `requirements-export.txt`.

---

## 7. Flux de données complet

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐     ┌──────────────┐
│  Drone RPi5 │────→│  Détection    │────→│  Nouvelle       │────→│  Mail avec   │
│  + caméra   │     │  YOLO + GPS   │     │  victime détectée│     │  photo + GPS │
│  + GPS      │     │              │     │                 │     │              │
└─────────────┘     └──────────────┘     └─────────────────┘     └──────┬───────┘
                                                                           │
                              ┌────────────────────────────────────────────┘
                              ▼
                    ┌─────────────────┐     ┌──────────────────────────┐
                    │  Boîte mail     │────→│  appli_victime.py        │
                    │  (réception)   │     │  (suivi En attente /     │
                    └─────────────────┘     │   Secourues)             │
                                            └──────────────────────────┘
```

---

## Licence et crédits

- Dataset HERIDAL : [Roboflow](https://universe.roboflow.com/drone-internship/heridal-human-detection) (CC BY 4.0)
- YOLO : [Ultralytics](https://github.com/ultralytics/ultralytics)
