# projet_info_MI_7A
Projet de Tue Nghi NGUYEN, Kaba SAVANE, Elisa JIANG et Egor BALTAGA

Nom du projet : Anomalify

## Le projet
Un boîtier (Raspberry Pi + capteurs Grove) surveille une pièce : luminosité, son, température et mouvement.
Au démarrage il mesure l'environnement « normal » pendant 30 secondes (calibration).
Ensuite, chaque mesure qui s'écarte trop de cette référence est une **anomalie**.
Si plusieurs types d'anomalies différents arrivent en peu de temps (par défaut 2 types en 10 secondes),
le boîtier déclenche une **alarme** : la LED et le buzzer clignotent et l'écran affiche « ALERTE ».

Toutes les mesures sont enregistrées dans la base `surveillance.db` et visibles sur le site web.

Le boîtier fait tourner **deux programmes** qui partagent la même base de données :
- `surveillance.py` écrit les mesures, les alarmes et l'état actuel (table `Etat`) ;
- `api.py` lit la base et répond au site. Quand on clique sur « Couper l'alarme »,
  il ajoute une ligne dans la table `Commandes`, que `surveillance.py` lit à chaque tour.

## Organisation
```
schema.sql          les tables de la base de données
surveillance.db     la base de données
boitier/            programmes du Raspberry Pi avec les capteurs
  surveillance.py   programme 1 : boucle qui mesure, détecte, enregistre et déclenche l'alarme
  api.py            programme 2 : envoie les données de la base au site (Flask)
  capteurs.py       lecture des capteurs, LED, buzzer, servomoteur, écran
  simulation.py     fausses mesures pour tester sans Raspberry Pi
  detection.py      calibration et détection des anomalies
  base.py           lecture et écriture dans la base de données
site/               site web (sur un deuxième Raspberry Pi, accessible depuis Internet)
  app.py            affiche les pages et demande les données au boîtier
  templates/        pages HTML : vue d'ensemble, historique, réglages
  static/           CSS et JavaScript (graphiques)
installation/       services pour que tout démarre tout seul avec le Raspberry Pi
```

## Branchements (shield Grove)
| Élément | Branchement |
|---|---|
| Capteur de luminosité | A0 |
| Capteur de température | A2 |
| Capteur de son | A4 |
| Détecteur de mouvement (PIR) | D5 |
| Servomoteur | D12 |
| LED | D18 |
| Buzzer | D22 |
| Écran OLED 128x128 | I2C |

## Lancer le projet
Installer les bibliothèques :
```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Toutes les commandes se lancent depuis le dossier du projet.

Sur le Raspberry Pi avec les capteurs (deux terminaux) :
```
.venv/bin/python boitier/surveillance.py
ANOMALIFY_JETON=motdepasse .venv/bin/python boitier/api.py
```

Sans Raspberry Pi (fausses mesures, pour une démonstration), deux terminaux :
```
python boitier/surveillance.py --simulation
ANOMALIFY_JETON=motdepasse python boitier/api.py --simulation --port 5001
```

Le site (ici avec le boîtier simulé) :
```
BOITIER=http://localhost:5001 python site/app.py
```
puis ouvrir http://localhost:5000

Le jeton (`ANOMALIFY_JETON`) est le mot de passe demandé sur la page Réglages
pour modifier les seuils, tester ou couper l'alarme.

## Démarrage automatique
Les fichiers de `installation/` sont copiés dans `/etc/systemd/system/`, puis :
```
sudo systemctl enable --now anomalify anomalify-api   # sur le Raspberry Pi des capteurs
sudo systemctl enable --now anomalify-site            # sur le Raspberry Pi du site
```
