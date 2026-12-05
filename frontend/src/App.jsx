import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api, initialiserApi, telecharger } from "./api.js";
import Landing from "./Landing.jsx";

const mad = (valeur) =>
  new Intl.NumberFormat("fr-MA", { style: "currency", currency: "MAD", maximumFractionDigits: 0 }).format(Number(valeur || 0));
const dateFr = (valeur) => valeur ? new Intl.DateTimeFormat("fr-MA", { dateStyle: "medium" }).format(new Date(`${valeur}T12:00:00`)) : "—";

function Marque({ compact = false }) {
  return <a className={`brand ${compact ? "brand-compact" : ""}`} href="/landing" aria-label="Tadbir — page d’accueil"><span className="brand-mark">t</span><span>Tadbir</span></a>;
}

function SidebarIcon({ name }) {
  const traits = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" };
  const formes = {
    building: <><path d="M3 21h18"/><path d="M5 21V7l8-4v18"/><path d="M19 21V11l-6-4"/><path d="M8 9h.01M8 12h.01M8 15h.01M8 18h.01M16 13h.01M16 16h.01M16 19h.01"/></>,
    home: <><path d="m3 10 9-7 9 7"/><path d="M5 9v12h14V9"/><path d="M9 21v-7h6v7"/></>,
    users: <><path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="4"/><path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></>,
    invoice: <><path d="M6 3h9l4 4v14H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M14 3v5h5M8 12h8M8 16h8"/></>,
    payment: <><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h4"/></>,
    cashflow: <><path d="M7 7h14l-4-4M17 17H3l4 4"/><path d="M21 7 17 3M3 17l4 4"/></>,
    actions: <><path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3Z"/><path d="m19 14 1.1 2.9L23 18l-2.9 1.1L19 22l-1.1-2.9L15 18l2.9-1.1L19 14Z"/></>,
    assistant: <><path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/><path d="m12 7 .9 2.6L15.5 11l-2.6.9L12 14.5l-.9-2.6L8.5 11l2.6-.9L12 7Z"/></>,
    upload: <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5M12 3v12"/></>,
  };
  return <svg className="sidebar-svg-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false" {...traits}>{formes[name] || formes.building}</svg>;
}

function Message({ message, type = "error", onClose }) {
  if (!message) return null;
  return <div className={`notice notice-${type}`} role="status"><span>{message}</span><button className="icon-button" onClick={onClose} aria-label="Fermer">×</button></div>;
}

function Login({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [erreur, setErreur] = useState("");
  const [chargement, setChargement] = useState(false);
  const [oubli, setOubli] = useState(false); const [messageOubli, setMessageOubli] = useState("");
  async function envoyer(event) {
    event.preventDefault(); setErreur(""); setChargement(true);
    try { await api("/api/login", { method: "POST", body: JSON.stringify({ email, password }) }); await onLogin(); }
    catch (err) { setErreur(err.message); }
    finally { setChargement(false); }
  }
  async function demanderLien(event) { event.preventDefault(); setErreur(""); setChargement(true); try { const reponse = await api("/api/password/forgot", { method: "POST", body: JSON.stringify({ email }) }); setMessageOubli(reponse.message); } catch (err) { setErreur(err.message); } finally { setChargement(false); } }
  return <main className="auth-page">
    <div className="auth-art"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><span className="art-spark">✳</span>
      <div className="art-copy"><Marque/><p className="eyebrow">LE PILOTAGE, PLUS CLAIR</p><h1>Votre trésorerie<br/>prend une<br/><em>meilleure direction.</em></h1><p>Les bons repères pour avancer sereinement.</p></div>
      <span className="art-footer">Simplement, mieux gérer.</span>
    </div>
    <div className="auth-panel"><div className="auth-form-wrap"><div className="mobile-brand"><Marque/></div><span className="eyebrow">BON RETOUR</span><h2>Connectez-vous</h2><p className="muted">Accédez à votre espace Tadbir sécurisé.</p>
      <Message message={erreur} onClose={() => setErreur("")}/>
      {oubli ? <form className="form-stack" onSubmit={demanderLien}><label>Adresse e-mail de votre compte<input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus/></label><button className="button button-primary button-wide" disabled={chargement}>{chargement ? "Envoi…" : "Envoyer le lien de réinitialisation"}</button>{messageOubli && <p className="muted">{messageOubli}</p>}<button type="button" className="text-button" onClick={()=>{setOubli(false);setMessageOubli("")}}>Retour à la connexion</button></form> : <><form className="form-stack" onSubmit={envoyer}>
        <label>Adresse e-mail<input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus/></label>
        <label>Mot de passe<input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required/></label>
        <button className="button button-primary button-wide" disabled={chargement}>{chargement ? "Connexion…" : "Se connecter"}<span aria-hidden="true">→</span></button>
      </form><button className="text-button" onClick={()=>{setOubli(true);setErreur("")}}>Mot de passe oublié ?</button></>}<p className="auth-footnote">Votre espace Tadbir est privé. Le lien envoyé pour réinitialiser le mot de passe est valable 30 minutes et ne peut être utilisé qu’une seule fois.</p>
    </div></div>
  </main>;
}

function MotDePasse({ onDone, onLogout }) {
  const [newPassword, setNewPassword] = useState(""); const [confirm, setConfirm] = useState(""); const [error, setError] = useState("");
  async function save(event) {
    event.preventDefault(); setError("");
    try { await api("/api/password", { method: "POST", body: JSON.stringify({ new_password: newPassword, confirm_password: confirm }) }); await onDone(); }
    catch (err) { setError(err.message); }
  }
  return <main className="auth-page"><div className="auth-panel auth-panel-centered"><div className="auth-form-wrap"><Marque/><span className="eyebrow">SÉCURISATION DU COMPTE</span><h2>Choisissez votre mot de passe</h2><p className="muted">Votre administrateur vous a remis un accès temporaire. Créez maintenant un mot de passe personnel de 12 caractères minimum.</p><Message message={error} onClose={() => setError("")}/><form className="form-stack" onSubmit={save}><label>Nouveau mot de passe<input type="password" autoComplete="new-password" minLength="12" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required/></label><label>Confirmer le mot de passe<input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required/></label><button className="button button-primary button-wide">Enregistrer et continuer <span>→</span></button></form><button className="text-button" onClick={onLogout}>Se déconnecter</button></div></div></main>;
}

function ReinitialiserMotDePasse({ token, onDone }) {
  const [password, setPassword] = useState(""); const [confirm, setConfirm] = useState(""); const [error, setError] = useState(""); const [done, setDone] = useState(false); const [busy, setBusy] = useState(false);
  async function save(event) { event.preventDefault(); setError(""); setBusy(true); try { await api("/api/password/reset", { method: "POST", body: JSON.stringify({ token, new_password: password, confirm_password: confirm }) }); setDone(true); } catch (err) { setError(err.message); } finally { setBusy(false); } }
  return <main className="auth-page"><div className="auth-panel auth-panel-centered"><div className="auth-form-wrap"><Marque/><span className="eyebrow">RÉCUPÉRATION DU COMPTE</span><h2>Nouveau mot de passe</h2>{done ? <><p className="muted">Votre mot de passe a été mis à jour. Vous pouvez vous connecter.</p><button className="button button-primary button-wide" onClick={onDone}>Retour à la connexion →</button></> : <><p className="muted">Choisissez un mot de passe personnel d’au moins 12 caractères.</p><Message message={error}/><form className="form-stack" onSubmit={save}><label>Nouveau mot de passe<input type="password" autoComplete="new-password" minLength="12" value={password} onChange={(e)=>setPassword(e.target.value)} required/></label><label>Confirmer<input type="password" autoComplete="new-password" value={confirm} onChange={(e)=>setConfirm(e.target.value)} required/></label><button className="button button-primary button-wide" disabled={busy}>{busy?"Enregistrement…":"Réinitialiser le mot de passe"}</button></form></>}</div></div></main>;
}

function AppShell({ user, onLogout, children, nav = [], active, onNavigate, tenantName }) {
  return <div className="app-shell">
    <aside className="sidebar"><div className="side-brand"><Marque/></div><div className="side-label">ESPACE DE TRAVAIL</div><nav>{nav.map((item) => <button key={item.id} className={`nav-item ${active === item.id ? "active" : ""}`} onClick={() => onNavigate(item.id)}><span className="nav-icon"><SidebarIcon name={item.icon}/></span>{item.label}</button>)}</nav><div className="sidebar-bottom"><div className="secure-badge"><span className="secure-dot"/>{"Espace entreprise sécurisé"}</div><div className="user-mini"><div className="avatar">{user.nom?.[0]?.toUpperCase()}</div><div className="user-mini-info"><strong>{user.nom}</strong><span>{tenantName || (user.role === "superadmin" ? "Administration" : user.email)}</span></div><button className="icon-button" onClick={onLogout} title="Se déconnecter" aria-label="Se déconnecter">↗</button></div></div></aside>
    <main className="main-area"><header className="topbar"><div className="breadcrumbs"><span>Tadbir</span><span className="crumb-sep">/</span><strong>{tenantName || "Plateforme"}</strong></div><div className="topbar-right"><span className="live-label"><span className="secure-dot"/>Session sécurisée</span><div className="avatar avatar-small">{user.nom?.[0]?.toUpperCase()}</div></div></header><section className="page-content">{children}</section></main>
  </div>;
}

function Admin({ user, onLogout }) {
  const [tenants, setTenants] = useState([]); const [showForm, setShowForm] = useState(false); const [created, setCreated] = useState(null); const [error, setError] = useState(""); const [busy, setBusy] = useState(false); const [details, setDetails] = useState(null);
  const charger = useCallback(async () => { const data = await api("/api/admin/tenants"); setTenants(data.entreprises); }, []);
  useEffect(() => { charger().catch((err) => setError(err.message)); }, [charger]);
  async function creer(event) {
    event.preventDefault(); setError(""); setBusy(true);
    const form = new FormData(event.currentTarget); const donnees = Object.fromEntries(form.entries());
    const formulaire = event.currentTarget;
    try { const resultat = await api("/api/admin/tenants", { method: "POST", body: JSON.stringify(donnees) }); setCreated(resultat.acces_initial || { email: donnees.email_admin, invitation_envoyee: true }); setShowForm(false); formulaire.reset(); await charger(); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  async function toggle(tenant) {
    try { await api(`/api/admin/tenants/${tenant.id}/status`, { method: "POST", body: "{}" }); await charger(); }
    catch (err) { setError(err.message); }
  }
  const actifs = tenants.filter((tenant) => tenant.active).length;
  return <AppShell user={user} onLogout={onLogout} active="companies" onNavigate={() => {}} nav={[{ id: "companies", label: "Entreprises", icon: "building" }]}>
    <div className="page-heading"><div><span className="eyebrow">GESTION DE LA PLATEFORME</span><h1>Les entreprises, en mieux.</h1><p className="muted">Gérez les espaces PME et leurs accès depuis un seul endroit.</p></div><button className="button button-primary" onClick={() => { setCreated(null); setShowForm(!showForm); }}>{showForm ? "Fermer" : <><span>＋</span> Créer une PME</>}</button></div>
    <GuideSection title="Administration des entreprises" steps={["Créez l’espace avec le nom, l’ICE, la ville et les coordonnées de l’administrateur PME.", "Transmettez les identifiants temporaires affichés après création.", "La PME choisit son mot de passe à sa première connexion. Vous pouvez suspendre ou réactiver son accès ici."]}/>
    <Message message={error} onClose={() => setError("")}/>
    {created && <div className="credential-card"><div className="credential-icon">✓</div><div className="credential-copy"><strong>{created.invitation_envoyee ? `Invitation envoyée à ${created.email}` : `Accès créé pour ${created.email}`}</strong><span>{created.invitation_envoyee ? "L’administrateur PME reçoit un lien sécurisé valable 48 heures pour définir son propre mot de passe." : "Transmettez ces identifiants à l’administrateur PME. Il devra choisir son propre mot de passe à la première connexion."}</span>{created.mot_de_passe_temporaire && <code>{created.mot_de_passe_temporaire}</code>}</div>{created.mot_de_passe_temporaire && <button className="button button-secondary" onClick={() => navigator.clipboard?.writeText(`${created.email}\n${created.mot_de_passe_temporaire}`)}>Copier les accès</button>}<button className="icon-button" onClick={() => setCreated(null)} aria-label="Masquer">×</button></div>}
    {showForm && <section className="panel create-panel"><div className="section-heading"><div><span className="eyebrow">NOUVEL ESPACE</span><h2>Créer un compte PME</h2><p className="muted">Un espace de données privé et un premier administrateur seront créés.</p></div><span className="panel-mark">＋</span></div><form className="form-grid" onSubmit={creer}><label>Nom de l'entreprise<input name="nom" required maxLength="200" placeholder="Ex. Atlas Menuiserie"/></label><label>ICE de l'entreprise<input name="ice" inputMode="numeric" pattern="[0-9]{15}" maxLength="15" required placeholder="15 chiffres"/></label><label>Ville<input name="ville" maxLength="100" required placeholder="Casablanca"/></label><div className="form-divider"><span>Administrateur de l'espace PME</span></div><label>Nom complet<input name="nom_admin" maxLength="160" required placeholder="Nom de la personne"/></label><label>E-mail professionnel<input name="email_admin" type="email" maxLength="254" required placeholder="nom@entreprise.ma"/></label><div className="form-actions"><button type="button" className="button button-quiet" onClick={() => setShowForm(false)}>Annuler</button><button className="button button-primary" disabled={busy}>{busy ? "Création…" : "Créer l'espace"}</button></div></form></section>}
    <div className="metric-grid metric-grid-admin"><Metric label="Espaces PME" value={tenants.length} detail="comptes enregistrés" icon="▦" onClick={()=>setDetails({title:"Espaces PME",children:<ul className="detail-steps">{tenants.map((t)=><li key={t.id}>{t.nom} · {t.ville} · {t.active?"actif":"suspendu"}</li>)}</ul>})}/><Metric label="Actifs" value={actifs} detail="accès disponibles" icon="↗" tone="green" onClick={()=>setDetails({title:"Espaces actifs",children:<ul className="detail-steps">{tenants.filter(t=>t.active).map((t)=><li key={t.id}>{t.nom} · {t.email_admin||"administrateur non renseigné"}</li>)}</ul>})}/><Metric label="Suspendus" value={tenants.length - actifs} detail="accès en pause" icon="Ⅱ" tone="sand" onClick={()=>setDetails({title:"Espaces suspendus",children:tenants.some(t=>!t.active)?<ul className="detail-steps">{tenants.filter(t=>!t.active).map((t)=><li key={t.id}>{t.nom} · {t.email_admin||"administrateur non renseigné"}</li>)}</ul>:<p className="muted">Aucun espace suspendu.</p>})}/></div>
    <section className="panel table-panel"><div className="section-heading"><div><h2>Espaces clients</h2><p className="muted">Les données de chaque PME sont stockées dans un fichier séparé.</p></div><span className="count-pill">{tenants.length} au total</span></div>
      {tenants.length ? <div className="table-wrap"><table><thead><tr><th>ENTREPRISE</th><th>ICE</th><th>ADMINISTRATEUR</th><th>VILLE</th><th>STATUT</th><th/></tr></thead><tbody>{tenants.map((tenant) => <tr key={tenant.id} className="row-interactive" title="Cliquez pour afficher le détail de l’espace" onClick={()=>setDetails({title:tenant.nom,children:<><p>ICE : <strong>{tenant.ice}</strong> · ville : <strong>{tenant.ville}</strong>.</p><p>Administrateur : {tenant.email_admin||"non renseigné"} · accès {tenant.active?"actif":"suspendu"}.</p><p className="muted">Chaque entreprise utilise une base de données distincte.</p></>})}><td><div className="company-cell"><div className="company-avatar">{tenant.nom.slice(0, 1).toUpperCase()}</div><strong>{tenant.nom}</strong></div></td><td className="mono">{tenant.ice}</td><td>{tenant.email_admin || "—"}</td><td>{tenant.ville}</td><td><span className={`status-pill ${tenant.active ? "status-active" : "status-paused"}`}><i/> {tenant.active ? "Actif" : "Suspendu"}</span></td><td onClick={(event)=>event.stopPropagation()}><button className={`text-button ${tenant.active ? "text-danger" : ""}`} onClick={() => toggle(tenant)}>{tenant.active ? "Suspendre" : "Réactiver"}</button></td></tr>)}</tbody></table></div> : <Empty icon="▦" title="Aucun espace PME pour le moment" text="Créez le premier espace pour accueillir une entreprise."/>}
    </section>
    {details && <DetailModal title={details.title} onClose={()=>setDetails(null)}>{details.children}</DetailModal>}
  </AppShell>;
}

function Metric({ label, value, detail, icon, tone = "", onClick }) {
  return <article className={`metric-card ${onClick ? "metric-card-interactive" : ""}`} role={onClick ? "button" : undefined} tabIndex={onClick ? 0 : undefined} onClick={onClick} onKeyDown={(event) => { if (onClick && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); onClick(); } }}><div className={`metric-icon ${tone}`}>{icon}</div><span className="metric-label">{label}</span><strong className="metric-value">{value}</strong><span className="metric-detail">{detail}{onClick && <span className="metric-more"> · Ouvrir le détail ↗</span>}</span></article>;
}

function Empty({ icon = "✳", title, text }) { return <div className="empty-state"><span>{icon}</span><strong>{title}</strong><p>{text}</p></div>; }

function BoutonCourrier({ numero, onLetter }) {
  const [modele,setModele]=useState("rappel_amiable");
  return <span className="letter-control" onClick={(event)=>event.stopPropagation()}><select aria-label={`Type de courrier pour ${numero}`} value={modele} onChange={(event)=>setModele(event.target.value)}><option value="rappel_amiable">Rappel amiable</option><option value="relance_ferme">Relance ferme</option><option value="mise_en_demeure">Mise en demeure</option></select><button className="text-button" onClick={()=>onLetter?.(numero,modele)}>PDF</button></span>;
}

function TableFactures({ factures, onSelect, onLetter }) {
  if (!factures?.length) return <Empty icon="▤" title="Aucune facture" text="Les factures enregistrées apparaîtront ici."/>;
  return <div className="table-wrap"><table><thead><tr><th>FACTURE</th><th>CLIENT</th><th>ÉMISE LE</th><th>ÉCHÉANCE CONVENUE</th><th>TOTAL TTC</th><th>STATUT</th>{onLetter&&<th>COURRIER</th>}</tr></thead><tbody>{factures.map((facture)=><tr key={facture.numero} className="row-interactive" title="Ouvrir le détail et l’historique de cette facture" onClick={()=>onSelect?.(facture)}><td className="mono">{facture.numero}</td><td><strong>{facture.client_nom}</strong></td><td>{dateFr(facture.date_facture)}</td><td>{facture.delai_conventionnel_jours==null?"—":`${facture.delai_conventionnel_jours} jours`}</td><td className="amount-cell">{mad(facture.montant_ttc)}</td><td><span className={`status-pill ${facture.statut==="payee"?"status-active":facture.statut==="partiellement_payee"?"status-pending":"status-paused"}`}><i/>{facture.statut==="payee"?"Payée":facture.statut==="partiellement_payee"?"Partielle":"À régler"}</span></td>{onLetter&&<td onClick={(event)=>event.stopPropagation()}><BoutonCourrier numero={facture.numero} onLetter={onLetter}/></td>}</tr>)}</tbody></table></div>;
}

function DetailModal({ title, onClose, children }) {
  useEffect(() => {
    const scrollY = window.scrollY;
    document.body.classList.add("modal-open");
    function fermer(event) { if (event.key === "Escape") onClose(); }
    window.addEventListener("keydown", fermer);
    return () => { window.removeEventListener("keydown", fermer); document.body.classList.remove("modal-open"); window.scrollTo(0, scrollY); };
  }, [onClose]);
  return createPortal(<div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}><section className="detail-modal" role="dialog" aria-modal="true" aria-label={title}><header><div><span className="eyebrow">CENTRE D’INFORMATION</span><h2>{title}</h2></div><button className="icon-button" onClick={onClose} aria-label="Fermer la fenêtre">×</button></header><div className="detail-modal-body">{children}</div></section></div>, document.body);
}

function FactureActions({ facture, paiements, onSaved }) {
  const [edition, setEdition] = useState(false); const [erreur, setErreur] = useState(""); const [busy, setBusy] = useState(false);
  async function corriger(event) { event.preventDefault(); setBusy(true); setErreur(""); const d=Object.fromEntries(new FormData(event.currentTarget)); try { await api(`/api/workspace/invoices/${encodeURIComponent(facture.numero)}`, {method:"PUT",body:JSON.stringify({...d, montant_ht:Number(d.montant_ht), montant_tva:Number(d.montant_tva), montant_ttc:Number(d.montant_ttc), delai_conventionnel_jours:d.delai_conventionnel_jours?Number(d.delai_conventionnel_jours):null})}); await onSaved(); } catch(e){setErreur(e.message)} finally{setBusy(false)} }
  async function annuler() { const motif=window.prompt("Motif obligatoire de l’annulation (5 caractères minimum) :"); if(!motif)return; setBusy(true); setErreur(""); try { await api(`/api/workspace/invoices/${encodeURIComponent(facture.numero)}/cancel`,{method:"POST",body:JSON.stringify({motif})}); await onSaved(); }catch(e){setErreur(e.message)}finally{setBusy(false)} }
  if(edition) return <><form className="form-grid" onSubmit={corriger}><label>Date de facture<input name="date_facture" type="date" defaultValue={facture.date_facture} required/></label><label>Montant HT<input name="montant_ht" type="number" min="0.01" step="0.01" defaultValue={facture.montant_ht} required/></label><label>TVA<input name="montant_tva" type="number" min="0" step="0.01" defaultValue={facture.montant_tva} required/></label><label>Montant TTC<input name="montant_ttc" type="number" min="0.01" step="0.01" defaultValue={facture.montant_ttc} required/></label><label>Délai contractuel (jours)<input name="delai_conventionnel_jours" type="number" min="0" defaultValue={facture.delai_conventionnel_jours??""}/></label><p className="muted full-width">La correction est vérifiée et ajoutée à l’historique. HT + TVA doit être égal au TTC.</p><div className="form-actions"><button type="button" className="button button-quiet" onClick={()=>setEdition(false)}>Retour</button><button className="button button-primary" disabled={busy}>{busy?"Enregistrement…":"Enregistrer la correction"}</button></div></form><Message message={erreur}/></>;
  const recu=paiements.reduce((sum,p)=>sum+Number(p.montant),0);
  return <><p>Client : <strong>{facture.client_nom}</strong></p><p>Émise le {dateFr(facture.date_facture)} · total <strong>{mad(facture.montant_ttc)}</strong> · statut {facture.statut}.</p><p>Réglé : <strong>{mad(recu)}</strong> · reste : <strong>{mad(Math.max(0,Number(facture.montant_ttc)-recu))}</strong></p><span className="guide-label">HISTORIQUE DES RÈGLEMENTS</span>{paiements.length?<ul className="detail-steps">{paiements.map(p=><li key={p.id}>{dateFr(p.date_paiement)} · {mad(p.montant)}</li>)}</ul>:<p className="muted">Aucun paiement enregistré.</p>}<div className="modal-actions"><button className="button button-secondary" onClick={()=>setEdition(true)}>Corriger la facture</button><button className="button button-danger" disabled={busy} onClick={annuler}>Annuler la facture</button></div><Message message={erreur}/></>;
}

function PaymentActions({ paiement, onSaved }) {
  const [edition,setEdition]=useState(false);const[erreur,setErreur]=useState("");const[busy,setBusy]=useState(false);
  async function corriger(event){event.preventDefault();setBusy(true);setErreur("");const d=Object.fromEntries(new FormData(event.currentTarget));try{await api(`/api/workspace/payments/${paiement.id}`,{method:"PUT",body:JSON.stringify({numero_facture:paiement.facture_numero,date_paiement:d.date_paiement,montant:Number(d.montant)})});await onSaved()}catch(e){setErreur(e.message)}finally{setBusy(false)}}
  async function annuler(){const motif=window.prompt("Motif obligatoire de l’annulation (5 caractères minimum) :");if(!motif)return;setBusy(true);try{await api(`/api/workspace/payments/${paiement.id}/cancel`,{method:"POST",body:JSON.stringify({motif})});await onSaved()}catch(e){setErreur(e.message)}finally{setBusy(false)}}
  return <>{edition?<form className="form-grid" onSubmit={corriger}><label>Date reçue<input name="date_paiement" type="date" defaultValue={paiement.date_paiement} required/></label><label>Montant (MAD)<input name="montant" type="number" min="0.01" step="0.01" defaultValue={paiement.montant} required/></label><div className="form-actions"><button type="button" className="button button-quiet" onClick={()=>setEdition(false)}>Retour</button><button className="button button-primary" disabled={busy}>Enregistrer le remplacement</button></div></form>:<><p>Règlement reçu le {dateFr(paiement.date_paiement)} : <strong>{mad(paiement.montant)}</strong>.</p><p>Facture liée : <strong>{paiement.facture_numero}</strong>.</p><div className="modal-actions"><button className="button button-secondary" onClick={()=>setEdition(true)}>Corriger ce paiement</button><button className="button button-danger" disabled={busy} onClick={annuler}>Annuler ce paiement</button></div></>}<Message message={erreur}/></>;
}

function FluxActions({ flux, onSaved }) {
  const [edition,setEdition]=useState(false);const[erreur,setErreur]=useState("");const[busy,setBusy]=useState(false);
  async function corriger(event){event.preventDefault();setBusy(true);setErreur("");const d=Object.fromEntries(new FormData(event.currentTarget));try{await api(`/api/workspace/cashflows/${flux.id}`,{method:"PUT",body:JSON.stringify({...d,montant:Number(d.montant)})});await onSaved()}catch(e){setErreur(e.message)}finally{setBusy(false)}}
  async function annuler(){const motif=window.prompt("Motif obligatoire de l’annulation (5 caractères minimum) :");if(!motif)return;setBusy(true);try{await api(`/api/workspace/cashflows/${flux.id}/cancel`,{method:"POST",body:JSON.stringify({motif})});await onSaved()}catch(e){setErreur(e.message)}finally{setBusy(false)}}
  return <>{edition?<form className="form-grid" onSubmit={corriger}><label>Libellé<input name="libelle" maxLength="200" defaultValue={flux.libelle} required/></label><label>Date prévue<input name="date_flux" type="date" defaultValue={flux.date_flux} required/></label><label>Montant (MAD)<input name="montant" type="number" step="0.01" defaultValue={flux.montant} required/></label><div className="form-actions"><button type="button" className="button button-quiet" onClick={()=>setEdition(false)}>Retour</button><button className="button button-primary" disabled={busy}>Enregistrer la correction</button></div></form>:<><p>{dateFr(flux.date_flux)} · {Number(flux.montant)>=0?"Entrée prévue":"Sortie prévue"} de <strong>{mad(flux.montant)}</strong>.</p><p className="muted">Cette prévision alimente les scénarios de trésorerie. Une annulation la retire des projections et la conserve dans l’historique.</p><div className="modal-actions"><button className="button button-secondary" onClick={()=>setEdition(true)}>Corriger le flux</button><button className="button button-danger" disabled={busy} onClick={annuler}>Annuler le flux</button></div></>}<Message message={erreur}/></>;
}

function GuideSection({ title = "Cette section", steps, historyType }) {
  const [open, setOpen] = useState(false); const [history, setHistory] = useState([]); const [loading, setLoading] = useState(false); const [historyError, setHistoryError] = useState("");
  async function ouvrir() {
    setOpen(true);
    if (!historyType || history.length || loading) return;
    setLoading(true); setHistoryError("");
    try { const resultat = await api(`/api/workspace/history?type=${encodeURIComponent(historyType)}&limit=8`); setHistory(resultat.historique); }
    catch (err) { setHistoryError(err.message); }
    finally { setLoading(false); }
  }
  return <>
    <section className="guide-card" aria-label={`Aide : ${title}`}>
      <div className="guide-heading"><span className="guide-mark">i</span><div><strong>Comment ça marche</strong><p>Processus et historique de la section.</p></div><button className="button button-quiet guide-open" onClick={ouvrir}>Détails & historique <span>↗</span></button></div>
      <div className="guide-columns"><div><span className="guide-label">PROCESSUS</span><ol>{steps.slice(0, 2).map((step, index) => <li key={index}>{step}</li>)}</ol></div></div>
    </section>
    {open && <DetailModal title={title} onClose={() => setOpen(false)}>
      <div className="detail-columns"><section><span className="guide-label">PROCESSUS COMPLET</span><ol className="detail-steps">{steps.map((step, index) => <li key={index}>{step}</li>)}</ol></section></div>
      {historyType && <section className="history-block"><span className="guide-label">HISTORIQUE RÉCENT</span>{loading ? <p className="muted">Chargement des opérations…</p> : historyError ? <p className="history-error">{historyError}</p> : history.length ? <ol className="history-list">{history.map((item, index) => <li key={`${item.date_operation}-${index}`}><span className="history-dot"/><div><strong>{({entreprise:"Solde de départ", facture:"Facture", paiement:"Paiement", flux_prevu:"Flux prévu", parametre_legal:"Paramètre"})[item.type_objet] || item.type_objet} · {item.identifiant_objet}</strong><span>{({creation:"Création", modification:"Modification", creation_import:"Import", modification_solde_initial:"Mise à jour du solde", correction:"Correction", annulation:"Annulation avec motif"})[item.operation] || item.operation} · {new Intl.DateTimeFormat("fr-MA", {dateStyle:"medium", timeStyle:"short"}).format(new Date(item.date_operation.replace(" ", "T") + "Z"))}</span></div></li>)}</ol> : <p className="muted">Aucune opération n’est encore journalisée dans cette catégorie.</p>}</section>}
    </DetailModal>}
  </>;
}

function Courbe({ donnees, onSelect, scenario }) {
  if (!donnees?.length) return <Empty title="Pas encore de projection" text="Ajoutez des factures et des flux pour voir une tendance."/>;
  const valeurs = donnees.map((item) => Number(item.solde));
  const bas = Math.min(0, ...valeurs);
  const haut = Math.max(0, ...valeurs);
  const marge = Math.max((haut - bas) * 0.08, 1000);
  const min = bas - marge;
  const max = haut + marge;
  const largeur = 860;
  const hauteur = 310;
  const gauche = 76;
  const droite = 18;
  const hautPlot = 20;
  const basPlot = 258;
  const largeurPlot = largeur - gauche - droite;
  const hauteurPlot = basPlot - hautPlot;
  const y = (valeur) => basPlot - ((valeur - min) / (max - min)) * hauteurPlot;
  const points = donnees.map((item, index) => ({
    x: gauche + (index / Math.max(1, donnees.length - 1)) * largeurPlot,
    y: y(Number(item.solde)),
    item,
  }));
  const ligne = points.map((point) => `${point.x},${point.y}`).join(" ");
  const ticksY = Array.from({ length: 5 }, (_, index) => max - ((max - min) * index) / 4);
  const pasX = Math.max(1, Math.ceil((donnees.length - 1) / 5));
  const ticksX = points.filter((_, index) => index % pasX === 0 || index === points.length - 1);
  const formaterTick = (valeur) => new Intl.NumberFormat("fr-MA", { notation: "compact", maximumFractionDigits: 1 }).format(valeur);
  const nomScenario = scenario === "pessimiste" ? "Prudent" : scenario === "median" ? "Médian" : "Optimiste";
  return <div className={`chart-wrap scenario-${scenario}`}>
    <div className="chart-legend"><span className="chart-legend-line"/><strong>Scénario {nomScenario}</strong><span>Solde projeté · MAD</span></div>
    <svg viewBox={`0 0 ${largeur} ${hauteur}`} role="img" aria-label={`Projection de trésorerie, scénario ${nomScenario}, sur ${donnees.length} jours. Cliquez ou focalisez un point pour ses détails.`}>
      <rect x={gauche} y={hautPlot} width={largeurPlot} height={Math.max(0, y(0) - hautPlot)} className="chart-positive-zone"/>
      <rect x={gauche} y={y(0)} width={largeurPlot} height={Math.max(0, basPlot - y(0))} className="chart-negative-zone"/>
      {ticksY.map((tick, index) => <g key={index}>
        <line x1={gauche} x2={largeur - droite} y1={y(tick)} y2={y(tick)} className="chart-grid-line"/>
        {Math.abs(tick) >= 0.01 && <text x={gauche - 12} y={y(tick) + 4} textAnchor="end" className="chart-axis-label">{formaterTick(tick)}</text>}
      </g>)}
      <line x1={gauche} x2={largeur - droite} y1={y(0)} y2={y(0)} className="chart-zero-line"/>
      <text x={gauche - 12} y={y(0) + 4} textAnchor="end" className="chart-axis-label">0</text>
      <polyline points={ligne} className="chart-line" fill="none"/>
      {ticksX.map(({ x, item }) => <g key={item.date}>
        <line x1={x} x2={x} y1={basPlot} y2={basPlot + 5} className="chart-tick-mark"/>
        <text x={x} y={basPlot + 22} textAnchor="middle" className="chart-axis-label">{dateFr(item.date)}</text>
      </g>)}
      {points.map(({ x, y: pointY, item }, index) => <g key={item.date} role="button" tabIndex="0"
        aria-label={`${dateFr(item.date)} : ${mad(item.solde)}. Ouvrir les détails.`}
        onClick={() => onSelect(item, index ? donnees[index - 1] : null)}
        onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onSelect(item, index ? donnees[index - 1] : null); } }}>
        <circle cx={x} cy={pointY} r="9" className="chart-hit-target"/>
        {(index % 7 === 0 || index === points.length - 1) && <circle cx={x} cy={pointY} r="3.5" className={`chart-dot ${Number(item.solde) < 0 ? "negative" : ""}`}/>}
        <title>{dateFr(item.date)} · {mad(item.solde)}</title>
      </g>)}
    </svg>
    <div className="chart-hint">Survolez ou sélectionnez un point pour voir le solde de la journée.</div>
  </div>;
}

function EspacePME({ user, onLogout }) {
  const [section, setSection] = useState("overview"); const [overview, setOverview] = useState(null); const [clients, setClients] = useState([]); const [factures, setFactures] = useState([]); const [paiements, setPaiements] = useState([]); const [flux, setFlux] = useState([]); const [error, setError] = useState(""); const [scenario, setScenario] = useState("median"); const [horizon, setHorizon] = useState(91); const [details, setDetails] = useState(null);
  const charger = useCallback(async () => {
    try { const [apercu, listeClients, listeFactures, listePaiements, listeFlux] = await Promise.all([api("/api/workspace/overview"), api("/api/workspace/clients"), api("/api/workspace/invoices"), api("/api/workspace/payments"), api("/api/workspace/cashflows")]); setOverview(apercu); setClients(listeClients.clients); setFactures(listeFactures.factures); setPaiements(listePaiements.paiements); setFlux(listeFlux.flux); setError(""); }
    catch (err) { setError(err.message); }
  }, []);
  useEffect(() => { charger(); }, [charger]);
  const nav = [{ id: "overview", label: "Vue d’ensemble", icon: "home" }, { id: "clients", label: "Clients", icon: "users" }, { id: "invoices", label: "Factures", icon: "invoice" }, { id: "payments", label: "Paiements", icon: "payment" }, { id: "cashflows", label: "Flux prévus", icon: "cashflow" }, { id: "actions", label: "Recommandations", icon: "actions" }, { id: "assistant", label: "Assistant IA", icon: "assistant" }, { id: "imports", label: "Importer", icon: "upload" }];
  const facturesOuvertes = factures.filter((facture) => facture.statut !== "payee");
  const detailFacture = (facture) => <FactureActions facture={facture} paiements={paiements.filter((p) => p.facture_numero === facture.numero)} onSaved={async()=>{setDetails(null);await charger();}}/>;
  const onFactureDetail = (facture) => setDetails({title:`Facture ${facture.numero}`, children:detailFacture(facture)});
  return <AppShell user={user} tenantName={user.entreprise?.nom} onLogout={onLogout} nav={nav} active={section} onNavigate={setSection}>
    <Message message={error} onClose={() => setError("")}/>
    {section === "overview" && <>
      <div className="page-heading"><div><span className="eyebrow">{overview?.date_reference ? dateFr(overview.date_reference) : "ESPACE ENTREPRISE"}</span><h1>Bonjour {user.nom.split(" ")[0]} <span className="wave">✳</span></h1><p className="muted">Voici où en est votre trésorerie aujourd’hui.</p></div><span className="demo-chip"><i/> Trésorerie actualisée</span></div>
      <GuideSection title="Vue d’ensemble" historyType="tout" steps={["Ajoutez vos clients, puis leurs factures et les paiements réellement reçus.", "Dans Flux prévus, saisissez le solde bancaire actuel et les entrées ou dépenses planifiées.", "Comparez les scénarios sur 13 semaines et examinez le point bas ou un éventuel solde négatif."]}/>
      <div className="metric-grid">
        <Metric label="Clients" value={overview?.nombre_clients ?? "—"} detail="dans votre portefeuille" icon="♧" onClick={() => setDetails({title:"Clients du portefeuille", children:clients.length ? <ul className="detail-steps">{clients.map((c)=><li key={c.ice}><strong>{c.nom}</strong> · ICE {c.ice} · {c.secteur}</li>)}</ul> : <p className="muted">Aucun client enregistré.</p>})}/>
        <Metric label="Factures ouvertes" value={overview?.nombre_factures_ouvertes ?? "—"} detail="à suivre" icon="▤" tone="green" onClick={() => setDetails({title:"Factures ouvertes", children:facturesOuvertes.length ? <ul className="detail-steps">{facturesOuvertes.map((f)=><li key={f.numero}><strong>{f.numero}</strong> · {f.client_nom} · {mad(f.montant_ttc)} TTC <button className="text-button" onClick={()=>setDetails({title:`Facture ${f.numero}`,children:detailFacture(f)})}>Historique ↗</button></li>)}</ul> : <p className="muted">Aucune facture ouverte.</p>})}/>
        <Metric label="À encaisser" value={overview ? mad(overview.montant_a_encaisser) : "—"} detail="montant restant estimé" icon="↗" tone="sand" onClick={() => setDetails({title:"Reste à encaisser", children:<><p>Montant restant calculé en soustrayant les paiements enregistrés du TTC de chaque facture ouverte.</p><ul className="detail-steps">{facturesOuvertes.map((f)=>{const paye=paiements.filter(p=>p.facture_numero===f.numero).reduce((s,p)=>s+Number(p.montant),0);return <li key={f.numero}><strong>{f.numero}</strong> · {f.client_nom} · {mad(Math.max(0,Number(f.montant_ttc)-paye))} restant</li>})}</ul><p className="muted">Ce montant n’inclut pas de pénalité ou amende.</p></>})}/>
        <Metric label="Paiements reçus" value={overview ? mad(overview.total_paiements_enregistres) : "—"} detail="historique enregistré" icon="✓" onClick={() => setDetails({title:"Historique des paiements", children:paiements.length ? <ul className="detail-steps">{[...paiements].reverse().slice(0,12).map((p)=><li key={p.id}>{dateFr(p.date_paiement)} · <strong>{mad(p.montant)}</strong> · facture {p.facture_numero}</li>)}</ul> : <p className="muted">Aucun paiement enregistré.</p>})}/>
      </div>
      <section className="panel forecast-panel"><div className="section-heading"><div><span className="eyebrow">VISION 13 SEMAINES · MISE À JOUR SELON VOS SAISIES</span><h2>La trésorerie en perspective</h2><p className="muted">Changez de scénario ou d’horizon, puis cliquez sur un point du graphique.</p></div><div className="forecast-controls"><div className="scenario-switch" role="group" aria-label="Choisir un scénario"><button className={scenario==="pessimiste"?"selected":""} onClick={()=>setScenario("pessimiste")}>Prudent</button><button className={scenario==="median"?"selected":""} onClick={()=>setScenario("median")}>Médian</button><button className={scenario==="optimiste"?"selected":""} onClick={()=>setScenario("optimiste")}>Optimiste</button></div><div className="horizon-switch" role="group" aria-label="Choisir l’horizon du graphique"><button className={horizon===30?"selected":""} onClick={()=>setHorizon(30)}>30 j</button><button className={horizon===60?"selected":""} onClick={()=>setHorizon(60)}>60 j</button><button className={horizon===91?"selected":""} onClick={()=>setHorizon(91)}>13 sem.</button></div></div></div>
        {overview && <><div className="forecast-summary"><button onClick={()=>setDetails({title:"Point bas projeté",children:<p>Dans le scénario {scenario==="pessimiste"?"prudent":scenario==="median"?"médian":"optimiste"}, le solde projeté le plus bas est <strong>{mad(overview.scenarios[scenario].point_bas)}</strong>, le {dateFr(overview.scenarios[scenario].date_point_bas)}. C’est une estimation construite à partir du solde initial, des factures ouvertes et des flux prévus.</p>})}><span>Point bas projeté <i>ⓘ</i></span><strong>{mad(overview.scenarios[scenario].point_bas)}</strong></button><button onClick={()=>setDetails({title:"Premier solde négatif",children:<p>{overview.scenarios[scenario].premier_jour_negatif?`Le scénario signale un solde inférieur à zéro à partir du ${dateFr(overview.scenarios[scenario].premier_jour_negatif)}.`:"Aucun solde négatif n’apparaît dans cet horizon."} Cette projection reste estimative et peut changer après la mise à jour de vos saisies.</p>})}><span>Premier solde négatif <i>ⓘ</i></span><strong>{overview.scenarios[scenario].premier_jour_negatif ? dateFr(overview.scenarios[scenario].premier_jour_negatif) : "Aucun"}</strong></button><button onClick={()=>setDetails({title:"Date du point bas",children:<p>Le point bas de ce scénario est prévu le <strong>{dateFr(overview.scenarios[scenario].date_point_bas)}</strong>. Comparez les scénarios prudent, médian et optimiste avant de planifier une action.</p>})}><span>Date du point bas <i>ⓘ</i></span><strong>{dateFr(overview.scenarios[scenario].date_point_bas)}</strong></button><button onClick={()=>setDetails({title:"Solde projeté à 30 jours",children:<p>Dans le scénario {scenario==="pessimiste"?"prudent":scenario==="median"?"médian":"optimiste"}, le solde prévu le {dateFr(overview.scenarios[scenario].jours[29].date)} est <strong>{mad(overview.scenarios[scenario].jours[29].solde)}</strong>. Il varie selon les délais de paiement observés dans l’historique des clients.</p>})}><span>Solde dans 30 jours <i>ⓘ</i></span><strong>{mad(overview.scenarios[scenario].jours[29].solde)}</strong></button></div><Courbe key={`${scenario}-${horizon}`} donnees={overview.scenarios[scenario].jours.slice(0,horizon)} scenario={scenario} onSelect={(jour,precedent)=>setDetails({title:`Solde prévisionnel · ${dateFr(jour.date)}`,children:<><p>Scénario <strong>{scenario==="pessimiste"?"prudent":scenario==="median"?"médian":"optimiste"}</strong>, solde de clôture prévu : <strong>{mad(jour.solde)}</strong>.</p><p>{precedent?`Variation estimée depuis la veille : ${Number(jour.solde)-Number(precedent.solde)>=0?"+":""}${mad(Number(jour.solde)-Number(precedent.solde))}.`:"Première journée affichée de cet horizon."}</p><p className="muted">Cette valeur est calculée par le moteur Tadbir et ne constitue pas un solde bancaire constaté.</p></>})}/></>}
      </section>
      <section className="panel table-panel"><div className="section-heading"><div><h2>Factures à suivre</h2><p className="muted">Les prochaines échéances de votre portefeuille.</p></div><button className="text-button" onClick={() => setSection("invoices")}>Voir les factures →</button></div><TableFactures factures={factures.slice(0, 5)} onSelect={onFactureDetail}/></section>
    </>}
    {section === "clients" && <VueClients clients={clients} onSaved={charger} onSelect={(client)=>{const correspondantes=factures.filter(f=>f.client_ice===client.ice);setDetails({title:client.nom,children:<><p>ICE {client.ice} · secteur {client.secteur}.</p><span className="guide-label">FACTURES DU CLIENT</span>{correspondantes.length?<ul className="detail-steps">{correspondantes.map(f=><li key={f.numero}><button className="text-button" onClick={()=>onFactureDetail(f)}>{f.numero} · {mad(f.montant_ttc)} · {f.statut}</button></li>)}</ul>:<p className="muted">Aucune facture associée.</p>}</>});}}/>}
    {section === "invoices" && <VueFactures factures={factures} clients={clients} onSaved={charger} onSelect={onFactureDetail} onLetter={(numero, modele) => telecharger(`/api/workspace/letters/${encodeURIComponent(numero)}?modele=${modele}`, `brouillon_${modele}_${numero}.pdf`)}/>}
    {section === "payments" && <VuePaiements factures={factures} paiements={paiements} onSaved={charger} onSelect={(paiement)=>setDetails({title:`Paiement · ${paiement.facture_numero}`,children:<PaymentActions paiement={paiement} onSaved={async()=>{setDetails(null);await charger();}}/>})}/>}
    {section === "cashflows" && <VueFlux flux={flux} soldeInitial={overview?.entreprise?.solde_initial} onSaved={charger} onSelect={(mouvement)=>setDetails({title:mouvement.libelle,children:<FluxActions flux={mouvement} onSaved={async()=>{setDetails(null);await charger();}}/>})}/>}
    {section === "actions" && <VueActions onDetail={(action)=>setDetails({title:action.titre,children:<><p>{action.description}</p><p>Impact de trésorerie pris en compte : <strong>{mad(action.impact_estime)}</strong>.</p><p className="muted">Cette recommandation est un signal à vérifier. La relance n’est pas envoyée automatiquement.</p></>})} onLetter={(numero, modele) => telecharger(`/api/workspace/letters/${encodeURIComponent(numero)}?modele=${modele}`, `brouillon_${modele}_${numero}.pdf`)}/>}
    {section === "assistant" && <VueAssistant/>}
    {section === "imports" && <VueImports onSaved={charger}/>}
    {details && <DetailModal title={details.title} onClose={()=>setDetails(null)}>{details.children}</DetailModal>}
  </AppShell>;
}

function VueAssistant() {
  const [question, setQuestion] = useState(""); const [messages, setMessages] = useState([]); const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  async function envoyer(event) {
    event.preventDefault(); const texte = question.trim(); if (!texte || busy) return;
    setMessages((items) => [...items, { role: "user", content: texte }]); setQuestion(""); setError(""); setBusy(true);
    try { const resultat = await api("/api/workspace/assistant", { method: "POST", body: JSON.stringify({ question: texte }) }); setMessages((items) => [...items, { role: "assistant", content: resultat.reponse }]); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  const exemples = ["Quelles factures dois-je relancer en priorité ?", "Combien reste-t-il à encaisser ?", "Que montre le scénario prudent sur 13 semaines ?"];
  return <><div className="page-heading"><div><span className="eyebrow">OPENROUTER API · LECTURE SEULE</span><h1>Assistant de trésorerie.</h1><p className="muted">Posez une question sur les chiffres et les alertes de votre espace.</p></div><span className="demo-chip"><i/> LFM3 1.7B · gratuit</span></div>
    <GuideSection title="Assistant IA" historyType="tout" steps={["Choisissez une suggestion ou posez une question en français.", "Tadbir transmet à OpenRouter un résumé de vos indicateurs, factures ouvertes, paiements et scénarios.", "Vérifiez les chiffres dans les sections Factures, Paiements et Recommandations avant toute décision."]}/>
    <section className="panel assistant-panel"><div className="assistant-intro"><span className="panel-mark">✦</span><div><h2>Votre copilote Tadbir</h2><p className="muted">Une synthèse limitée de votre espace est envoyée à OpenRouter. Le fournisseur de LFM indique que les prompts peuvent être conservés et utilisés pour entraîner ses modèles. Aucune action n’est exécutée par le modèle.</p></div></div>
      {!messages.length && <div className="assistant-suggestions">{exemples.map((suggestion) => <button key={suggestion} className="suggestion-chip" onClick={() => setQuestion(suggestion)}>{suggestion}<span>↗</span></button>)}</div>}
      <div className="assistant-messages" aria-live="polite">{messages.map((message, index) => <article key={index} className={`chat-message ${message.role}`}><span>{message.role === "user" ? "Vous" : "Tadbir · IA"}</span><p>{message.content}</p></article>)}{busy && <div className="chat-message assistant"><span>Tadbir · IA</span><p className="thinking">Analyse des chiffres<span> · · ·</span></p></div>}</div>
      {error && <Message message={error} onClose={() => setError("")}/>}<form className="assistant-form" onSubmit={envoyer}><textarea value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={1200} placeholder="Ex. Quelle facture est en retard et quel montant reste dû ?" rows={3}/><div><small>{question.length}/1 200</small><button className="button button-primary" disabled={busy || !question.trim()}>{busy ? "Réponse…" : "Poser la question →"}</button></div></form>
    </section>
  </>;
}

function VueClients({ clients, onSaved, onSelect }) {
  const [show, setShow] = useState(false); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(event) { event.preventDefault(); setError(""); setBusy(true); const formulaire = event.currentTarget; const data = Object.fromEntries(new FormData(formulaire)); try { await api("/api/workspace/clients", { method: "POST", body: JSON.stringify(data) }); setShow(false); formulaire.reset(); await onSaved(); } catch (err) { setError(err.message); } finally { setBusy(false); } }
  return <><div className="page-heading"><div><span className="eyebrow">VOTRE PORTEFEUILLE</span><h1>Vos clients.</h1><p className="muted">Centralisez les informations de vos partenaires commerciaux.</p></div><button className="button button-primary" onClick={() => setShow(!show)}><span>＋</span> Ajouter un client</button></div><GuideSection title="Clients" historyType="client" steps={["Ajoutez un client avec son nom, son ICE à 15 chiffres et son secteur.", "Enregistrez-le, puis sélectionnez-le lors de la création de ses factures."]}/><Message message={error} onClose={() => setError("")}/>
    {show && <section className="panel create-panel"><div className="section-heading"><div><h2>Nouveau client</h2><p className="muted">Ces informations restent dans l’espace de votre entreprise.</p></div></div><form className="form-grid" onSubmit={submit}><label>Nom du client<input name="nom" required maxLength="200"/></label><label>ICE<input name="ice" inputMode="numeric" pattern="[0-9]{15}" maxLength="15" required/></label><label>Secteur<input name="secteur" maxLength="100" placeholder="Ex. hôtellerie"/></label><div className="form-actions"><button type="button" className="button button-quiet" onClick={() => setShow(false)}>Annuler</button><button className="button button-primary" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer le client"}</button></div></form></section>}
    <section className="panel table-panel"><div className="section-heading"><div><h2>Répertoire clients</h2><p className="muted">{clients.length} client{clients.length > 1 ? "s" : ""}</p></div></div>{clients.length ? <div className="table-wrap"><table><thead><tr><th>CLIENT</th><th>ICE</th><th>SECTEUR</th><th/></tr></thead><tbody>{clients.map((client) => <tr key={client.ice} className="row-interactive" title="Cliquez pour voir le portefeuille du client" onClick={() => onSelect?.(client)}><td><div className="company-cell"><div className="company-avatar">{client.nom[0].toUpperCase()}</div><strong>{client.nom}</strong></div></td><td className="mono">{client.ice}</td><td>{client.secteur}</td><td><span className="status-pill status-active"><i/> Actif</span></td></tr>)}</tbody></table></div> : <Empty title="Votre répertoire est vide" text="Ajoutez votre premier client pour créer une facture."/>}</section>
  </>;
}

function VueFactures({ factures, clients, onSaved, onLetter, onSelect }) {
  const [show, setShow] = useState(false); const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  async function submit(event) { event.preventDefault(); setError(""); setBusy(true); const formulaire = event.currentTarget; const data = Object.fromEntries(new FormData(formulaire)); data.delai_conventionnel_jours = data.delai_conventionnel_jours ? Number(data.delai_conventionnel_jours) : null; try { await api("/api/workspace/invoices", { method: "POST", body: JSON.stringify(data) }); setShow(false); formulaire.reset(); await onSaved(); } catch (err) { setError(err.message); } finally { setBusy(false); } }
  return <><div className="page-heading"><div><span className="eyebrow">SUIVI DES ENCAISSEMENTS</span><h1>Vos factures.</h1><p className="muted">Suivez les montants dus et gardez vos échéances en vue.</p></div><button className="button button-primary" onClick={() => setShow(!show)}><span>＋</span> Nouvelle facture</button></div><GuideSection title="Factures" historyType="facture" steps={["Choisissez un client déjà présent dans votre répertoire.", "Saisissez le numéro, la date et le délai convenu, puis HT, TVA et TTC.", "Vérifiez que HT + TVA = TTC avant l’enregistrement. Suivez ensuite les règlements ou préparez un brouillon de relance."]}/><Message message={error} onClose={() => setError("")}/>
    {show && <section className="panel create-panel"><div className="section-heading"><div><h2>Enregistrer une facture</h2><p className="muted">HT + TVA doit correspondre au total TTC.</p></div></div>{clients.length ? <form className="form-grid" onSubmit={submit}><label>Numéro de facture<input name="numero" required maxLength="100"/></label><label>Client<select name="client_ice" required defaultValue=""><option value="" disabled>Choisir un client</option>{clients.map((client) => <option key={client.ice} value={client.ice}>{client.nom} · {client.ice}</option>)}</select></label><label>Date de facture<input name="date_facture" type="date" required/></label><label>Délai contractuel (jours)<input name="delai_conventionnel_jours" type="number" min="0" placeholder="Optionnel"/></label><label>Montant HT (MAD)<input name="montant_ht" inputMode="decimal" required placeholder="0,00"/></label><label>Montant TVA (MAD)<input name="montant_tva" inputMode="decimal" required placeholder="0,00"/></label><label>Montant TTC (MAD)<input name="montant_ttc" inputMode="decimal" required placeholder="0,00"/></label><div className="form-actions"><button type="button" className="button button-quiet" onClick={() => setShow(false)}>Annuler</button><button className="button button-primary" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer la facture"}</button></div></form> : <Empty title="Ajoutez d’abord un client" text="Une facture doit être liée à un client de votre espace."/>}</section>}
    <section className="panel table-panel"><div className="section-heading"><div><h2>Toutes les factures</h2><p className="muted">{factures.length} facture{factures.length > 1 ? "s" : ""}</p></div></div><TableFactures factures={factures} onLetter={onLetter} onSelect={onSelect}/></section>
  </>;
}

function VuePaiements({ factures, paiements, onSaved, onSelect }) {
  const [erreur, setErreur] = useState(""); const [busy, setBusy] = useState(false);
  const ouvertes = factures.filter((facture) => facture.statut !== "payee");
  async function enregistrer(event) { event.preventDefault(); setErreur(""); setBusy(true); const formulaire = event.currentTarget; const donnees = Object.fromEntries(new FormData(formulaire)); try { await api("/api/workspace/payments", { method: "POST", body: JSON.stringify(donnees) }); formulaire.reset(); await onSaved(); } catch (err) { setErreur(err.message); } finally { setBusy(false); } }
  return <><div className="page-heading"><div><span className="eyebrow">ENCAISSEMENTS RÉELS</span><h1>Vos paiements.</h1><p className="muted">Enregistrez les règlements. Les paiements partiels réduisent le reste à recevoir.</p></div></div><GuideSection title="Paiements" historyType="paiement" steps={["Choisissez une facture ouverte.", "Saisissez la date de réception et le montant réellement encaissé.", "Un paiement partiel réduit le reste à recevoir ; un cumul égal au TTC clôt la facture. L’historique reste consultable ici."]}/><Message message={erreur} onClose={() => setErreur("")}/>
    <section className="panel create-panel"><div className="section-heading"><div><h2>Enregistrer un règlement</h2><p className="muted">Le cumul ne peut pas dépasser le TTC de la facture.</p></div></div>{ouvertes.length ? <form className="form-grid" onSubmit={enregistrer}><label>Facture<select name="numero_facture" required defaultValue=""><option value="" disabled>Choisir une facture</option>{ouvertes.map((facture) => <option key={facture.numero} value={facture.numero}>{facture.numero} · {facture.client_nom} · {mad(facture.montant_ttc)}</option>)}</select></label><label>Date de réception<input name="date_paiement" type="date" required defaultValue={new Date().toISOString().slice(0, 10)}/></label><label>Montant reçu (MAD)<input name="montant" type="number" min="0.01" step="0.01" required/></label><div className="form-actions"><button className="button button-primary" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer le paiement"}</button></div></form> : <Empty title="Aucune facture ouverte" text="Ajoutez une facture avant d’enregistrer un paiement."/>}</section>
    <section className="panel table-panel"><div className="section-heading"><div><h2>Historique des paiements</h2><p className="muted">{paiements.length} règlement{paiements.length > 1 ? "s" : ""} enregistré{paiements.length > 1 ? "s" : ""}</p></div></div>{paiements.length ? <div className="table-wrap"><table><thead><tr><th>DATE</th><th>FACTURE</th><th>CLIENT</th><th>MONTANT</th></tr></thead><tbody>{paiements.map((paiement) => <tr key={paiement.id} className="row-interactive" title="Cliquez pour voir le détail de ce paiement" onClick={() => onSelect?.(paiement)}><td>{dateFr(paiement.date_paiement)}</td><td className="mono">{paiement.facture_numero}</td><td>{paiement.client_nom}</td><td className="amount-cell">{mad(paiement.montant)}</td></tr>)}</tbody></table></div> : <Empty title="Pas encore de paiement" text="Les règlements enregistrés apparaîtront ici."/>}</section>
  </>;
}

function VueFlux({ flux, soldeInitial, onSaved, onSelect }) {
  const [erreur, setErreur] = useState(""); const [message, setMessage] = useState(""); const [busy, setBusy] = useState(false); const [solde, setSolde] = useState(soldeInitial || "0.00");
  useEffect(() => { if (soldeInitial != null) setSolde(soldeInitial); }, [soldeInitial]);
  async function enregistrer(event) { event.preventDefault(); setErreur(""); setMessage(""); setBusy(true); const formulaire = event.currentTarget; const donnees = Object.fromEntries(new FormData(formulaire)); try { const resultat=await api("/api/workspace/cashflows", { method: "POST", body: JSON.stringify(donnees) }); formulaire.reset(); setMessage(`${resultat.occurrences} occurrence(s) de flux enregistrée(s).`); await onSaved(); } catch (err) { setErreur(err.message); } finally { setBusy(false); } }
  async function enregistrerSolde(event) { event.preventDefault(); setErreur(""); setMessage(""); setBusy(true); try { await api("/api/workspace/opening-balance", { method: "PUT", body: JSON.stringify({ montant: solde }) }); setMessage("Solde de départ mis à jour."); await onSaved(); } catch (err) { setErreur(err.message); } finally { setBusy(false); } }
  return <><div className="page-heading"><div><span className="eyebrow">MOUVEMENTS À VENIR</span><h1>Flux prévus.</h1><p className="muted">Renseignez le solde actuel puis ajoutez les recettes et dépenses planifiées.</p></div></div><GuideSection title="Flux prévus" historyType="flux_prevu" steps={["Dans Solde disponible aujourd’hui, saisissez le solde réel du compte.", "Ajoutez chaque entrée prévue avec un montant positif et chaque sortie avec un montant négatif.", "Les mouvements alimentent ensuite la projection de trésorerie sur 13 semaines de la Vue d’ensemble."]}/><Message message={erreur} onClose={() => setErreur("")}/><Message message={message} type="succes" onClose={() => setMessage("")}/>
    <section className="panel create-panel"><div className="section-heading"><div><h2>Solde disponible aujourd’hui</h2><p className="muted">Solde réel de départ de la projection, en dirhams.</p></div></div><form className="form-grid" onSubmit={enregistrerSolde}><label>Solde du compte (MAD)<input type="number" step="0.01" name="solde" value={solde} onChange={(event) => setSolde(event.target.value)} required/></label><div className="form-actions"><button className="button button-secondary" disabled={busy}>{busy ? "Enregistrement…" : "Mettre à jour le solde"}</button></div></form></section>
    <section className="panel create-panel"><div className="section-heading"><div><h2>Ajouter un flux</h2><p className="muted">Saisissez une valeur positive pour une entrée et négative pour une sortie. Une récurrence génère des dates planifiées modifiables séparément.</p></div></div><form className="form-grid" onSubmit={enregistrer}><label>Libellé<input name="libelle" required maxLength="200" placeholder="Ex. loyer du bureau"/></label><label>Date prévue<input name="date_flux" type="date" required/></label><label>Montant (MAD)<input name="montant" type="number" step="0.01" required placeholder="-8500"/></label><label>Récurrence<select name="recurrence"><option value="aucune">Une seule fois</option><option value="hebdomadaire">Chaque semaine</option><option value="mensuelle">Chaque mois</option><option value="annuelle">Chaque année</option></select></label><label>Nombre d’occurrences<input name="occurrences" type="number" min="1" max="36" defaultValue="12"/></label><div className="form-actions"><button className="button button-primary" disabled={busy}>{busy ? "Enregistrement…" : "Ajouter les flux prévus"}</button></div></form></section>
    <section className="panel table-panel"><div className="section-heading"><div><h2>Calendrier des flux</h2><p className="muted">{flux.length} mouvement{flux.length > 1 ? "s" : ""} prévu{flux.length > 1 ? "s" : ""}</p></div></div>{flux.length ? <div className="table-wrap"><table><thead><tr><th>DATE</th><th>LIBELLÉ</th><th>SENS</th><th>MONTANT</th></tr></thead><tbody>{flux.map((mouvement) => <tr key={mouvement.id} className="row-interactive" title="Cliquez pour voir le détail de ce flux" onClick={() => onSelect?.(mouvement)}><td>{dateFr(mouvement.date_flux)}</td><td>{mouvement.libelle}</td><td><span className={`status-pill ${Number(mouvement.montant) >= 0 ? "status-active" : "status-pending"}`}><i/>{Number(mouvement.montant) >= 0 ? "Entrée" : "Sortie"}</span></td><td className="amount-cell">{mad(mouvement.montant)}</td></tr>)}</tbody></table></div> : <Empty title="Aucun flux prévu" text="Les salaires, loyers, fournisseurs et recettes prévues peuvent être saisis ici."/>}</section>
  </>;
}

function VueActions({ onLetter, onDetail }) {
  const [actions, setActions] = useState([]); const [erreur, setErreur] = useState("");
  useEffect(() => { api("/api/workspace/actions").then((data) => setActions(data.actions)).catch((err) => setErreur(err.message)); }, []);
  return <><div className="page-heading"><div><span className="eyebrow">À EXAMINER</span><h1>Recommandations.</h1><p className="muted">Pistes produites par des règles explicables. Vérifiez-les avant d’agir.</p></div></div><GuideSection title="Recommandations et relances" historyType="facture" steps={["Consultez les alertes classées par priorité et l’explication de chaque règle.", "Vérifiez les montants, factures et paramètres concernés.", "Si une relance est utile, créez un brouillon PDF depuis la recommandation puis relisez-le."]}/><Message message={erreur} onClose={() => setErreur("")}/>
    {actions.length ? <div className="action-list">{actions.map((action, index) => <article className="panel action-card" key={`${action.titre}-${index}`}><div className={`action-priority priority-${action.priorite}`}>P{action.priorite}</div><div className="action-copy"><span className="eyebrow">{action.type.toUpperCase()}</span><h2>{action.titre}</h2><p className="muted">{action.description}</p><button className="text-button" onClick={() => onDetail?.(action)}>Pourquoi cette recommandation ? ↗</button></div><div className="action-impact"><span>Impact estimé</span><strong>{mad(action.impact_estime)}</strong>{action.facture_numero && <BoutonCourrier numero={action.facture_numero} onLetter={onLetter}/>}</div></article>)}</div> : <section className="panel"><Empty icon="✓" title="Aucune action prioritaire" text="Les recommandations apparaîtront ici dès qu’une facture, une clause ou une projection demande votre attention."/></section>}
  </>;
}

function DocumentDropzone({ kind, title, detail, accept, file, busy, onSelect, onDropFile, onProcess, onInvalid, children }) {
  const input = useRef(null);
  const [dragging, setDragging] = useState(false);
  useEffect(() => { if (!file && input.current) input.current.value = ""; }, [file]);
  function verifierEtTraiter(file, dropped = false) {
    if (!file) return;
    const extensions = accept.split(",").filter((item) => item.startsWith(".")).map((item) => item.toLowerCase());
    const extension = `.${file.name.split(".").pop().toLowerCase()}`;
    if (!extensions.includes(extension)) {
      onInvalid(`Format non pris en charge. Choisissez un fichier ${extensions.join(", ")}.`);
      return;
    }
    if (dropped) onDropFile(file);
    else onSelect(file);
  }
  return <section className={`document-drop-card ${dragging ? "is-dragging" : ""}`} onDragEnter={(event) => { event.preventDefault(); setDragging(true); }} onDragOver={(event) => event.preventDefault()} onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false); }} onDrop={(event) => { event.preventDefault(); setDragging(false); verifierEtTraiter(event.dataTransfer.files?.[0], true); }}>
    <div className={`document-icon document-icon-${kind}`} aria-hidden="true">
      {kind === "pdf" ? <svg viewBox="0 0 64 72"><path d="M13 3h25l14 14v48a4 4 0 0 1-4 4H13a4 4 0 0 1-4-4V7a4 4 0 0 1 4-4Z"/><path d="M38 3v15h14"/><path d="M16 43h31v13H16z" className="document-icon-band"/><text x="31.5" y="53" textAnchor="middle">PDF</text></svg> : <svg viewBox="0 0 64 72"><path d="M13 3h25l14 14v48a4 4 0 0 1-4 4H13a4 4 0 0 1-4-4V7a4 4 0 0 1 4-4Z"/><path d="M38 3v15h14"/><path d="M17 31h28M17 39h28M17 47h28M17 55h28M26 31v24M36 31v24"/><path d="M17 31h28v24H17z"/></svg>}
    </div>
    <h3>{title}</h3>
    <p>{detail}</p>
    {children}
    <input ref={input} className="visually-hidden" type="file" accept={accept} onChange={(event) => verifierEtTraiter(event.target.files?.[0])}/>
    {file && <div className="selected-file"><span className="selected-file-check">✓</span><span><strong>{file.name}</strong><small>{(file.size / 1024 / 1024).toFixed(2)} Mo · prêt à analyser</small></span></div>}
    <div className="dropzone-actions"><button type="button" className="button button-secondary" onClick={() => input.current?.click()}>{file ? "Choisir un autre fichier" : `Choisir ${kind === "pdf" ? "un PDF" : "un fichier"}`}</button>{file && <button type="button" className="button button-primary" disabled={busy} onClick={onProcess}>{busy ? "Analyse en cours…" : "Détecter le contenu"}</button>}</div>
    <span className="dropzone-formats">Glissez-déposez le fichier ici · {accept.split(",").filter((item) => item.startsWith(".")).join(" · ").toUpperCase()}</span>
  </section>;
}

function DocumentReview({ pdfChamps, setPdfChamps, busy, confirmerPdf }) {
  if (!pdfChamps) return null;
  return <form className="form-grid pdf-review" onSubmit={confirmerPdf}>
    <p className="muted full-width">Vérifiez les champs détectés. Le score indique la confiance de lecture, pas la validité de la facture.</p>
    {Object.entries(pdfChamps).map(([nom, champ]) => <label key={nom}>{({ numero: "Numéro", date_facture: "Date de facture", client_nom: "Nom du client", client_ice: "ICE du client", montant_ht: "Montant HT", montant_tva: "TVA", montant_ttc: "Montant TTC" })[nom]} <span className="confidence">{Math.round(champ.confiance * 100)} %</span><input name={nom} type={nom === "date_facture" ? "date" : "text"} required value={champ.valeur || ""} onChange={(event) => setPdfChamps((old) => ({ ...old, [nom]: { ...old[nom], valeur: event.target.value } }))}/></label>)}
    <label>Secteur du client<input name="secteur" placeholder="inconnu"/></label><label>Délai contractuel (jours)<input name="delai_conventionnel_jours" type="number" min="0"/></label>
    <div className="form-actions"><button className="button button-primary" disabled={busy}>{busy ? "Enregistrement…" : "Confirmer et enregistrer la facture"}</button></div>
  </form>;
}

function VueImports({ onSaved }) {
  const [type, setType] = useState("factures"); const [fichier, setFichier] = useState(null); const [pdfFichier, setPdfFichier] = useState(null); const [preview, setPreview] = useState(null); const [reviewed, setReviewed] = useState(false); const [erreur, setErreur] = useState(""); const [message, setMessage] = useState(""); const [busy, setBusy] = useState(false); const [pdfChamps, setPdfChamps] = useState(null);
  async function telechargerDonnees(url, nom) { setErreur(""); try { await telecharger(url, nom); } catch (err) { setErreur(err.message); } }
  async function previsualiser(selectedFile = fichier) {
    if (!selectedFile) return;
    setFichier(selectedFile); setErreur(""); setMessage(""); setPreview(null); setReviewed(false); setBusy(true);
    const donnees = new FormData(); donnees.set("type", type); donnees.set("fichier", selectedFile);
    try { setPreview(await api("/api/workspace/imports/preview", { method: "POST", body: donnees })); }
    catch (err) { setErreur(err.message); } finally { setBusy(false); }
  }
  async function confirmer() { setErreur(""); setMessage(""); setBusy(true); try { const resultat = await api("/api/workspace/imports/confirm", { method: "POST", body: JSON.stringify({ type: preview.type, enregistrements: preview.enregistrements }) }); setMessage(`${resultat.importes} ligne(s) importée(s).`); setPreview(null); setFichier(null); setReviewed(false); await onSaved(); } catch (err) { setErreur(err.message); } finally { setBusy(false); } }
  async function previsualiserPdf(selectedFile = pdfFichier) {
    if (!selectedFile) return;
    setPdfFichier(selectedFile); setErreur(""); setMessage(""); setPdfChamps(null); setBusy(true);
    const donnees = new FormData(); donnees.set("fichier", selectedFile);
    try { const resultat = await api("/api/workspace/imports/pdf/preview", { method: "POST", body: donnees }); setPdfChamps(resultat.champs); setMessage(`Lecture terminée : ${resultat.methode}. Vérifiez tous les champs avant confirmation.`); }
    catch (err) { setErreur(err.message); } finally { setBusy(false); }
  }
  async function confirmerPdf(event) { event.preventDefault(); setErreur(""); setBusy(true); const valeurs = Object.fromEntries(new FormData(event.currentTarget)); const decimal = (x) => { let texte = String(x || "").replace(/[\s\u00a0]/g, ""); if (texte.includes(",") && texte.includes(".")) texte = texte.lastIndexOf(",") > texte.lastIndexOf(".") ? texte.replace(/\./g, "").replace(",", ".") : texte.replace(/,/g, ""); else texte = texte.replace(",", "."); return texte; }; const facture = { ...valeurs, montant_ht: decimal(valeurs.montant_ht), montant_tva: decimal(valeurs.montant_tva), montant_ttc: decimal(valeurs.montant_ttc), secteur: valeurs.secteur || "inconnu", delai_conventionnel_jours: valeurs.delai_conventionnel_jours ? Number(valeurs.delai_conventionnel_jours) : null, statut: "impayee" }; try { await api("/api/workspace/imports/pdf/confirm", { method: "POST", body: JSON.stringify(facture) }); setPdfChamps(null); setPdfFichier(null); setMessage("Facture PDF relue et confirmée, puis enregistrée."); await onSaved(); } catch (err) { setErreur(err.message); } finally { setBusy(false); } }
  function choisirExcel(file) { setFichier(file); setPreview(null); setReviewed(false); setErreur(""); }
  function choisirPdf(file) { setPdfFichier(file); setPdfChamps(null); setErreur(""); }
  return <><div className="page-heading"><div><span className="eyebrow">AJOUT ET SÉCURITÉ DES DONNÉES</span><h1>Importer et sauvegarder.</h1><p className="muted">Déposez une facture PDF ou un fichier Excel, puis vérifiez les données détectées.</p></div><div className="export-actions"><button className="button button-secondary" onClick={()=>telechargerDonnees("/api/workspace/export?format=json","tadbir-export.json")}>Exporter JSON</button><button className="button button-secondary" onClick={()=>telechargerDonnees("/api/workspace/export?format=csv","tadbir-factures.csv")}>Factures CSV</button><button className="button button-primary" onClick={()=>telechargerDonnees("/api/workspace/backup","tadbir-sauvegarde.zip")}>Sauvegarder ZIP</button></div></div>
    <GuideSection title="Imports, exports et sauvegardes" historyType="tout" steps={["Déposez un fichier PDF pour détecter une facture, ou un fichier Excel/CSV/UBL pour importer des données.", "Vérifiez l’aperçu et corrigez les champs détectés avant de confirmer.", "Exportez les données ou téléchargez une sauvegarde ZIP de cet espace PME."]}/>
    <Message message={erreur} onClose={() => setErreur("")}/><Message message={message} type="succes" onClose={() => setMessage("")}/>
    <div className="document-drop-grid">
      <div className="document-import-column"><div className="document-section-heading"><span className="eyebrow">LECTURE DE FACTURE</span><h2>Importer un PDF</h2><p>Détection des champs, puis vérification avant enregistrement.</p></div><DocumentDropzone kind="pdf" title="Déposez votre facture PDF" detail="Glissez le document dans cette zone ou choisissez-le sur votre appareil." accept=".pdf,application/pdf" file={pdfFichier} busy={busy} onSelect={choisirPdf} onDropFile={previsualiserPdf} onProcess={() => previsualiserPdf()} onInvalid={setErreur}/><DocumentReview pdfChamps={pdfChamps} setPdfChamps={setPdfChamps} busy={busy} confirmerPdf={confirmerPdf}/></div>
      <div className="document-import-column"><div className="document-section-heading"><span className="eyebrow">IMPORT DE DONNÉES</span><h2>Importer un fichier Excel</h2><p>Factures, paiements ou flux prévus, avec aperçu avant import.</p></div><label className="import-type-select">Type de données<select value={type} onChange={(event) => { setType(event.target.value); setPreview(null); setReviewed(false); }}><option value="factures">Factures</option><option value="paiements">Paiements</option><option value="flux">Flux prévus</option></select></label><DocumentDropzone kind="excel" title="Déposez votre fichier Excel" detail="Glissez le fichier dans cette zone ou choisissez-le sur votre appareil." accept={type === "factures" ? ".xlsx,.csv,.xml" : ".xlsx,.csv"} file={fichier} busy={busy} onSelect={choisirExcel} onDropFile={previsualiser} onProcess={() => previsualiser()} onInvalid={setErreur}/>
        {preview && <div className="import-preview"><div className="section-heading"><div><h3>Aperçu : {preview.fichier}</h3><p className="muted">{preview.nombre} ligne(s) validée(s) · vérifiez les données avant confirmation.</p></div><span className="count-pill">À confirmer</span></div><pre>{JSON.stringify(preview.enregistrements, null, 2)}</pre><label className="review-check"><input type="checkbox" checked={reviewed} onChange={(event) => setReviewed(event.target.checked)}/> J’ai vérifié l’aperçu et confirme l’import de ces lignes.</label><button className="button button-primary" disabled={busy || !reviewed} onClick={confirmer}>{busy ? "Import…" : `Confirmer l’import (${preview.nombre})`}</button></div>}
      </div>
    </div>
  </>;
}

export default function TadbirApp() {
  const [user, setUser] = useState(undefined); const [initError, setInitError] = useState("");
  const chargerUtilisateur = useCallback(async () => { try { setUser(await initialiserApi()); setInitError(""); } catch (err) { setInitError(err.message); setUser(null); } }, []);
  useEffect(() => { chargerUtilisateur(); }, [chargerUtilisateur]);
  async function logout() { try { await api("/api/logout", { method: "POST", body: "{}" }); } finally { setUser(null); } }
  if (user === undefined) return <main className="loading-screen"><Marque/><span className="loader"/><p>Préparation de votre espace…</p></main>;
  const resetToken = new URLSearchParams(window.location.search).get("reset");
  if (resetToken) return <ReinitialiserMotDePasse token={resetToken} onDone={()=>{window.history.replaceState({}, "", window.location.pathname); chargerUtilisateur();}}/>;
  if (window.location.pathname === "/landing") return <Landing onLogin={() => window.location.assign("/login")}/>;
  if (!user) {
    if (window.location.pathname === "/login") return <><Login onLogin={chargerUtilisateur}/>{initError && <div className="floating-error">{initError}</div>}</>;
    return <Landing onLogin={() => window.location.assign("/login")}/>;
  }
  if (user.doit_changer_mot_de_passe) return <MotDePasse onDone={chargerUtilisateur} onLogout={logout}/>;
  if (user.role === "superadmin") return <Admin user={user} onLogout={logout}/>;
  return <EspacePME user={user} onLogout={logout}/>;
}
