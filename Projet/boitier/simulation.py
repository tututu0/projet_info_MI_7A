"""Fausses mesures pour tester le projet sans Raspberry Pi (démo en classe).

Mêmes fonctions que capteurs.py. Après 35 s (le temps de la calibration),
un scénario de 100 s se répète :
  - 10 s : bruit fort + quelqu'un passe          -> alarme
  - 40 s : la lumière baisse toute seule          -> anomalie mais pas d'alarme
  - 55 à 95 s : quelqu'un reste dans la pièce (mouvement continu)
  - 60 s : la température monte                   -> alarme
  - 85 s : bruit fort                             -> nouvelle alarme malgré le mouvement continu
"""
import math
import random
import time

erreurs = {}
debut = time.monotonic()


def ouvrir():
    pass


def lire():
    temps = time.monotonic() - debut
    if temps >= 35:
        phase = (temps - 35) % 100
    else:
        phase = -1                               # pendant la calibration : rien d'anormal
    bruit = random.uniform(-0.8, 0.8)

    luminosite = 64 + 2 * math.sin(temps / 15) + bruit
    if 40 <= phase < 46:
        luminosite = luminosite - 32
    son = 11 + bruit
    if 10 <= phase < 12 or 85 <= phase < 87:
        son = 55
    temperature = 22.3 + 0.2 * math.sin(temps / 20)
    if 60 <= phase < 72:
        temperature = temperature + 5
    mouvement = 10 <= phase < 13 or 55 <= phase < 95

    return {"luminosite": round(luminosite, 1), "son": round(son, 1),
            "temperature": round(temperature, 1), "mouvement": mouvement}


# Pas de matériel : ces fonctions ne font rien
def boucle_rapide(debut_alarme, instant):
    pass


def capteurs_ignores(instant, alarme):
    return []


def afficher(lignes):
    pass


def fermer():
    pass
