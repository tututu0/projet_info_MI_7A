// Chaque réglage : [nom dans la base, texte affiché, unité, minimum, maximum]
const CHAMPS = {
  seuils: [
    ["seuil_temperature", "Écart de température", "°C", 0.2, 30],
    ["seuil_luminosite", "Écart de luminosité", "points de %", 1, 100],
    ["seuil_son", "Hausse du niveau sonore", "points de %", 1, 100]
  ],
  alarme: [
    ["nb_types_alarme", "Types d'anomalies pour déclencher", "types", 2, 4],
    ["fenetre_alarme", "En moins de", "secondes", 1, 120],
    ["duree_alarme", "Durée de l'alarme", "secondes", 2, 120],
    ["delai_anomalies", "Délai entre deux anomalies du même capteur", "secondes", 0, 60],
    ["retour_normale", "Retour à la normale sous", "x le seuil", 0.1, 0.95]
  ],
  fonctionnement: [
    ["duree_calibration", "Durée de la calibration", "secondes", 5, 120],
    ["intervalle_mesures", "Temps entre deux mesures", "secondes", 1, 10],
    ["conservation_jours", "Conservation des mesures", "jours", 1, 90]
  ]
};

let reglagesActuels = {};

function message(texte, ok) {
  const m = document.getElementById("message");
  m.textContent = texte;
  m.className = "message " + (ok ? "ok" : "err");
}

// Crée les champs du formulaire à partir de CHAMPS
function creerChamps() {
  for (const groupe in CHAMPS) {
    document.getElementById(groupe).innerHTML = CHAMPS[groupe].map(([nom, texte, unite, min, max]) => `
      <label>${texte}
        <input type="number" name="${nom}" min="${min}" max="${max}" step="any" required>
        <small>${unite} · entre ${min} et ${max}</small>
      </label>`).join("");
  }
}

async function chargerReglages() {
  try {
    reglagesActuels = await lire("reglages");
  } catch (e) {
    message(e.message, false);
    return;
  }
  for (const nom in reglagesActuels) {
    const champ = document.querySelector(`input[name="${nom}"]`);
    if (champ) champ.value = reglagesActuels[nom];
  }
}

async function enregistrer(event) {
  event.preventDefault();               // sinon le formulaire recharge la page
  const modifies = {};
  document.querySelectorAll("#formulaire input").forEach(champ => {
    const valeur = Number(champ.value);
    if (valeur !== reglagesActuels[champ.name]) modifies[champ.name] = valeur;
  });
  if (Object.keys(modifies).length === 0) {
    message("Aucune modification.", true);
    return;
  }
  try {
    reglagesActuels = await envoyer("reglages", { reglages: modifies });
    if (reglagesActuels) message("Réglages enregistrés.", true);
  } catch (e) {
    message(e.message, false);
  }
  chargerReglages();
}

// Boutons "Tester l'alarme" et "Recalibrer"
async function action(chemin) {
  try {
    const reponse = await envoyer(chemin);
    if (reponse) message(reponse.message, true);
  } catch (e) {
    message(e.message, false);
  }
}

// Quatre cases en haut : état du boîtier
async function chargerSysteme() {
  let etat;
  try {
    etat = await lire("etat");
  } catch (e) {
    document.getElementById("systeme").innerHTML =
      '<div class="stat"><div class="label">Boîtier</div><div class="value">Hors ligne</div></div>';
    return;
  }
  const statuts = { surveillance: "Surveillance", calibration: "Calibration", anomalie: "Anomalie",
                    alarme: "Alarme", erreur: "Capteur en panne", demarrage: "Démarrage" };
  const pannes = etat.erreurs;
  const cases = [
    ["Boîtier", etat.bloque ? "Bloqué" : "En ligne", etat.mode === "simulation" ? "mode simulation" : "vrais capteurs"],
    ["État", etat.test ? "Test alarme" : statuts[etat.statut], etat.alerte ? "alarme n° " + etat.alerte : "pas d'alarme"],
    ["Dernière mesure", etat.heure ? new Date(etat.heure * 1000).toLocaleTimeString("fr-FR") : "—", "mise à jour toutes les 2 s"],
    ["Capteurs", pannes.length ? "À vérifier" : "OK", pannes.length ? pannes.join(", ") : "tout répond"]
  ];
  document.getElementById("systeme").innerHTML = cases.map(([titre, valeur, detail]) => `
    <div class="stat">
      <div class="label">${titre}</div>
      <div class="value" style="font-size:22px">${valeur}</div>
      <div class="unit">${detail}</div>
    </div>`).join("");
}

document.addEventListener("DOMContentLoaded", () => {
  creerChamps();
  // Le jeton tapé ici sert pour toutes les actions (gardé jusqu'à la fermeture de l'onglet)
  const champJeton = document.getElementById("jeton");
  champJeton.value = sessionStorage.getItem("jeton") || "";
  champJeton.addEventListener("input", () => sessionStorage.setItem("jeton", champJeton.value.trim()));
  chargerReglages();
  chargerSysteme();
  setInterval(chargerSysteme, 2000);
});
