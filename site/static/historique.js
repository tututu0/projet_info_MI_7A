const X0 = 34, X1 = 812;

async function chargerHistorique() {
  const heures = document.getElementById("heures").value;
  const type = document.getElementById("type").value;
  let donnees;
  try {
    donnees = await lire("historique", { heures: heures, type: type });
  } catch (e) {
    document.getElementById("alertes").innerHTML = `<tr><td colspan="4" class="empty">${e.message}</td></tr>`;
    document.getElementById("anomalies").innerHTML = `<tr><td colspan="4" class="empty">${e.message}</td></tr>`;
    return;
  }
  afficherCompteurs(donnees.compte);
  dessinerTemps(donnees.par_tranche, heures);
  afficherAlertes(donnees.alertes);
  afficherAnomalies(donnees.anomalies);
}

// Une case par capteur avec le nombre d'anomalies
function afficherCompteurs(compte) {
  document.getElementById("compteurs").innerHTML = Object.keys(NOMS).map(type => `
    <div class="stat">
      <div class="label"><span class="swatch" style="background:${COULEURS[type]}"></span>${NOMS[type]}</div>
      <div class="value">${compte[type]}</div>
      <div class="unit">anomalie${compte[type] > 1 ? "s" : ""}</div>
    </div>`).join("");
}

// Graphique en escalier : nombre d'anomalies par heure (ou par minute)
function dessinerTemps(tranches, heures) {
  const fin = Date.now();
  const debut = fin - heures * 3600e3;
  const pas = heures === "1" ? 60e3 : 3600e3;    // une minute ou une heure
  const total = tranches.reduce((somme, t) => somme + t.valeur, 0);
  document.getElementById("total").textContent = `${total} anomalie${total > 1 ? "s" : ""} au total`;
  document.getElementById("sousTitre").textContent =
    "Nombre d'anomalies par " + (heures === "1" ? "minute" : "heure");

  // Graduation du haut : un multiple de 4 pour avoir des nombres ronds
  const max = Math.ceil(Math.max(4, ...tranches.map(t => t.valeur)) / 4) * 4;
  for (let i = 0; i < 4; i++) {
    document.getElementById("h" + i).textContent = max * (4 - i) / 4;
  }

  const xDe = t => X0 + (t - debut) / (fin - debut) * (X1 - X0);
  const yDe = v => 118 - v / max * 104;
  let ligne = `M ${X0} 118`;
  for (const t of tranches) {
    const x = Math.max(X0, xDe(new Date(t.horodatage.replace(" ", "T")).getTime()));
    ligne += ` H ${x} V ${yDe(t.valeur)} H ${Math.min(X1, x + pas / (fin - debut) * (X1 - X0))} V 118`;
  }
  ligne += ` H ${X1}`;
  document.getElementById("tempsLigne").setAttribute("d", ligne);
  document.getElementById("tempsZone").setAttribute("d", ligne + " Z");

  // 6 dates sous le graphique
  const axe = document.getElementById("tempsAxe");
  axe.innerHTML = "";
  const format = heures === "1" || heures === "24"
    ? { hour: "2-digit", minute: "2-digit" } : { weekday: "short", day: "numeric" };
  for (let i = 0; i < 6; i++) {
    const f = i / 5;
    const texte = document.createElementNS("http://www.w3.org/2000/svg", "text");
    texte.setAttribute("x", X0 + f * (X1 - X0));
    texte.setAttribute("y", 137);
    texte.setAttribute("text-anchor", i === 0 ? "start" : i === 5 ? "end" : "middle");
    texte.textContent = new Date(debut + f * (fin - debut)).toLocaleString("fr-FR", format);
    axe.appendChild(texte);
  }
}

function etiquette(type) {
  return `<span class="tag"><span class="swatch" style="background:${COULEURS[type]}"></span> ${NOMS[type]}</span>`;
}

function afficherAlertes(alertes) {
  const lignes = alertes.map(a => `<tr>
      <td>${formatDate(a.date_heure)}</td>
      <td>${a.types.map(etiquette).join("") || "—"}</td>
      <td>${a.statut_alerte === "activee"
            ? '<span class="tag orange">en cours</span>'
            : '<span class="tag">terminée</span>'}</td>
      <td class="hide-sm">${a.date_fin ? formatDate(a.date_fin) : "—"}</td>
    </tr>`);
  document.getElementById("alertes").innerHTML = lignes.join("")
    || '<tr><td colspan="4" class="empty">Aucune alarme sur cette période.</td></tr>';
}

function afficherAnomalies(anomalies) {
  const lignes = anomalies.map(a => `<tr>
      <td>${formatDate(a.date_heure)}</td>
      <td>${etiquette(a.type)}</td>
      <td>${formatValeur(a.type, a.valeur)}</td>
      <td>${a.idAlerte ? '<span class="tag orange">n° ' + a.idAlerte + "</span>" : "—"}</td>
    </tr>`);
  document.getElementById("anomalies").innerHTML = lignes.join("")
    || '<tr><td colspan="4" class="empty">Aucune anomalie sur cette période.</td></tr>';
}

document.addEventListener("DOMContentLoaded", () => {
  chargerHistorique();
  setInterval(chargerHistorique, 30000);   // mise à jour toutes les 30 secondes
});
