
const metrics = {
  luminosite: {
    description: "Évolution de la luminosité",
    unit: "Luminosité (lx)",
    color: "#287b91"
  },
  son: {
    description: "Évolution du niveau sonore",
    unit: "Niveau sonore (dB)",
    color: "#8066b0"
  },
  temperature: {
    description: "Évolution de la température",
    unit: "Température (°C)",
    color: "#e58b45"
  },
  mouvement: {
    description: "Nombre de mouvements détectés",
    unit: "Mouvements détectés",
    color: "#329b78"
  }
};

const periodes = {
  "1h": { duree: 3600e3,      nom: "la dernière heure",        axe: { hour: "2-digit", minute: "2-digit" } },
  "1j": { duree: 86400e3,     nom: "les dernières 24 heures",  axe: { hour: "2-digit", minute: "2-digit" } },
  "1s": { duree: 7 * 86400e3, nom: "la dernière semaine",      axe: { weekday: "short", day: "numeric" } }
};

let currentMetric = 'luminosite';

const X0 = 34, X1 = 812, Y_TOP = 14, Y_BOT = 110;

async function loadData() {
  const periode = document.getElementById("period").value;
  try {
    const res = await fetch(`/api/mesures?metric=${currentMetric}&periode=${periode}`);
    if (!res.ok) throw new Error("Erreur " + res.status);
    drawChart(await res.json(), periode);
  } catch (e) {
    console.error("Chargement impossible :", e);
  }
}

function makePath(pts) {
  let line = `M ${pts[0].x} ${pts[0].y}`;
  for(let i=1;i<pts.length;i++) {
    const prev=pts[i-1], curr=pts[i];
    const mx=(prev.x+curr.x)/2;
    line += ` Q ${mx} ${prev.y} ${curr.x} ${curr.y}`;
  }
  return line;
}

function drawChart(data, periode) {
  const ligne = document.getElementById("measureLine");
  const zone  = document.getElementById("measureArea");
  const fin   = Date.now();
  const debut = fin - periodes[periode].duree;

  drawXAxis(debut, fin, periode);

  if (data.length < 2) {                    // pas assez de points : on efface
    ligne.setAttribute("d", "");
    zone.setAttribute("d", "");
    return;
  }

  const max = Math.ceil(Math.max(...data.map(d => d.valeur)) / 4) * 4 || 4;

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

// ---------- 4. Textes et couleurs ----------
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
  cmajTextes();
  loadData();
}

function setTheme(theme) {
  document.body.classList.toggle('dark',theme==='dark');
  document.getElementById('lightBtn').classList.toggle('active',theme==='light');
  document.getElementById('darkBtn').classList.toggle('active',theme==='dark');
}

document.addEventListener("DOMContentLoaded", () => {
  majTextes();
  loadData();
})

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

  const xFinal = X0 + valeurs.length * LARGEUR;
  document.getElementById("anomalyLine").setAttribute("d", ligne);
  document.getElementById("anomalyArea").setAttribute("d", `${ligne} V 118 H ${X0} Z`);
}

document.addEventListener("DOMContentLoaded", () => {
  majTextes();
  loadData();
  loadAnomalies();     // ← nouvelle ligne
});