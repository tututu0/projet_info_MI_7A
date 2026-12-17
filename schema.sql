PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Alertes (
    idAlerte INTEGER PRIMARY KEY,
    date_heure TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    statut_alerte TEXT NOT NULL
        CHECK (statut_alerte IN ('activee', 'terminee')),
    date_fin TEXT
);

CREATE TABLE IF NOT EXISTS Mouvement (
    idMouvement INTEGER PRIMARY KEY,
    date_heure TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    detection INTEGER NOT NULL CHECK (detection IN (0, 1)),
    anomalie INTEGER NOT NULL CHECK (anomalie IN (0, 1)),
    idAlerte INTEGER,
    FOREIGN KEY (idAlerte) REFERENCES Alertes(idAlerte)
);

CREATE TABLE IF NOT EXISTS Microphone (
    idBruit INTEGER PRIMARY KEY,
    date_heure TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    niveau_sonore REAL NOT NULL,
    anomalie INTEGER NOT NULL CHECK (anomalie IN (0, 1)),
    idAlerte INTEGER,
    FOREIGN KEY (idAlerte) REFERENCES Alertes(idAlerte)
);

CREATE TABLE IF NOT EXISTS Luminosite (
    idLuminosite INTEGER PRIMARY KEY,
    date_heure TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    valeur_lum REAL NOT NULL,
    anomalie INTEGER NOT NULL CHECK (anomalie IN (0, 1)),
    idAlerte INTEGER,
    FOREIGN KEY (idAlerte) REFERENCES Alertes(idAlerte)
);

CREATE TABLE IF NOT EXISTS Temperature (
    idTemperature INTEGER PRIMARY KEY,
    date_heure TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    valeur_temp REAL NOT NULL,
    anomalie INTEGER NOT NULL CHECK (anomalie IN (0, 1)),
    idAlerte INTEGER,
    FOREIGN KEY (idAlerte) REFERENCES Alertes(idAlerte)
);

-- Réglages modifiables depuis le site (seuils, durée de l'alarme...)
CREATE TABLE IF NOT EXISTS Reglages (
    nom TEXT PRIMARY KEY,
    valeur REAL NOT NULL
);

-- Les graphiques filtrent toujours par date : un index rend les requêtes beaucoup plus rapides
CREATE INDEX IF NOT EXISTS date_mouvement ON Mouvement(date_heure);
CREATE INDEX IF NOT EXISTS date_microphone ON Microphone(date_heure);
CREATE INDEX IF NOT EXISTS date_luminosite ON Luminosite(date_heure);
CREATE INDEX IF NOT EXISTS date_temperature ON Temperature(date_heure);

-- État en direct du boîtier : une seule ligne, réécrite à chaque mesure
CREATE TABLE IF NOT EXISTS Etat (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    heure REAL,
    statut TEXT,
    mode TEXT,
    luminosite REAL,
    son REAL,
    temperature REAL,
    mouvement INTEGER,
    anomalies TEXT,      -- types d'anomalies récentes, ex : "son,mouvement"
    types_alarme TEXT,   -- types qui ont déclenché l'alarme en cours
    id_alerte INTEGER,
    test INTEGER,
    erreurs TEXT         -- capteurs en panne, ex : "son,ecran"
);

-- Demandes envoyées par le site au boîtier : "couper", "tester", "calibrer"
CREATE TABLE IF NOT EXISTS Commandes (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL
);
