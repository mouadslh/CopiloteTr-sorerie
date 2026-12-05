import { useEffect, useState } from "react";
import { api } from "./api.js";
import "./landing.css";

const offres = [
  { nom: "Clarté", prix: 249, description: "Les repères essentiels pour garder le cap.", points: ["Vue d’ensemble de la trésorerie", "Suivi des factures et règlements", "Prévision sur 13 semaines"], cta: "Découvrir Tadbir" },
  { nom: "Pilotage", prix: 590, description: "Pour anticiper et décider avec confiance.", points: ["Tout le pack Clarté", "Trois scénarios de prévision", "Alertes et recommandations", "Assistant de trésorerie"], cta: "Demander une démo", vedette: true },
  { nom: "Accompagnement", prix: 1290, description: "Un cadre plus proche pour votre équipe.", points: ["Tout le pack Pilotage", "Imports PDF et Excel", "Exports et historique des opérations", "Accompagnement au démarrage"], cta: "Parler à Tadbir" },
];

function MarqueLanding() {
  return <a className="landing-brand" href="#accueil" aria-label="Tadbir, accueil"><span className="landing-brand-mark">t</span><span>Tadbir</span></a>;
}

function SceneTresorerie() {
  return <div className="scene-card" aria-hidden="true">
    <div className="scene-sun"/><div className="scene-haze"/>
    <div className="scene-city city-back"><i/><i/><i/><i/><i/><i/><i/></div>
    <div className="scene-city city-front"><i/><i/><i/><i/><i/><i/><i/><i/><i/></div>
    <div className="scene-road"><span/><span/><span/></div>
    <div className="scene-caption"><span>VOTRE CAP, ENFIN LISIBLE</span><strong>Voir venir change tout.</strong></div>
    <div className="scene-mini-panel"><div className="scene-mini-head"><span>TRÉSORERIE PRÉVISIONNELLE</span><b>13 semaines</b></div><strong>+ 184 600 <small>MAD</small></strong><svg viewBox="0 0 260 58" preserveAspectRatio="none"><path d="M1 47 C25 42 29 25 53 31 S84 41 104 27 S143 32 161 17 S195 26 215 12 S243 14 259 4"/><path className="scene-fill" d="M1 47 C25 42 29 25 53 31 S84 41 104 27 S143 32 161 17 S195 26 215 12 S243 14 259 4 V58 H1Z"/></svg><div className="scene-mini-foot"><span>AUJOURD’HUI</span><span>À 13 SEMAINES</span></div></div>
  </div>;
}

export default function Landing({ onLogin }) {
  const [introVisible, setIntroVisible] = useState(() => {
    try { return !sessionStorage.getItem("tadbir-intro-seen") && !window.matchMedia("(prefers-reduced-motion: reduce)").matches; }
    catch { return false; }
  });
  const [introLeaving, setIntroLeaving] = useState(false);
  const [annuel, setAnnuel] = useState(false);
  const [offre, setOffre] = useState("Pilotage");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [erreur, setErreur] = useState("");

  useEffect(() => {
    if (!introVisible) return undefined;
    const quitter = window.setTimeout(() => setIntroLeaving(true), 2050);
    const terminer = window.setTimeout(() => {
      try { sessionStorage.setItem("tadbir-intro-seen", "1"); } catch { /* stockage optionnel */ }
      setIntroVisible(false);
    }, 2700);
    function clavier(event) {
      if (event.key === "Escape") {
        window.clearTimeout(quitter); window.clearTimeout(terminer);
        try { sessionStorage.setItem("tadbir-intro-seen", "1"); } catch { /* stockage optionnel */ }
        setIntroVisible(false);
      }
    }
    window.addEventListener("keydown", clavier);
    return () => { window.clearTimeout(quitter); window.clearTimeout(terminer); window.removeEventListener("keydown", clavier); };
  }, [introVisible]);

  function passerIntro() {
    try { sessionStorage.setItem("tadbir-intro-seen", "1"); } catch { /* stockage optionnel */ }
    setIntroVisible(false);
  }

  function choisirOffre(nom) {
    setOffre(nom);
    document.getElementById("demo")?.scrollIntoView({ behavior: "smooth" });
  }

  async function envoyer(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const champs = Object.fromEntries(new FormData(form));
    champs.offre = offre;
    setBusy(true); setErreur(""); setMessage("");
    try {
      const resultat = await api("/api/demo-request", { method: "POST", body: JSON.stringify(champs) });
      setMessage(resultat.message);
      form.reset();
      setOffre("Pilotage");
    } catch (err) { setErreur(err.message); }
    finally { setBusy(false); }
  }

  return <main className="landing-page" id="accueil">
    {introVisible && <div className={`landing-opening ${introLeaving ? "opening-leaving" : ""}`} role="dialog" aria-modal="true" aria-label="Introduction Tadbir">
      <div className="opening-sky"/><div className="opening-horizon opening-horizon-one"/><div className="opening-horizon opening-horizon-two"/><div className="opening-sun"/><div className="opening-beam"/>
      <div className="opening-center"><span className="opening-overline">CASABLANCA · PILOTAGE DE TRÉSORERIE</span><div className="opening-wordmark"><span>t</span> Tadbir</div><h2>Le temps<br/>de <em>voir venir.</em></h2><span className="opening-rule"/></div>
      <div className="opening-bottom"><span>UNE MEILLEURE VISIBILITÉ COMMENCE ICI</span><button onClick={passerIntro}>Passer l’introduction <b>→</b></button></div>
    </div>}
    <header className="landing-nav"><MarqueLanding/><nav aria-label="Navigation principale"><a href="#approche">Notre approche</a><a href="#offres">Les offres</a><a href="#demo">Demander une démo</a></nav><a className="landing-login" href="/login" onClick={(event) => { event.preventDefault(); onLogin(); }}>Connexion <span>↗</span></a></header>

    <section className="landing-hero">
      <div className="hero-copy"><span className="landing-kicker"><i/> LE PILOTAGE FINANCIER DES PME</span><h1>Les bonnes décisions<br/>commencent <em>avant</em><br/>les urgences.</h1><p>Une lecture claire de votre trésorerie, des encaissements à venir et des choix qui comptent. Pour diriger avec un peu plus d’avance.</p><div className="hero-actions"><a className="landing-button landing-button-light" href="#demo">Voir Tadbir en action <span>→</span></a><a className="hero-secondary" href="#approche">Découvrir l’approche <span>↓</span></a></div><div className="hero-proof"><span className="proof-dots"><i/><i/><i/></span><span>Imaginé pour la réalité des PME marocaines</span></div></div>
      <SceneTresorerie/>
      <span className="hero-index">01 — 04</span>
    </section>

    <section className="landing-intro" id="approche"><div className="intro-number">01 <span>/ NOTRE APPROCHE</span></div><div className="intro-content"><h2>Le chiffre d’aujourd’hui.<br/><em>La visibilité de demain.</em></h2><p>Les retards de paiement, les sorties qui s’accumulent et les prévisions dispersées rendent les décisions plus difficiles. Tadbir rassemble ces signaux dans un espace conçu pour les suivre sans perdre le fil.</p><a href="#offres" className="underlined-link">Une gestion plus lisible <span>↗</span></a></div><div className="intro-stamp"><span>CONÇU AU<br/>MAROC</span><b>تدبير</b></div></section>

    <section className="landing-method"><div className="method-heading"><span className="landing-kicker dark-kicker">02 / COMMENT ÇA PREND FORME</span><h2>Du mouvement<br/>à une <em>direction.</em></h2></div><div className="method-steps"><article><span>01</span><h3>Rassemblez</h3><p>Factures, paiements et flux prévus prennent place dans le même espace.</p></article><article><span>02</span><h3>Comprenez</h3><p>Une vue synthétique montre ce qui est disponible, attendu et à surveiller.</p></article><article><span>03</span><h3>Anticipez</h3><p>Trois hypothèses de trésorerie aident à préparer la suite, sans la présenter comme certaine.</p></article></div><div className="method-rule"/></section>

    <section className="landing-pricing" id="offres"><div className="pricing-heading"><div><span className="landing-kicker dark-kicker">03 / UN MODÈLE SIMPLE</span><h2>Une offre à la mesure<br/>de votre <em>rythme.</em></h2></div><div className="billing-switch" role="group" aria-label="Fréquence de facturation"><button className={!annuel ? "selected" : ""} onClick={() => setAnnuel(false)}>Au mois</button><button className={annuel ? "selected" : ""} onClick={() => setAnnuel(true)}>À l’année <span>−2 mois</span></button></div></div><p className="pricing-note">Des tarifs de lancement indicatifs, en MAD hors taxes. Deux mois offerts avec un engagement annuel.</p>
      <div className="price-grid">{offres.map((pack, index) => <article className={`price-card ${pack.vedette ? "price-featured" : ""}`} key={pack.nom}><div className="price-card-top"><span className="price-index">0{index + 1} / OFFRE</span>{pack.vedette && <span className="price-ribbon">LE PLUS CHOISI</span>}</div><h3>{pack.nom}</h3><p className="price-description">{pack.description}</p><div className="price-value"><strong>{annuel ? Math.round(pack.prix * 10 / 12) : pack.prix}</strong><span>MAD <small>/ mois</small></span></div>{annuel ? <p className="annual-detail"><s>{pack.prix * 12} MAD</s> <b>{pack.prix * 10} MAD / an</b><span>Vous économisez {pack.prix * 2} MAD (−16,7 %)</span></p> : <p className="annual-detail">Facturation mensuelle, sans surprise.</p>}<ul>{pack.points.map(point => <li key={point}><span>✓</span>{point}</li>)}</ul><button className={pack.vedette ? "price-cta featured-cta" : "price-cta"} onClick={() => choisirOffre(pack.nom)}>{pack.cta}<span>→</span></button></article>)}</div><p className="pricing-footnote">Les tarifs présentés sont une proposition commerciale. Les fonctionnalités et limites finales sont définies avec vous pendant la démonstration.</p>
    </section>

    <section className="landing-demo" id="demo"><div className="demo-copy"><span className="landing-kicker">04 / À VOUS DE VOIR</span><h2>Parlons de votre<br/><em>prochaine étape.</em></h2><p>Une courte démonstration suffit pour voir si Tadbir correspond à votre façon de gérer la trésorerie.</p><div className="demo-aside"><span className="demo-aside-mark">t</span><span>Un échange humain.<br/>Des réponses concrètes.</span></div></div><form className="demo-form" onSubmit={envoyer}><div className="demo-form-heading"><span>DEMANDE DE DÉMONSTRATION</span><strong>Quelques détails, et on se parle.</strong></div>{erreur && <p className="demo-feedback demo-error" role="alert">{erreur}</p>}{message && <p className="demo-feedback demo-success" role="status">{message}</p>}<div className="demo-fields"><label>Votre nom<input name="nom" autoComplete="name" placeholder="Nom et prénom" required maxLength="120"/></label><label>E-mail professionnel<input name="email" type="email" autoComplete="email" placeholder="vous@entreprise.ma" required maxLength="254"/></label><label>Entreprise<input name="entreprise" autoComplete="organization" placeholder="Nom de votre entreprise" required maxLength="160"/></label><label>Téléphone <span>(facultatif)</span><input name="telephone" type="tel" autoComplete="tel" placeholder="+212 6…" maxLength="30"/></label><label className="demo-select-label">Offre qui vous intéresse<select name="offre" value={offre} onChange={(event) => setOffre(event.target.value)}>{offres.map(pack => <option key={pack.nom}>{pack.nom}</option>)}</select></label><label className="demo-message-label">Un sujet à aborder ? <span>(facultatif)</span><textarea name="message" rows="3" maxLength="1200" placeholder="Votre enjeu de trésorerie, en quelques mots…"/></label><label className="demo-trap" aria-hidden="true">Site internet<input name="site_web" tabIndex="-1" autoComplete="off"/></label></div><button className="landing-button landing-button-dark" disabled={busy}>{busy ? "Envoi en cours…" : "Demander ma démo"}<span>→</span></button><small className="demo-privacy">Vos informations servent uniquement à donner suite à votre demande.</small></form></section>

    <footer className="landing-footer"><MarqueLanding/><span>Une meilleure visibilité. Des décisions plus sereines.</span><div><a href="#approche">Notre approche</a><a href="#offres">Offres</a><a href="/login" onClick={(event) => { event.preventDefault(); onLogin(); }}>Connexion</a></div><small>© {new Date().getFullYear()} Tadbir · Casablanca, Maroc</small></footer>
  </main>;
}
