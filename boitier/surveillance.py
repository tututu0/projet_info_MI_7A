"""Programme principal du boîtier : mesurer, détecter, enregistrer, déclencher l'alarme.

Lancement :  python boitier/surveillance.py               (vrais capteurs)
             python boitier/surveillance.py --simulation  (fausses mesures)
Il tourne en même temps que api.py : les deux programmes partagent la base de données.
"""
import sys
import time

import base
import detection

DUREE_TEST = 5   # durée du test de l'alarme (s)

mode = "capteurs"
if "--simulation" in sys.argv:
    import simulation as boitier
    mode = "simulation"
    base.chemin_base = "simulation.db"
else:
    import capteurs as boitier

id_alerte = None       # numéro de l'alerte en cours (None = pas d'alarme)
debut_alarme = None
types_alarme = []      # types d'anomalies qui ont déclenché l'alarme
debut_test = None


def arreter_alarme():
    global id_alerte, debut_alarme, types_alarme
    base.terminer_alertes()
    id_alerte = None
    debut_alarme = None
    types_alarme = []
    detection.oublier_recentes()


def executer_commandes(instant):
    """Les boutons du site écrivent une commande dans la base ; on les exécute ici."""
    global debut_test
    for commande in base.lire_commandes():
        if commande == "couper":
            debut_test = None
            if id_alerte is not None:
                arreter_alarme()
        elif commande == "tester" and id_alerte is None:
            debut_test = instant
        elif commande == "calibrer" and id_alerte is None:
            detection.recommencer()


def mesurer(instant, reglages):
    global id_alerte, debut_alarme, types_alarme
    mesures = boitier.lire()
    ignores = boitier.capteurs_ignores(instant, id_alerte is not None)
    nouvelles = detection.analyser(mesures, instant, reglages, ignores)
    recentes = detection.types_recents(instant, reglages)
    base.enregistrer(mesures, nouvelles)

    # Alarme : assez de types d'anomalies différents en peu de temps
    if id_alerte is None and len(nouvelles) > 0 and len(recentes) >= reglages["nb_types_alarme"]:
        id_alerte = base.creer_alerte(reglages["fenetre_alarme"])
        debut_alarme = instant
        types_alarme = recentes
        print("Alarme !", recentes, flush=True)

    if id_alerte is not None:
        statut = "alarme"
    elif detection.calibration:
        statut = "calibration"
    elif len(recentes) > 0:
        statut = "anomalie"
    elif len(boitier.erreurs) > 0:
        statut = "erreur"
    else:
        statut = "surveillance"

    base.ecrire_etat({
        "heure": time.time(), "statut": statut, "mode": mode,
        "luminosite": mesures["luminosite"], "son": mesures["son"],
        "temperature": mesures["temperature"], "mouvement": mesures["mouvement"],
        "anomalies": ",".join(recentes), "types_alarme": ",".join(types_alarme),
        "id_alerte": id_alerte, "test": debut_test is not None,
        "erreurs": ",".join(boitier.erreurs),
    })
    boitier.afficher(lignes_ecran(statut, mesures))


def lignes_ecran(statut, mesures):
    """Texte affiché sur l'écran OLED du boîtier."""
    if statut == "alarme":
        return ["!! ALERTE !!", "Plusieurs anomalies", "", "Arret automatique"]
    lignes = ["Anomalify", statut.upper()]
    for cle, nom, unite in [("temperature", "Temp", " C"), ("luminosite", "Lum", "%"), ("son", "Bruit", "%")]:
        if mesures[cle] is None:
            lignes.append(nom + "  --")
        else:
            lignes.append(f"{nom}  {mesures[cle]:.1f}{unite}")
    if mesures["mouvement"] is None:
        lignes.append("PIR   --")
    elif mesures["mouvement"]:
        lignes.append("PIR   MOUVEMENT")
    else:
        lignes.append("PIR   REPOS")
    return lignes


def main():
    global debut_test
    base.initialiser()
    base.terminer_alertes()     # si le Pi s'est éteint pendant une alarme
    boitier.ouvrir()
    print("Surveillance lancée (" + mode + ")", flush=True)

    prochaine_mesure = time.monotonic()
    prochain_nettoyage = time.monotonic()
    reglages = base.lire_reglages()
    try:
        while True:
            instant = time.monotonic()
            executer_commandes(instant)

            # Fin de l'alarme ou du test au bout du temps prévu
            if id_alerte is not None and instant - debut_alarme >= reglages["duree_alarme"]:
                arreter_alarme()
            if debut_test is not None and instant - debut_test >= DUREE_TEST:
                debut_test = None

            if debut_alarme is not None:
                boitier.boucle_rapide(debut_alarme, instant)
            else:
                boitier.boucle_rapide(debut_test, instant)

            if instant >= prochaine_mesure:
                reglages = base.lire_reglages()     # ils ont peut-être changé sur le site
                mesurer(instant, reglages)
                prochaine_mesure = instant + reglages["intervalle_mesures"]
            if instant >= prochain_nettoyage:
                base.nettoyer(reglages["conservation_jours"])
                prochain_nettoyage = instant + 3600

            time.sleep(0.04)    # 25 tours par seconde
    except KeyboardInterrupt:   # Ctrl+C, ou "systemctl stop" (voir installation/anomalify.service)
        print("Arrêt", flush=True)
    finally:
        base.terminer_alertes()
        boitier.fermer()        # éteint la LED et le buzzer


main()
