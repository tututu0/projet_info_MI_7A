import sqlite3
from datetime import datetime, timedelta

# Fichier de la base (surveillance.py et api.py le changent en mode simulation)
chemin_base = "surveillance.db"

# Pour chaque capteur : sa table et la colonne qui contient la mesure
TABLES = {
    "luminosite":  ("Luminosite", "valeur_lum"),
    "son":         ("Microphone", "niveau_sonore"),
    "temperature": ("Temperature", "valeur_temp"),
    "mouvement":   ("Mouvement", "detection"),
}

# Valeurs utilisées tant que personne ne les a changées depuis le site
REGLAGES_PAR_DEFAUT = {
    "seuil_temperature": 2.0,    # écart en °C par rapport à la référence
    "seuil_luminosite": 18.0,    # écart en points de %
    "seuil_son": 18.0,           # hausse en points de %
    "nb_types_alarme": 2,        # nombre de types d'anomalies différents pour déclencher l'alarme
    "fenetre_alarme": 10,        # ... dans cette fenêtre de temps (s)
    "duree_alarme": 20,          # durée de la LED et du buzzer (s)
    "delai_anomalies": 4,        # temps minimum entre deux anomalies du même capteur (s)
    "retour_normale": 0.65,      # le capteur est "revenu à la normale" sous seuil x 0,65
    "duree_calibration": 30,     # temps de mesure de l'environnement normal au démarrage (s)
    "intervalle_mesures": 2,     # temps entre deux mesures enregistrées (s)
    "conservation_jours": 14,    # au-delà, les mesures sont supprimées
}


def get_db():
    conn = sqlite3.connect(chemin_base, timeout=10)
    conn.row_factory = sqlite3.Row      # permet d'accéder aux colonnes par leur nom
    return conn


def maintenant():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def il_y_a(secondes):
    return (datetime.now() - timedelta(seconds=secondes)).strftime("%Y-%m-%d %H:%M:%S")


def initialiser():
    """Crée les tables si besoin et ajoute les réglages par défaut."""
    conn = get_db()
    conn.execute("PRAGMA journal_mode=WAL")   # le site peut lire pendant que le boîtier écrit
    with open("schema.sql", encoding="utf-8") as fichier:
        conn.executescript(fichier.read())
    colonnes = [r["name"] for r in conn.execute("PRAGMA table_info(Alertes)")]
    if "date_fin" not in colonnes:            # ancienne version de la base
        conn.execute("ALTER TABLE Alertes ADD COLUMN date_fin TEXT")
    for nom in REGLAGES_PAR_DEFAUT:
        conn.execute("INSERT OR IGNORE INTO Reglages VALUES (?, ?)", (nom, REGLAGES_PAR_DEFAUT[nom]))
    conn.commit()
    conn.close()


# ---------- Mesures ----------

def enregistrer(mesures, anomalies):
    """Ajoute une ligne par capteur. anomalies = liste des capteurs en anomalie."""
    conn = get_db()
    for capteur in TABLES:
        table, colonne = TABLES[capteur]
        valeur = mesures[capteur]
        if valeur is None:          # capteur débranché ou en panne
            continue
        if capteur in anomalies:
            anomalie = 1
        else:
            anomalie = 0
        conn.execute(f"INSERT INTO {table} ({colonne}, anomalie, date_heure) VALUES (?, ?, ?)",
                     (valeur, anomalie, maintenant()))
    conn.commit()
    conn.close()


def nettoyer(jours):
    """Supprime les mesures trop anciennes pour que la carte SD ne se remplisse pas."""
    limite = il_y_a(jours * 86400)
    conn = get_db()
    for table, colonne in TABLES.values():
        conn.execute(f"DELETE FROM {table} WHERE date_heure < ?", (limite,))
    conn.execute("DELETE FROM Alertes WHERE date_heure < ? AND statut_alerte = 'terminee'", (limite,))
    conn.commit()
    conn.close()


# ---------- Alertes ----------

def creer_alerte(fenetre):
    """Crée une alerte et y rattache les anomalies des dernières secondes."""
    conn = get_db()
    curseur = conn.execute("INSERT INTO Alertes (statut_alerte, date_heure) VALUES ('activee', ?)",
                           (maintenant(),))
    id_alerte = curseur.lastrowid
    for table, colonne in TABLES.values():
        conn.execute(f"UPDATE {table} SET idAlerte = ? "
                     "WHERE anomalie = 1 AND idAlerte IS NULL AND date_heure >= ?",
                     (id_alerte, il_y_a(fenetre)))
    conn.commit()
    conn.close()
    return id_alerte


def terminer_alertes():
    """Termine l'alerte en cours (ou celle restée ouverte si le Pi s'est éteint pendant)."""
    conn = get_db()
    conn.execute("UPDATE Alertes SET statut_alerte = 'terminee', date_fin = ? "
                 "WHERE statut_alerte = 'activee'", (maintenant(),))
    conn.commit()
    conn.close()


# ---------- Réglages ----------

def lire_reglages():
    conn = get_db()
    reglages = {}
    for ligne in conn.execute("SELECT nom, valeur FROM Reglages"):
        reglages[ligne["nom"]] = ligne["valeur"]
    conn.close()
    return reglages


def modifier_reglages(nouveaux):
    conn = get_db()
    for nom in nouveaux:
        conn.execute("UPDATE Reglages SET valeur = ? WHERE nom = ?", (nouveaux[nom], nom))
    conn.commit()
    conn.close()


# ---------- État en direct et commandes du site ----------

def ecrire_etat(etat):
    """Remplace la ligne de la table Etat (lue par api.py pour le site)."""
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO Etat VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                 (etat["heure"], etat["statut"], etat["mode"],
                  etat["luminosite"], etat["son"], etat["temperature"], etat["mouvement"],
                  etat["anomalies"], etat["types_alarme"], etat["id_alerte"], etat["test"], etat["erreurs"]))
    conn.commit()
    conn.close()


def lire_etat():
    conn = get_db()
    ligne = conn.execute("SELECT * FROM Etat WHERE id = 1").fetchone()
    conn.close()
    return ligne


def ajouter_commande(nom):
    conn = get_db()
    conn.execute("INSERT INTO Commandes (nom) VALUES (?)", (nom,))
    conn.commit()
    conn.close()


def lire_commandes():
    """Renvoie les commandes en attente puis les efface."""
    conn = get_db()
    commandes = [ligne["nom"] for ligne in conn.execute("SELECT nom FROM Commandes ORDER BY id")]
    if len(commandes) > 0:      # on n'écrit sur la carte SD que s'il y a quelque chose à effacer
        conn.execute("DELETE FROM Commandes")
        conn.commit()
    conn.close()
    return commandes
