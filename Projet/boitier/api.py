"""Les données du boîtier pour le site web (Flask).

Lancement :  python boitier/api.py               (vraie base)
             python boitier/api.py --simulation  (base de la simulation)
Il tourne en même temps que surveillance.py : les deux programmes partagent la base de données.
"""
import os
import sys
import time
from datetime import datetime, timedelta

from flask import Flask, jsonify, request
from waitress import serve

import base
from base import get_db

if "--simulation" in sys.argv:
    base.chemin_base = "simulation.db"

CAPTEURS = {
    "luminosite":  {"table": "Luminosite", "expr": "AVG(valeur_lum)"},
    "son":         {"table": "Microphone", "expr": "AVG(niveau_sonore)"},
    "temperature": {"table": "Temperature", "expr": "AVG(valeur_temp)"},
    "mouvement":   {"table": "Mouvement", "expr": "AVG(detection) * 100"},   # % du temps avec mouvement
}

PERIODES = {
    "1h": (timedelta(hours=1), "%Y-%m-%d %H:%M:00"),   # une moyenne par minute
    "1j": (timedelta(days=1),  "%Y-%m-%d %H:00:00"),   # une moyenne par heure
    "1s": (timedelta(weeks=1), "%Y-%m-%d %H:00:00"),   # une moyenne par heure
}

# Valeurs autorisées pour chaque réglage (minimum, maximum)
LIMITES = {
    "seuil_temperature": (0.2, 30), "seuil_luminosite": (1, 100), "seuil_son": (1, 100),
    "nb_types_alarme": (2, 4), "fenetre_alarme": (1, 120), "duree_alarme": (2, 120),
    "delai_anomalies": (0, 60), "retour_normale": (0.1, 0.95), "duree_calibration": (5, 120),
    "intervalle_mesures": (1, 10), "conservation_jours": (1, 90),
}

# Mot de passe des boutons du site (variable d'environnement, pour ne pas le mettre sur GitHub)
JETON = os.environ.get("ANOMALIFY_JETON", "")

app = Flask(__name__)


def jeton_valide():
    donnees = request.get_json(silent=True) or {}
    return JETON != "" and donnees.get("jeton") == JETON


def liste(texte):
    """"son,mouvement" -> ["son", "mouvement"]"""
    if not texte:
        return []
    return texte.split(",")


@app.route("/api/etat")
def api_etat():
    ligne = base.lire_etat()
    reglages = base.lire_reglages()
    if ligne is None:
        return jsonify(error="Le boîtier n'a pas encore démarré."), 503
    return jsonify(
        statut=ligne["statut"], mode=ligne["mode"], heure=ligne["heure"],
        bloque=time.time() - ligne["heure"] > 10,      # plus de mesure depuis 10 s
        mesures={"luminosite": ligne["luminosite"], "son": ligne["son"],
                 "temperature": ligne["temperature"], "mouvement": ligne["mouvement"]},
        anomalies=liste(ligne["anomalies"]), types_alarme=liste(ligne["types_alarme"]),
        alerte=ligne["id_alerte"], test=bool(ligne["test"]), erreurs=liste(ligne["erreurs"]),
        regle={"types": int(reglages["nb_types_alarme"]), "secondes": reglages["fenetre_alarme"]},
    )


@app.route("/api/mesures")
def api_mesures():
    # 1. Lire les paramètres envoyés par le navigateur (?metric=son&periode=1j)
    metric  = request.args.get("metric", "luminosite")
    periode = request.args.get("periode", "1j")

    # 2. Vérifier qu'ils sont valides (liste blanche)
    if metric not in CAPTEURS or periode not in PERIODES:
        return jsonify(error="paramètre invalide"), 400

    capteur = CAPTEURS[metric]
    duree, fmt = PERIODES[periode]

    # 3. Calculer la date limite, au même format que dans la base
    depuis = (datetime.now() - duree).strftime("%Y-%m-%d %H:%M:%S")

    # 4. Requête : regrouper par tranche de temps et faire la moyenne
    sql = f"""
        SELECT strftime('{fmt}', date_heure) AS horodatage,
               {capteur['expr']}             AS valeur
        FROM {capteur['table']}
        WHERE date_heure >= ?
        GROUP BY horodatage
        ORDER BY horodatage
    """
    conn = get_db()
    rows = conn.execute(sql, (depuis,)).fetchall()
    conn.close()

    # 5. Renvoyer du JSON : [{"horodatage": "...", "valeur": 42.0}, ...]
    return jsonify([dict(r) for r in rows])


@app.route("/api/anomalies")
def api_anomalies():
    debut = datetime.now().strftime("%Y-%m-%d 00:00:00")   # minuit aujourd'hui

    sql = """
        SELECT heure, COUNT(DISTINCT type) AS nb FROM (
            SELECT strftime('%H', date_heure) AS heure, 'luminosite' AS type
              FROM Luminosite WHERE anomalie = 1 AND date_heure >= ?
            UNION ALL
            SELECT strftime('%H', date_heure), 'son'
              FROM Microphone WHERE anomalie = 1 AND date_heure >= ?
            UNION ALL
            SELECT strftime('%H', date_heure), 'temperature'
              FROM Temperature WHERE anomalie = 1 AND date_heure >= ?
            UNION ALL
            SELECT strftime('%H', date_heure), 'mouvement'
              FROM Mouvement WHERE anomalie = 1 AND date_heure >= ?
        )
        GROUP BY heure
    """
    conn = get_db()
    rows = conn.execute(sql, (debut,) * 4).fetchall()
    conn.close()

    par_heure = [0] * 24                       # 24 cases à 0
    for r in rows:
        par_heure[int(r["heure"])] = r["nb"]   # on remplit les heures trouvées
    return jsonify(par_heure)


def date_anomalie(anomalie):
    """Sert à trier les anomalies par date."""
    return anomalie["date_heure"]


@app.route("/api/historique")
def api_historique():
    heures = request.args.get("heures", "24")
    type_choisi = request.args.get("type", "")
    if heures not in ["1", "24", "168", "336"] or (type_choisi != "" and type_choisi not in CAPTEURS):
        return jsonify(error="paramètre invalide"), 400
    depuis = base.il_y_a(int(heures) * 3600)
    if heures == "1":
        fmt = "%Y-%m-%d %H:%M:00"     # une tranche par minute
    else:
        fmt = "%Y-%m-%d %H:00:00"     # une tranche par heure

    compte = {}
    par_tranche = {}       # "2026-12-17 14:00:00" -> nombre d'anomalies
    anomalies = []
    types_alerte = {}      # numéro d'alerte -> types d'anomalies qui l'ont causée
    conn = get_db()
    # On fait les mêmes requêtes pour chaque capteur, puis on regroupe en Python
    for nom in base.TABLES:
        table, colonne = base.TABLES[nom]
        compte[nom] = 0
        if type_choisi != "" and type_choisi != nom:
            continue
        lignes = conn.execute(f"SELECT date_heure, {colonne} AS valeur, idAlerte FROM {table} "
                              "WHERE anomalie = 1 AND date_heure >= ? ORDER BY date_heure DESC",
                              (depuis,)).fetchall()
        compte[nom] = len(lignes)
        for ligne in lignes:
            tranche = datetime.strptime(ligne["date_heure"], "%Y-%m-%d %H:%M:%S").strftime(fmt)
            par_tranche[tranche] = par_tranche.get(tranche, 0) + 1
            anomalies.append({"date_heure": ligne["date_heure"], "type": nom,
                              "valeur": ligne["valeur"], "idAlerte": ligne["idAlerte"]})
            if ligne["idAlerte"] is not None:
                types = types_alerte.setdefault(ligne["idAlerte"], [])
                if nom not in types:
                    types.append(nom)
    alertes = conn.execute("SELECT * FROM Alertes WHERE date_heure >= ? ORDER BY date_heure DESC LIMIT 100",
                           (depuis,)).fetchall()
    conn.close()

    anomalies.sort(key=date_anomalie, reverse=True)   # les plus récentes d'abord
    liste_alertes = []
    for alerte in alertes:
        a = dict(alerte)
        a["types"] = types_alerte.get(a["idAlerte"], [])
        liste_alertes.append(a)
    liste_tranches = []
    for t in sorted(par_tranche):
        liste_tranches.append({"horodatage": t, "valeur": par_tranche[t]})
    return jsonify(compte=compte, par_tranche=liste_tranches,
                   anomalies=anomalies[:200], alertes=liste_alertes)


@app.route("/api/reglages", methods=["GET", "POST"])
def api_reglages():
    if request.method == "GET":
        return jsonify(base.lire_reglages())
    if not jeton_valide():
        return jsonify(error="Jeton incorrect."), 401
    nouveaux = request.get_json()["reglages"]
    for nom in nouveaux:
        if nom not in LIMITES:
            return jsonify(error="Réglage inconnu : " + nom), 400
        mini, maxi = LIMITES[nom]
        if type(nouveaux[nom]) not in [int, float] or not mini <= nouveaux[nom] <= maxi:
            return jsonify(error=f"{nom} doit être entre {mini} et {maxi}."), 400
    base.modifier_reglages(nouveaux)
    return jsonify(base.lire_reglages())


@app.route("/api/alarme/couper", methods=["POST"])
def api_couper():
    if not jeton_valide():
        return jsonify(error="Jeton incorrect."), 401
    base.ajouter_commande("couper")     # surveillance.py la lira au prochain tour
    return jsonify(message="Alarme coupée.")


@app.route("/api/alarme/tester", methods=["POST"])
def api_tester():
    if not jeton_valide():
        return jsonify(error="Jeton incorrect."), 401
    base.ajouter_commande("tester")
    return jsonify(message="Test lancé : la LED et le buzzer s'allument 5 secondes.")


@app.route("/api/calibrer", methods=["POST"])
def api_calibrer():
    if not jeton_valide():
        return jsonify(error="Jeton incorrect."), 401
    base.ajouter_commande("calibrer")
    return jsonify(message="Calibration relancée.")


if __name__ == "__main__":
    port = 5000
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    base.initialiser()
    print("API du boîtier sur le port", port, flush=True)
    serve(app, host="0.0.0.0", port=port)
