// ---------- Fonctions utilisées par les 3 pages ----------

const NOMS = { luminosite: "Luminosité", son: "Son", temperature: "Température", mouvement: "Mouvement" };
const COULEURS = { luminosite: "#287b91", son: "#8066b0", temperature: "#e58b45", mouvement: "#329b78" };

// Thème clair / sombre, gardé en mémoire dans le navigateur
function setTheme(theme) {
  document.documentElement.classList.toggle("dark", theme === "dark");
  document.getElementById("lightBtn").classList.toggle("active", theme === "light");
  document.getElementById("darkBtn").classList.toggle("active", theme === "dark");
  localStorage.setItem("theme", theme);
}

// Petite ligne en bas de page : le boîtier répond-il ?
function majConnexion(enLigne, texte = "") {
  document.getElementById("connexion").innerHTML = enLigne
    ? `<span class="dot"></span>Données en direct du boîtier${texte}`
    : `<span class="dot off"></span>Le boîtier ne répond pas`;
}

// Lire des données : lire("historique", {heures: 24})
async function lire(chemin, parametres = {}) {
  const res = await fetch(`/api/${chemin}?` + new URLSearchParams(parametres));
  const donnees = await res.json();
  majConnexion(res.status !== 503);
  if (!res.ok) throw new Error(donnees.error);
  return donnees;
}

// Envoyer une action protégée par le jeton : envoyer("alarme/couper")
async function envoyer(chemin, donnees = {}) {
  let jeton = sessionStorage.getItem("jeton");
  if (!jeton) {
    jeton = prompt("Jeton d'administration :");
    if (!jeton) return null;
  }
  const res = await fetch(`/api/${chemin}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...donnees, jeton: jeton })
  });
  const reponse = await res.json();
  if (res.status === 401) sessionStorage.removeItem("jeton");   // mauvais jeton : on le redemandera
  else sessionStorage.setItem("jeton", jeton);
  if (!res.ok) throw new Error(reponse.error);
  return reponse;
}

// Bouton "Couper l'alarme" (vue d'ensemble et réglages)
async function couperAlarme() {
  try {
    const reponse = await envoyer("alarme/couper");
    if (reponse) alert(reponse.message);
  } catch (e) {
    alert(e.message);
  }
}

// Affichage des dates et des valeurs
function formatDate(texte) {
  return new Date(texte.replace(" ", "T")).toLocaleString("fr-FR",
    { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function formatValeur(type, valeur) {
  if (valeur === null || valeur === undefined) return "—";
  if (type === "mouvement") return valeur ? "Détecté" : "Aucun";
  if (type === "temperature") return valeur.toFixed(1) + " °C";
  return Math.round(valeur) + " %";
}

document.addEventListener("DOMContentLoaded", () => {
  setTheme(localStorage.getItem("theme") || "light");
});
