let jetonCsrf = "";

async function actualiserCsrf() {
  const reponse = await fetch("/api/csrf", { credentials: "same-origin" });
  const donnees = await reponse.json();
  jetonCsrf = donnees.csrf_token;
}

export async function api(path, options = {}) {
  const methode = (options.method || "GET").toUpperCase();
  if (methode !== "GET" && !jetonCsrf) await actualiserCsrf();
  const entetes = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData)) {
    entetes.set("Content-Type", "application/json");
  }
  if (methode !== "GET") entetes.set("X-CSRF-Token", jetonCsrf);
  const reponse = await fetch(path, {
    ...options,
    method: methode,
    headers: entetes,
    credentials: "same-origin",
  });
  const donnees = await reponse.json().catch(() => ({}));
  if (donnees.csrf_token) jetonCsrf = donnees.csrf_token;
  if (!reponse.ok) {
    const erreur = new Error(donnees.error || "Une erreur est survenue.");
    erreur.status = reponse.status;
    erreur.code = donnees.code;
    throw erreur;
  }
  return donnees;
}

export async function initialiserApi() {
  await actualiserCsrf();
  try {
    return (await api("/api/me")).user;
  } catch (erreur) {
    if (erreur.status === 401) return null;
    throw erreur;
  }
}

export async function telecharger(path, nomFichier) {
  const reponse = await fetch(path, { credentials: "same-origin" });
  if (!reponse.ok) {
    const donnees = await reponse.json().catch(() => ({}));
    throw new Error(donnees.error || "Le téléchargement a échoué.");
  }
  const lien = document.createElement("a");
  lien.href = URL.createObjectURL(await reponse.blob());
  lien.download = nomFichier;
  lien.click();
  setTimeout(() => URL.revokeObjectURL(lien.href), 1000);
}
