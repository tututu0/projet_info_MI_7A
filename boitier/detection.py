from statistics import median

ANALOGIQUES = ["luminosite", "son", "temperature"]

# Mémoire de la détection (remise à zéro par recommencer())
calibration = True
debut_calibration = None
echantillons = {}        # capteur -> mesures prises pendant la calibration
references = {}          # capteur -> valeur "normale" de la pièce
temperature_lissee = None
en_anomalie = []         # capteurs analogiques pas encore revenus à la normale
derniere_anomalie = {}   # capteur -> moment de sa dernière anomalie
recentes = {}            # capteur -> moment de sa dernière anomalie, gardé pendant la fenêtre de l'alarme


def recommencer():
    """Relance une calibration (au démarrage ou depuis la page Réglages)."""
    global calibration, debut_calibration, echantillons, references, temperature_lissee
    global en_anomalie, derniere_anomalie, recentes
    calibration = True
    debut_calibration = None
    echantillons = {"luminosite": [], "son": [], "temperature": []}
    references = {}
    temperature_lissee = None
    en_anomalie = []
    derniere_anomalie = {}
    recentes = {}


def calibrer(mesures, instant, reglages):
    """Pendant la calibration on garde les mesures, puis on calcule les références."""
    global calibration, debut_calibration, references
    if debut_calibration is None:
        debut_calibration = instant
    for capteur in ANALOGIQUES:
        if mesures[capteur] is not None:
            echantillons[capteur].append(mesures[capteur])
    if instant - debut_calibration >= reglages["duree_calibration"]:
        # La médiane ignore les quelques valeurs bizarres (un bruit, une ombre...)
        for capteur in ANALOGIQUES:
            if len(echantillons[capteur]) > 0:
                references[capteur] = median(echantillons[capteur])
        calibration = False


def ecart(capteur, valeur):
    """Différence entre la mesure et la référence du capteur."""
    global temperature_lissee
    if capteur not in references:          # capteur branché après la calibration
        references[capteur] = valeur
    reference = references[capteur]
    if capteur == "temperature":
        # Le capteur de température est bruité : on fait une moyenne glissante
        if temperature_lissee is None:
            temperature_lissee = reference
        temperature_lissee = temperature_lissee + 0.4 * (valeur - temperature_lissee)
        valeur = temperature_lissee
    if capteur == "son":
        return max(0, valeur - reference)    # seul un bruit plus fort est anormal
    return abs(valeur - reference)


def analyser(mesures, instant, reglages, ignores):
    """Renvoie la liste des capteurs qui viennent de passer en anomalie."""
    if calibration:
        calibrer(mesures, instant, reglages)
        return []

    anomalies = []
    for capteur in mesures:
        valeur = mesures[capteur]
        if valeur is None or capteur in ignores:
            continue
        trop_tot = capteur in derniere_anomalie and \
            instant - derniere_anomalie[capteur] < reglages["delai_anomalies"]

        if capteur == "mouvement":
            # Chaque mouvement compte, même si quelqu'un bouge en continu.
            # (Avant, le capteur restait "en anomalie" tant qu'il voyait quelqu'un
            # et ne comptait plus jamais pour l'alarme.)
            if valeur and not trop_tot:
                anomalies.append(capteur)
            continue

        e = ecart(capteur, valeur)
        seuil = reglages["seuil_" + capteur]
        if e < seuil * reglages["retour_normale"] and capteur in en_anomalie:
            en_anomalie.remove(capteur)      # revenu à la normale
        if e >= seuil and capteur not in en_anomalie and not trop_tot:
            en_anomalie.append(capteur)
            anomalies.append(capteur)

    for capteur in anomalies:
        derniere_anomalie[capteur] = instant
        recentes[capteur] = instant
    return anomalies


def types_recents(instant, reglages):
    """Types d'anomalies vus dans la fenêtre de l'alarme (les plus vieux sont oubliés)."""
    for capteur in list(recentes):
        if instant - recentes[capteur] > reglages["fenetre_alarme"]:
            del recentes[capteur]
    return sorted(recentes)


def oublier_recentes():
    """Après une alarme, on repart de zéro pour la suivante."""
    recentes.clear()


recommencer()
