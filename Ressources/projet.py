from datetime import timedelta
from datetime import datetime
from flask import Flask, render_template, jsonify, request
import sqlite3


CAPTEURS = {
    "luminosite":  {"table": "Luminosite", "expr": "AVG(valeur_lum)"},
    "son":         {"table": "Microphone", "expr": "AVG(niveau_sonore)"},
    "temperature": {"table": "Temperature", "expr": "AVG(valeur_temp)"},
    "mouvement":   {"table": "Mouvement", "expr": "SUM(detection)"},
}

PERIODES = {
    "1h": (timedelta(hours=1), "%Y-%m-%d %H:%M:00"),   # une moyenne par minute
    "1j": (timedelta(days=1),  "%Y-%m-%d %H:00:00"),   # une moyenne par heure
    "1s": (timedelta(weeks=1), "%Y-%m-%d %H:00:00"),   # une moyenne par heure
}
app = Flask(__name__)
def get_db():
    conn = sqlite3.connect('surveillance.db')
    conn.row_factory = sqlite3.Row      # permet d'accéder aux colonnes par leur nom
    return conn

@app.route("/")
def accueil():
    return render_template("index.html")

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


@app.route("/details")
def details():
    return render_template("details.html")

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

if __name__ == "__main__":
    app.run()

