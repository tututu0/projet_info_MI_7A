"""Site web d'Anomalify (tourne sur un autre Raspberry Pi, ouvert sur Internet).

Il affiche les pages et transmet les demandes /api/... au boîtier, qui a la base de données.
Lancement :  BOITIER=http://adresse-du-boitier:5000 python site/app.py
"""
import os
from urllib import request as requete
from urllib.error import HTTPError, URLError

from flask import Flask, Response, jsonify, render_template, request
from waitress import serve

BOITIER = os.environ.get("BOITIER", "http://localhost:5001")   # adresse de l'API du boîtier

LECTURE = ["etat", "mesures", "anomalies", "historique", "reglages"]       # GET
ACTIONS = ["reglages", "alarme/couper", "alarme/tester", "calibrer"]       # POST (avec le jeton)

app = Flask(__name__)


@app.route("/")
def accueil():
    return render_template("index.html", page="accueil")


@app.route("/historique")
def historique():
    return render_template("historique.html", page="historique")


@app.route("/reglages")
def reglages():
    return render_template("reglages.html", page="reglages")


@app.route("/api/<path:chemin>", methods=["GET", "POST"])
def api(chemin):
    # Liste blanche : on ne transmet au boîtier que les demandes prévues
    if request.method == "GET" and chemin not in LECTURE:
        return jsonify(error="Page inconnue."), 404
    if request.method == "POST" and chemin not in ACTIONS:
        return jsonify(error="Page inconnue."), 404

    url = BOITIER + "/api/" + chemin
    if request.query_string:
        url = url + "?" + request.query_string.decode()
    corps = None
    if request.method == "POST":
        corps = request.get_data()
    demande = requete.Request(url, data=corps, method=request.method,
                              headers={"Content-Type": "application/json"})
    try:
        reponse = requete.urlopen(demande, timeout=5)
        code = reponse.status
        contenu = reponse.read()
    except HTTPError as erreur:          # le boîtier a répondu avec une erreur (ex : mauvais jeton)
        code = erreur.code
        contenu = erreur.read()
    except (URLError, TimeoutError):     # le boîtier ne répond pas
        return jsonify(error="Le boîtier ne répond pas.", hors_ligne=True), 503
    return Response(contenu, status=code, mimetype="application/json")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("Site Anomalify sur le port", port, "- boîtier :", BOITIER, flush=True)
    serve(app, host="0.0.0.0", port=port, threads=8)
