import math
import time

import lgpio
from smbus2 import SMBus

# Branchements sur le shield Grove
CANAUX = {"luminosite": 0, "temperature": 2, "son": 4}   # entrées analogiques A0, A2, A4
PIN_MOUVEMENT = 5     # D5  : détecteur de mouvement (PIR)
PIN_SERVO = 12        # D12 : servomoteur
PIN_LED = 18          # D18 : LED
PIN_BUZZER = 22       # D22 : buzzer

SERVO_ACTIF = False   # mettre True si le servomoteur est branché
ANGLES_SERVO = [35, 65, 90, 115, 145, 115, 90, 65]

erreurs = {}          # capteur en panne -> message d'erreur
bus = None
gpio = None
ecran = None
prochain_essai_ecran = 0
dernier_affichage = None

# Le son et le mouvement sont surveillés en continu entre deux mesures,
# pour ne pas rater un bruit court ou un passage rapide.
son_max = None
mouvement_vu = False
silence_jusqua = 0    # après le servo ou l'alarme, on ignore le bruit qu'ils font
alarme_avant = False
prochain_angle = 0
numero_angle = 0


def ouvrir():
    global bus, gpio
    bus = SMBus(1)
    gpio = lgpio.gpiochip_open(0)
    lgpio.gpio_claim_input(gpio, PIN_MOUVEMENT, lgpio.SET_PULL_DOWN)
    lgpio.gpio_claim_output(gpio, PIN_LED, 0)
    lgpio.gpio_claim_output(gpio, PIN_BUZZER, 0)


def temperature_celsius(rapport):
    """Convertit la mesure de la thermistance Grove (0 à 1000) en °C."""
    resistance = 1000 / rapport - 1
    return round(1 / (math.log(resistance) / 4275 + 1 / 298.15) - 273.15, 2)


def analogique(capteur):
    """Lit une entrée de l'ADC Grove (I2C, adresse 0x04 ou 0x08) : un nombre entre 0 et 1000."""
    for adresse in [0x04, 0x08]:
        try:
            octets = bus.read_i2c_block_data(adresse, 0x30 + CANAUX[capteur], 2)
            return octets[0] + 256 * octets[1]
        except OSError:
            pass
    raise OSError("ADC Grove introuvable")


def lire_capteur(capteur):
    """Lit un capteur ; s'il est en panne, on le note pour le site et on renvoie None."""
    try:
        if capteur == "luminosite":
            valeur = analogique("luminosite") / 10                 # en %
        elif capteur == "temperature":
            valeur = temperature_celsius(analogique("temperature"))
        elif capteur == "son":
            valeur = max(analogique("son"), analogique("son"), analogique("son")) / 10
        else:
            valeur = lgpio.gpio_read(gpio, PIN_MOUVEMENT)
    except Exception as erreur:
        erreurs[capteur] = str(erreur)
        return None
    if capteur in erreurs:
        del erreurs[capteur]
    return valeur


def lire():
    """Mesures envoyées à la détection toutes les 2 secondes."""
    global son_max, mouvement_vu
    mesures = {
        "luminosite": lire_capteur("luminosite"),
        "son": son_max,
        "temperature": lire_capteur("temperature"),
        "mouvement": mouvement_vu,
    }
    if "mouvement" in erreurs:
        mesures["mouvement"] = None
    son_max = None
    mouvement_vu = False
    return mesures


def boucle_rapide(debut_alarme, instant):
    """Appelée 25 fois par seconde : alarme, servo, son et mouvement."""
    global son_max, mouvement_vu, silence_jusqua, alarme_avant, prochain_angle, numero_angle

    # LED et buzzer : allumés 0,36 s toutes les 0,8 s pendant l'alarme
    alarme = debut_alarme is not None
    allume = alarme and (instant - debut_alarme) % 0.8 < 0.36
    lgpio.gpio_write(gpio, PIN_LED, int(allume))
    lgpio.gpio_write(gpio, PIN_BUZZER, int(allume))
    if alarme_avant and not alarme:
        silence_jusqua = instant + 1    # le buzzer vient de s'arrêter
        son_max = None
    alarme_avant = alarme

    if SERVO_ACTIF and not alarme and instant >= prochain_angle:
        numero_angle = (numero_angle + 1) % len(ANGLES_SERVO)
        impulsion = 1000 + 1000 * ANGLES_SERVO[numero_angle] / 180   # en microsecondes
        lgpio.tx_servo(gpio, PIN_SERVO, round(impulsion))
        prochain_angle = instant + 4
        silence_jusqua = instant + 0.75

    if lire_capteur("mouvement"):
        mouvement_vu = True
    son = lire_capteur("son")
    if son is not None and (son_max is None or son > son_max):
        son_max = son


def capteurs_ignores(instant, alarme):
    """Capteurs perturbés par le boîtier lui-même (bruit du servo, LED et buzzer)."""
    if instant < silence_jusqua:
        return ["luminosite", "son"]
    if alarme:
        return ["luminosite", "son"]
    return []


def afficher(lignes):
    """Écrit les lignes sur l'écran OLED 128x128 (s'il est branché)."""
    global ecran, prochain_essai_ecran, dernier_affichage
    from luma.core.render import canvas
    if ecran is None:
        if time.monotonic() < prochain_essai_ecran:
            return
        prochain_essai_ecran = time.monotonic() + 30    # on réessaie toutes les 30 s
        try:
            ecran = ouvrir_ecran()
        except Exception as erreur:
            erreurs["ecran"] = str(erreur)
            return
    if lignes == dernier_affichage:
        return
    try:
        with canvas(ecran) as dessin:
            for i in range(len(lignes)):
                dessin.text((6, 6 + 18 * i), lignes[i], fill="white")
    except OSError as erreur:
        erreurs["ecran"] = str(erreur)
        ecran = None
        return
    if "ecran" in erreurs:
        del erreurs["ecran"]
    dernier_affichage = lignes


def ouvrir_ecran():
    from luma.core.interface.serial import i2c
    from luma.oled.device import sh1107
    for adresse in [0x3c, 0x3d]:
        try:
            return sh1107(i2c(port=1, address=adresse), width=128, height=128, rotate=1)
        except Exception:
            pass
    raise OSError("écran OLED introuvable")


def fermer():
    """Éteint la LED et le buzzer avant de quitter."""
    lgpio.gpio_write(gpio, PIN_LED, 0)
    lgpio.gpio_write(gpio, PIN_BUZZER, 0)
    if SERVO_ACTIF:
        lgpio.tx_servo(gpio, PIN_SERVO, 0)
    lgpio.gpiochip_close(gpio)
    bus.close()
