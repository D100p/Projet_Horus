<import os, smtplib, subprocess
from datetime import datetime
from email.message import EmailMessage
from getpass import getpass
import json
import mimetypes

mail = "ymig66048@gmail.com"
mdp = "rlga wmnl owbi yxmg"

# Récupération de la localisation GPS
try:
    commande = """timeout 10s gpspipe -w | jq -c --unbuffered 'select(.class=="TPV" and .mode>=2 and .lat!=null and .lon!=null)' | head -n 1"""

    resultat = subprocess.run(
        commande,
        shell=True,
        capture_output=True,
        text=True,
        timeout=12
    )

    if resultat.stdout.strip():
        gps = json.loads(resultat.stdout)
        latitude = gps["lat"]
        longitude = gps["lon"]
        localisation = (latitude, longitude)
        print("Localisation GPS :", localisation)
    else:
        localisation = "N/A"
        print("ERREUR GPS : aucune position detectee.")

except Exception as e:
    localisation = "N/A"
    print("ERREUR GPS :", e)

# Date et heure
now = datetime.now()

# Création du dossier photos
os.makedirs(os.path.expanduser("~/photos"), exist_ok=True)

f = os.path.expanduser(f"~/photos/{now:%Y%m%d_%H%M%S}.jpg")

# Prise de photo
subprocess.run(["rpicam-still", "-o", f, "--nopreview"], check=True)

# Création du mail
m = EmailMessage()
m["Subject"] = f"{now:%d/%m/%Y %H:%M:%S}"
m["From"], m["To"] = mail, mail

m.set_content(
    f"Nombre de victimes : 0\n"
    f"Etat : en_attente\n"
    f"Heure : {now:%H:%M:%S}\n"
    f"Localisation : {localisation}"
)

# Ajout de la photo
m.add_attachment(
    open(f, "rb").read(),
    maintype="image",
    subtype="jpeg",
    filename=f"photo_{now:%H-%M-%S}.jpg",
)

# Données des victimes
donnees_victimes = {
    'Nombre de victimes': 0,
    'Etat': 'en_attente',
    'Heure': now.strftime('%H-%M-%S'),
    'Localisation': localisation
}

# Création du dossier JSON
os.makedirs("gestion_donnees/mail", exist_ok=True)

# Enregistrement du fichier JSON
with open("gestion_donnees/mail/victimes.json", 'w') as file:
    json.dump(donnees_victimes, file, indent=4)

# Ajout du JSON au mail
with open("gestion_donnees/mail/victimes.json", "r") as file:
    data = json.load(file)
    data = json.dumps(data, indent=4, ensure_ascii=False).encode("utf-8")
    m.add_attachment(
        data,
        maintype="application",
        subtype="json",
        filename="victimes.json"
    )

# Envoi du mail
with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
    s.login(mail, mdp)
    s.send_message(m)

print("Mail envoye avec succes !")
