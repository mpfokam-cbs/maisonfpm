// ═══════════════════════════════════════════
//  ÉTAT DU FORMULAIRE
// ═══════════════════════════════════════════
const formState = {
  surface:  120,
  chambres: 3,
  sdb:      1,
  etages:   0,
  style:    "moderne",
  extras:   ["garage", "cuisine-ouverte"]
};

// ═══════════════════════════════════════════
//  NAVIGATION ENTRE ÉTAPES
// ═══════════════════════════════════════════
function goStep(n) {
  // Cacher toutes les étapes
  document.querySelectorAll(".form-step").forEach(s => s.classList.remove("active"));
  document.querySelectorAll(".ps-step").forEach(s => {
    s.classList.remove("active");
    // Marquer les étapes précédentes comme "done"
    const stepN = parseInt(s.dataset.step);
    if (stepN < n) {
      s.classList.add("done");
      s.querySelector("span").textContent = "✓";
    } else {
      s.classList.remove("done");
      s.querySelector("span").textContent = stepN;
    }
  });

  document.getElementById("step" + n).classList.add("active");

  const activeStep = document.querySelector(`.ps-step[data-step="${n}"]`);
  if (activeStep) activeStep.classList.add("active");

  // Scroll vers le haut du formulaire
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// ═══════════════════════════════════════════
//  SÉLECTION CARTE (étages, style)
// ═══════════════════════════════════════════
function selectChoice(el, field) {
  // Désactiver tous les choix du même groupe
  document.querySelectorAll(`[data-field="${field}"]`).forEach(c => c.classList.remove("active"));
  el.classList.add("active");

  // Mettre à jour le champ hidden et l'état
  const val = el.dataset.val;
  const input = document.getElementById(field);
  if (input) input.value = val;
  formState[field] = field === "etages" ? parseInt(val) : val;

  updateRecap();
}

// ═══════════════════════════════════════════
//  COMPTEUR (chambres, sdb)
// ═══════════════════════════════════════════
function changeCount(field, delta) {
  const min = 1;
  const max = field === "sdb" ? 4 : 6;
  formState[field] = Math.max(min, Math.min(max, formState[field] + delta));

  document.getElementById(field + "Val").textContent = formState[field];
  document.getElementById(field).value = formState[field];

  updateRecap();
}

// ═══════════════════════════════════════════
//  MISE À JOUR RÉCAPITULATIF
// ═══════════════════════════════════════════
function updateRecap() {
  const surfEl = document.getElementById("r-surface");
  if (surfEl) surfEl.textContent = formState.surface + " m²";

  const chEl = document.getElementById("r-chambres");
  if (chEl) chEl.textContent = formState.chambres;

  const sdbEl = document.getElementById("r-sdb");
  if (sdbEl) sdbEl.textContent = formState.sdb;

  const etEl = document.getElementById("r-etages");
  if (etEl) etEl.textContent = formState.etages === 0 ? "Plain-pied" : "R+1";

  const stEl = document.getElementById("r-style");
  if (stEl) stEl.textContent = capitalize(formState.style);

  const extEl = document.getElementById("r-extras");
  if (extEl) {
    const checked = Array.from(document.querySelectorAll('input[name="extras"]:checked'))
      .map(i => capitalize(i.value.replace("-", " ")));
    extEl.textContent = checked.length > 0 ? checked.join(", ") : "Aucun";
    formState.extras = checked.map(e => e.toLowerCase().replace(" ", "-"));
  }
}

function capitalize(str) {
  return str.charAt(0).toUpperCase() + str.slice(1);
}

// Écouter les changements sur le slider surface
const surfaceInput = document.getElementById("surface");
if (surfaceInput) {
  surfaceInput.addEventListener("input", function () {
    formState.surface = parseInt(this.value);
    updateRecap();
  });
}

// Écouter les checkboxes extras
document.querySelectorAll('input[name="extras"]').forEach(cb => {
  cb.addEventListener("change", updateRecap);
});

// ═══════════════════════════════════════════
//  GÉNÉRATION — Appel Flask API
// ═══════════════════════════════════════════
async function generer() {
  // Récupérer tous les extras cochés
  const extras = Array.from(document.querySelectorAll('input[name="extras"]:checked'))
    .map(i => i.value);

  const payload = {
    surface:  parseInt(document.getElementById("surface").value),
    chambres: parseInt(document.getElementById("chambres").value),
    sdb:      parseInt(document.getElementById("sdb").value),
    etages:   parseInt(document.getElementById("etages").value),
    style:    document.getElementById("style").value,
    extras:   extras
  };

  // Afficher l'overlay de chargement
  const overlay = document.getElementById("loadingOverlay");
  overlay.classList.add("active");

  // Animer les étapes de chargement
  animerChargement();

  try {
    const response = await fetch("/api/generer", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(payload)
    });

    const data = await response.json();

    if (data.succes) {
      // Rediriger vers la page résultats
      window.location.href = data.redirect;
    } else if (data.aucun_resultat) {
      overlay.classList.remove("active");
      document.getElementById("noresultMsg").textContent = data.erreur;
      document.getElementById("noresultOverlay").style.display = "flex";
    } else {
      overlay.classList.remove("active");
      alert("Erreur lors de la génération : " + data.erreur);
    }

  } catch (err) {
    overlay.classList.remove("active");
    alert("Erreur de connexion au serveur. Vérifiez que Flask est démarré.");
  }
}

// Animation des étapes de chargement
function animerChargement() {
  const steps = ["ls1", "ls2", "ls3", "ls4"];
  const delais = [0, 1200, 2500, 3800];

  steps.forEach((id, i) => {
    setTimeout(() => {
      // Marquer la précédente comme done
      if (i > 0) {
        const prev = document.getElementById(steps[i - 1]);
        if (prev) { prev.classList.remove("active"); prev.classList.add("done"); }
      }
      const el = document.getElementById(id);
      if (el) el.classList.add("active");
    }, delais[i]);
  });
}

// Init récapitulatif au chargement
updateRecap();
