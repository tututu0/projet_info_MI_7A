const metrics = {
  luminosite: {
    description: "Évolution de la luminosité",
    unite: "Luminosité (%)",
    color: "#287b91"
  },
  son: {
    description: "Évolution du niveau sonore",
    unite: "Niveau sonore (%)",
    color: "#8066b0"
  },
  temperature: {
    description: "Évolution de la température",
    unite: "Température (°C)",
    color: "#e58b45"
  },
  mouvement: {
    description: "Part du temps avec du mouvement",
    unite: "Taux de mouvement (%)",
    color: "#329b78"
  }
};

const periodes = {
  "1h": { duree: 3600e3,      nom: "la dernière heure",       axe: { hour: "2-digit", minute: "2-digit" } },
  "1j": { duree: 86400e3,     nom: "les dernières 24 heures", axe: { hour: "2-digit", minute: "2-digit" } },
  "1s": { duree: 7 * 86400e3, nom: "la dernière semaine",     axe: { weekday: "short", day: "numeric" } }
};

let currentMetric = "luminosite";

const X0 = 34, X1 = 812, Y_TOP = 14, Y_BOT = 110;

// ---------- 1. Bandeau du haut : état du boîtier ----------
const ICONES = {
  alarme: `<path d="M25 5 Q30 -1 35 7 L56 45 Q60 52 52 52 H8 Q0 52 4 45 Z" fill="var(--orange-bg)" stroke="#ef5727" stroke-width="2.5"/>
           <path d="M30 16 V32" stroke="#ef5727" stroke-width="3" stroke-linecap="round"/><circle cx="30" cy="40" r="2" fill="#ef5727"/>`,
  ok: `<circle cx="30" cy="30" r="25" fill="var(--green-bg)" stroke="#2f8f6b" stroke-width="2.5"/>
       <path d="M19 31 L27 39 L42 23" stroke="#2f8f6b" stroke-width="3.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`,
  attente: `<circle cx="30" cy="30" r="25" fill="var(--blue-bg)" stroke="#287b91" stroke-width="2.5"/>
            <path d="M30 16 V30 L39 36" stroke="#287b91" stroke-width="3.5" fill="none" stroke-linecap="round"/>`,
  eteint: `<circle cx="30" cy="30" r="25" fill="var(--tab-bg)" stroke="var(--muted)" stroke-width="2.5"/>
           <path d="M21 21 L39 39 M39 21 L21 39" stroke="var(--muted)" stroke-width="3.5" stroke-linecap="round"/>`
};

function afficherBandeau(icone, titre, texte, pastille, style) {
  document.getElementById("icone").innerHTML = ICONES[icone];
  document.getElementById("titre").textContent = titre;
  document.getElementById("texte").textContent = texte;
  document.getElementById("pastille").textContent = pastille;
  document.getElementById("pastille").className = "pill " + style;
}

async function loadEtat() {
  let etat;
  try {
    etat = await lire("etat");
  } catch (e) {
    afficherBandeau("eteint", "Boîtier hors ligne", "Le Raspberry Pi du projet ne répond pas.", "Nouvel essai automatique", "neutral");
    document.getElementById("mesures").innerHTML = "";
    document.getElementById("boutonCouper").hidden = true;
    return;
  }

  const n = etat.anomalies.length;
  const regle = `${etat.regle.types} types d'anomalies = 1 alarme`;
  const noms = etat.anomalies.map(type => NOMS[type]).join(", ");

  if (etat.bloque) {
    afficherBandeau("eteint", "Mesures arrêtées", "Aucune nouvelle mesure depuis quelques secondes.", regle, "neutral");
  } else if (etat.statut === "alarme") {
    const types = etat.types_alarme.map(type => NOMS[type]).join(", ");
    afficherBandeau("alarme", "Alarme activée", `${etat.types_alarme.length} types d'anomalies détectés simultanément : ${types}`, regle, "");
  } else if (etat.test) {
    afficherBandeau("alarme", "Test de l'alarme", "La LED et le buzzer s'allument pendant 5 secondes.", regle, "");
  } else if (etat.statut === "anomalie") {
    afficherBandeau("alarme", "Anomalie détectée", `${noms} (${n} sur ${etat.regle.types} pour l'alarme)`, regle, "");
  } else if (etat.statut === "calibration" || etat.statut === "demarrage") {
    afficherBandeau("attente", "Calibration en cours", "Le boîtier mesure l'environnement normal de la pièce.", regle, "neutral");
  } else if (etat.statut === "erreur") {
    afficherBandeau("alarme", "Capteur en panne", "Problème sur : " + etat.erreurs.join(", "), regle, "neutral");
  } else {
    afficherBandeau("ok", "Tout est normal", "Aucune anomalie détectée en ce moment",
      `Alarme si ${etat.regle.types} types d'anomalies en ${etat.regle.secondes} s`, "ok");
  }

  // Le bouton pour couper l'alarme n'apparaît que pendant une alarme
  document.getElementById("boutonCouper").hidden = !(etat.statut === "alarme" || etat.test);

  // Valeurs actuelles des 4 capteurs
  document.getElementById("mesures").innerHTML = Object.keys(NOMS).map(type =>
    `<span class="${etat.anomalies.includes(type) ? "hot" : ""}">${NOMS[type]}<b>${formatValeur(type, etat.mesures[type])}</b></span>`
  ).join("");

  if (etat.heure) {
    majConnexion(true, " · " + new Date(etat.heure * 1000).toLocaleTimeString("fr-FR"));
  }
}

// ---------- 2. Graphique des mesures ----------
async function loadData() {
  const periode = document.getElementById("period").value;
  try {
    const res = await fetch(`/api/mesures?metric=${currentMetric}&periode=${periode}`);
    if (!res.ok) throw new Error("Erreur " + res.status);
    drawChart(await res.json(), periode);
  } catch (e) {
    console.error("Chargement impossible :", e);
    drawChart([], periode);
  }
}

function makePath(pts) {
  let line = `M ${pts[0].x} ${pts[0].y}`;
  for (let i = 1; i < pts.length; i++) {
    const prev = pts[i - 1], curr = pts[i];
    const mx = (prev.x + curr.x) / 2;
    line += ` C ${mx} ${prev.y} ${mx} ${curr.y} ${curr.x} ${curr.y}`;   // courbe arrondie
  }
  return line;
}

function drawChart(data, periode) {
  const ligne = document.getElementById("measureLine");
  const zone  = document.getElementById("measureArea");
  const fin   = Date.now();
  const debut = fin - periodes[periode].duree;

  drawXAxis(debut, fin, periode);
  document.getElementById("vide").hidden = data.length >= 2;

  if (data.length < 2) {                    // pas assez de points : on efface
    ligne.setAttribute("d", "");
    zone.setAttribute("d", "");
    return;
  }

  // Graduation du haut : un multiple de 4 pour avoir des nombres ronds
  let max = Math.ceil(Math.max(...data.map(d => d.valeur)) / 4) * 4 || 4;
  if (currentMetric !== "temperature") max = 100;   // les autres sont en %

  const pts = data.map(d => {
    const t = new Date(d.horodatage.replace(" ", "T")).getTime();
    return {
      x: X0 + (t - debut) / (fin - debut) * (X1 - X0),
      y: Y_BOT - (d.valeur / max) * (Y_BOT - Y_TOP)
    };
  });

  const path = makePath(pts);
  ligne.setAttribute("d", path);
  zone.setAttribute("d", `${path} L ${pts[pts.length - 1].x} ${Y_BOT} L ${pts[0].x} ${Y_BOT} Z`);

  for (let i = 0; i < 5; i++) {             // graduations de l'axe Y
    document.getElementById("y" + i).textContent = Math.round(max * (1 - i / 4));
  }
}

function drawXAxis(debut, fin, periode) {
  const NB = 6;
  const g = document.getElementById("measureXAxis");
  g.innerHTML = "";
  for (let i = 0; i < NB; i++) {
    const f = i / (NB - 1);
    const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
    txt.setAttribute("x", X0 + f * (X1 - X0));
    txt.setAttribute("y", 130);
    txt.setAttribute("text-anchor", i === 0 ? "start" : i === NB - 1 ? "end" : "middle");
    txt.textContent = new Date(debut + f * (fin - debut)).toLocaleString("fr-FR", periodes[periode].axe);
    g.appendChild(txt);
  }
}

// ---------- 3. Textes et couleurs ----------
function majTextes() {
  const m = metrics[currentMetric];
  const periode = document.getElementById("period").value;
  document.getElementById("description").textContent = `${m.description} sur ${periodes[periode].nom}`;
  document.getElementById("unit").textContent = m.unite;
  document.getElementById("measureLine").setAttribute("stroke", m.color);
  document.getElementById("measureArea").setAttribute("fill", m.color);
}

function changeMetric(key, button) {
  currentMetric = key;
  document.querySelectorAll(".tabs button").forEach(b => b.classList.remove("active"));
  button.classList.add("active");
  majTextes();
  loadData();
}

function changePeriod() {
  majTextes();
  loadData();
}

// ---------- 4. Anomalies par heure (aujourd'hui) ----------
async function loadAnomalies() {
  try {
    const res = await fetch("/api/anomalies");
    if (!res.ok) throw new Error("Erreur " + res.status);
    drawAnomalies(await res.json());
  } catch (e) {
    console.error("Anomalies : chargement impossible :", e);
  }
}

function drawAnomalies(parHeure) {
  const hMax = new Date().getHours();           // heure actuelle
  const valeurs = parHeure.slice(0, hMax + 1);  // on garde de 0h jusqu'à maintenant

  const LARGEUR = (X1 - X0) / 24;               // largeur d'une heure
  const yDe = v => 118 - v * 26;                // 0 → y=118, 4 → y=14

  let ligne = `M ${X0} ${yDe(valeurs[0])}`;
  valeurs.forEach((v, h) => {
    const xFin = X0 + (h + 1) * LARGEUR;
    if (h > 0) ligne += ` V ${yDe(v)}`;         // saut vertical vers la nouvelle valeur
    ligne += ` H ${xFin}`;                      // palier horizontal jusqu'à la fin de l'heure
  });

  document.getElementById("anomalyLine").setAttribute("d", ligne);
  document.getElementById("anomalyArea").setAttribute("d", `${ligne} V 118 H ${X0} Z`);
}

// ---------- 5. Au chargement de la page, puis mise à jour automatique ----------
document.addEventListener("DOMContentLoaded", () => {
  majTextes();
  loadEtat();
  loadData();
  loadAnomalies();
  setInterval(loadEtat, 2000);        // toutes les 2 secondes
  setInterval(loadData, 30000);       // toutes les 30 secondes
  setInterval(loadAnomalies, 30000);
});
