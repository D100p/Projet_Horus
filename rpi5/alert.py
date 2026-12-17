#!/usr/bin/env python3
"""Alerte Horus (Raspberry Pi 5) : quand une nouvelle personne est détectée,
prend une photo, écrit un JSON (GPS + infos, cf photo_mail.py), envoie un mail
(photo + JSON en pièces jointes) et upload le dossier sur le Google Drive.

Le dossier créé est : image_victime/<AAAAMMJJ_HHMMSS>/photo.jpg + donnees.json
— même arborescence que ce que lit gestion_donnees/appli/appli_victime.py.

Upload Drive : via `rclone copy` (voir README.md pour la config du remote "gdrive").
Si rclone n'est pas installé, l'alerte continue en local (mail + dossier local).

Le JSON est au format attendu par appli_victime.py :
    Heure        : "AAAA-MM-JJ-HH-MM-SS"
    Localisation : [lat, lon] ou "N/A"
"""

import json
import shutil
import smtplib
import subprocess
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import cv2


def get_gps() -> tuple[float, float] | str:
    """Localisation GPS via gpspipe (GPS USB + gpsd), comme dans photo_mail.py."""
    commande = ("timeout 10s gpspipe -w | jq -c --unbuffered "
                "'select(.class==\"TPV\" and .mode>=2 and .lat!=null and .lon!=null)' "
                "| head -n 1")
    try:
        resultat = subprocess.run(commande, shell=True, capture_output=True,
                                  text=True, timeout=12)
        if resultat.stdout.strip():
            gps = json.loads(resultat.stdout)
            return (gps["lat"], gps["lon"])
        print("ERREUR GPS : aucune position detectee.")
    except Exception as e:
        print("ERREUR GPS :", e)
    return "N/A"


def _envoyer_mail(photo: Path, json_path: Path, data: dict, now: datetime, cfg: dict) -> bool:
    """Mail avec la photo et le JSON en pièces jointes (code repris de photo_mail.py)."""
    m = EmailMessage()
    m["Subject"] = f"{now:%d/%m/%Y %H:%M:%S}"
    m["From"], m["To"] = cfg["mail"], cfg["mail"]

    localisation = data["Localisation"]
    m.set_content(
        f"Nombre de victimes : {data['Nombre de victimes']}\n"
        f"Etat : {data['Etat']}\n"
        f"Heure : {now:%H:%M:%S}\n"
        f"Localisation : {localisation}"
    )

    m.add_attachment(
        open(photo, "rb").read(),
        maintype="image",
        subtype="jpeg",
        filename=f"photo_{now:%H-%M-%S}.jpg",
    )

    with open(json_path, "r", encoding="utf-8") as file:
        data_json = json.dumps(json.load(file), indent=4, ensure_ascii=False).encode("utf-8")
    m.add_attachment(
        data_json,
        maintype="application",
        subtype="json",
        filename="donnees.json",
    )

    with smtplib.SMTP_SSL(cfg["smtp_host"], int(cfg["smtp_port"])) as s:
        s.login(cfg["mail"], cfg["mail_password"])
        s.send_message(m)
    return True


def _upload_drive(dossier: Path, cfg: dict) -> bool:
    """Upload du dossier d'alerte sur le Google Drive avec rclone."""
    if shutil.which("rclone") is None:
        print("rclone non installé : upload Drive ignoré (dossier local conservé). "
              "Voir README.md pour la configuration.")
        return False
    cible = f"{cfg['drive_remote']}:{cfg['drive_dossier']}/{dossier.name}"
    resultat = subprocess.run(
        ["rclone", "copy", str(dossier), cible],
        capture_output=True, text=True, timeout=120,
    )
    if resultat.returncode != 0:
        print("ERREUR rclone :", resultat.stderr.strip())
        return False
    print(f"Upload Drive OK : {cible}")
    return True


def alert(frame, nb_victimes: int, cfg: dict) -> Path | None:
    """Crée le dossier d'alerte (photo + JSON), envoie le mail, upload le Drive.

    Ne lève jamais d'exception : une alerte qui échoue ne doit pas tuer la boucle
    de détection. Renvoie le dossier créé, ou None en cas d'échec total.
    """
    try:
        now = datetime.now()
        ts = now.strftime("%Y%m%d_%H%M%S")
        dossier = Path(cfg.get("dossier_local", "image_victime")) / ts
        dossier.mkdir(parents=True, exist_ok=True)

        photo = dossier / "photo.jpg"
        cv2.imwrite(str(photo), frame)

        localisation = get_gps()
        print("Localisation GPS :", localisation)

        donnees = {
            "Nombre de victimes": nb_victimes,
            "Etat": "en_attente",
            "Heure": now.strftime("%Y-%m-%d-%H-%M-%S"),
            "Localisation": list(localisation) if isinstance(localisation, tuple) else localisation,
        }
        json_path = dossier / "donnees.json"
        with open(json_path, "w", encoding="utf-8") as file:
            json.dump(donnees, file, indent=4, ensure_ascii=False)

        try:
            _envoyer_mail(photo, json_path, donnees, now, cfg)
            print("Mail envoye avec succes !")
        except Exception as e:
            print("ERREUR envoi mail :", e)

        _upload_drive(dossier, cfg)
        print(f"Alerte enregistrée : {dossier}")
        return dossier
    except Exception as e:
        print("ERREUR alerte :", e)
        return None
