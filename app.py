"""
Système Expert d'Orientation Post-Bac au Maroc
Module : Fondements Avancés de l'IA (Master IA - S1) — Pr. Hasna ELALAOUI
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Orientation Post-Bac — Maroc",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS minimaliste
st.markdown("""
<style>
    .block-container { padding-top: 2rem; padding-bottom: 2rem; }
    h1 { font-size: 1.6rem !important; font-weight: 600; }
    h3 { font-size: 1.1rem !important; font-weight: 600; margin-bottom: 0.2rem; }
    .stTabs [data-baseweb="tab"] { font-size: 0.9rem; }
    .card {
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 1.2rem 1.4rem;
        margin-bottom: 1rem;
        background: #fafafa;
    }
    .badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 20px;
        font-size: 0.78rem;
        font-weight: 500;
        margin-right: 6px;
    }
    .badge-sur    { background: #e8f5e9; color: #2e7d32; }
    .badge-real   { background: #e3f2fd; color: #1565c0; }
    .badge-ambi   { background: #fff3e0; color: #e65100; }
    .meta-row     { color: #555; font-size: 0.85rem; margin-top: 0.3rem; }
    .score-label  { font-size: 2rem; font-weight: 700; color: #333; }
    .score-sub    { font-size: 0.75rem; color: #888; }
    hr.thin       { border: none; border-top: 1px solid #eee; margin: 1rem 0; }
</style>
""", unsafe_allow_html=True)

# ── Utilitaires ────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent.resolve()
EXPERT_PL_PATH = str(BASE_DIR / "expert_system.pl")

def find_swipl() -> str:
    candidate = shutil.which("swipl")
    if candidate:
        return candidate
    for p in [
        r"C:\Program Files\swipl\bin\swipl.exe",
        r"C:\Program Files (x86)\swipl\bin\swipl.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\swipl\bin\swipl.exe"),
    ]:
        if Path(p).exists():
            return p
    return "swipl"

SWIPL = find_swipl()

def _run_prolog_json(query: str, expect_list: bool = True):
    """Exécute une requête SWI-Prolog et extrait la charge JSON retournée."""
    try:
        proc = subprocess.run(
            [SWIPL, "-q", "-s", EXPERT_PL_PATH, "-g", query],
            cwd=str(BASE_DIR), capture_output=True,
            text=True, encoding="utf-8", timeout=10
        )
        raw = proc.stdout.strip()
        start_ch, end_ch = ("[", "]") if expect_list else ("{", "}")
        s, e = raw.find(start_ch), raw.rfind(end_ch)
        if s != -1 and e >= s:
            return json.loads(raw[s:e+1])
        return [] if expect_list else None
    except FileNotFoundError:
        st.error(
            "SWI-Prolog est introuvable. "
            "Installez-le depuis [swi-prolog.org](https://www.swi-prolog.org/download/stable) "
            "et ajoutez-le au PATH."
        )
        return [] if expect_list else None
    except Exception as e:
        st.error(f"Erreur moteur Prolog : {e}")
        return [] if expect_list else None

@st.cache_data(show_spinner=False)
def recommander(bac, moyenne, notes_t, interets_t, villes_t, budget, statut, duree_pref, top_n):
    notes_pl    = "[" + ", ".join(f"[{m}, {float(n):.1f}]" for m, n in notes_t) + "]"
    interets_pl = "[" + ", ".join(interets_t) + "]"
    villes_pl   = "[" + ", ".join(villes_t) + "]"
    query = (
        f"recommander_json({bac}, {moyenne:.2f}, {notes_pl}, {interets_pl}, "
        f"{villes_pl}, {budget}, {statut}, {duree_pref}, {top_n}), halt."
    )
    return _run_prolog_json(query, expect_list=True)

@st.cache_data(show_spinner=False)
def diagnostiquer(formation_id, bac, moyenne, villes_t, budget, statut, duree_pref):
    villes_pl = "[" + ", ".join(villes_t) + "]"
    query = (
        f"diagnostiquer_json({int(formation_id)}, {bac}, {moyenne:.2f}, "
        f"{villes_pl}, {budget}, {statut}, {duree_pref}), halt."
    )
    return _run_prolog_json(query, expect_list=False)

@st.cache_data(show_spinner=False)
def load_formations_df():
    csv_file = BASE_DIR / "formations.csv"
    if not csv_file.exists():
        return None
    return pd.read_csv(csv_file)

def badge_html(cat):
    cls  = {"Sûr": "badge-sur", "Réaliste": "badge-real", "Ambitieux": "badge-ambi"}.get(cat, "badge-real")
    return f'<span class="badge {cls}">{cat}</span>'

DUREES_PREF = {
    "indifferent": "Indifférente (2 à 7 ans)",
    "courte": "Courte (2 à 3 ans)",
    "moyenne": "Moyenne (4 à 5 ans)",
    "longue": "Longue (6 à 7 ans)",
}

def export_md(resultats, bac_nom, moyenne, interets, villes, budget, statut, duree_pref="indifferent"):
    lines = [
        "# Fiche d'orientation post-bac",
        f"**Bac :** {bac_nom}  |  **Moyenne :** {moyenne:.2f}/20  |  "
        f"**Budget :** {budget:,} DH  |  **Statut :** {statut}  |  "
        f"**Durée :** {DUREES_PREF.get(duree_pref, duree_pref)}",
        f"**Villes :** {', '.join(VILLES.get(v, v) for v in villes) or 'toutes'}  |  "
        f"**Intérêts :** {', '.join(INTERETS.get(i, i) for i in interets) or '—'}",
        "",
    ]
    for r in resultats:
        lines.append(f"## {r['rang']}. {r['nom']} — {r['categorie']} ({r['score']}/100)")
        lines.append(
            f"- Ville : {VILLES.get(r['ville'], r['ville'].capitalize())}  |  Durée : {r['duree']} ans  |  "
            f"Statut : {r['statut'].capitalize()}  |  Frais : {r['frais']:,} DH/an"
        )
        details = r.get("score_details")
        if details:
            lines.append(
                f"- Score détaillé : Intérêts {details['interets']['score']}/40  |  "
                f"Seuil {details['academique_seuil']['score']}/25  |  "
                f"Matières clés {details['matieres_cles']['score']}/20  |  "
                f"Ville {details['ville']['score']}/15"
            )
        if r.get("points_forts"):
            lines.append(f"- Points forts : {', '.join(r['points_forts'])}")
        if r.get("alertes"):
            lines.append(f"- À surveiller : {', '.join(r['alertes'])}")
        if r.get("regles_appliquees"):
            lines.append("- Règles activées : " + " ; ".join(r["regles_appliquees"]))
        lines.append(f"- Repli conseillé : {r.get('repli', '—')}")
        lines.append("")
    return "\n".join(lines)


# ── Sidebar ────────────────────────────────────────────────────────────────────

BACS = {
    "sm":           "Sciences Mathématiques (SM)",
    "spc":          "Physique-Chimie (SPC)",
    "svt":          "Sciences de la Vie et de la Terre (SVT)",
    "eco":          "Sciences Économiques",
    "tgc":          "Techniques de Gestion et Comptabilité",
    "ste":          "Sciences et Technologies Électriques",
    "stm":          "Sciences et Technologies Mécaniques",
    "lettres":      "Lettres",
    "humaines":     "Sciences Humaines",
    "arts_appliques": "Arts Appliqués",
}

INTERETS = {
    "genie_logiciel": "Génie logiciel & Développement",
    "intelligence_artificielle": "Intelligence artificielle",
    "data_science": "Data Science, Big Data & Statistiques",
    "cybersecurite": "Cybersécurité",
    "reseaux": "Réseaux, Cloud & IoT",
    "telecom": "Télécommunications",
    "genie_civil": "Génie civil & BTP",
    "genie_industriel": "Génie industriel, Procédés & Chimie",
    "mecanique": "Génie mécanique & Électromécanique",
    "electronique": "Électronique, Électrique & Syst. embarqués",
    "aeronautique": "Aéronautique & Aviation",
    "energie_environnement": "Énergie renouvelable & Environnement",
    "logistique": "Logistique & Supply Chain",
    "medecine_generale": "Médecine & Santé publique",
    "chirurgie": "Chirurgie",
    "dentaire": "Médecine dentaire",
    "soins_infirmiers": "Paramédical & Soins infirmiers",
    "biologie": "Biologie & Biotechnologie",
    "agronomie": "Agronomie, Agroalimentaire & Vétérinaire",
    "finance": "Finance & Marchés",
    "audit": "Audit & Expertise comptable",
    "comptabilite": "Comptabilité & Fiscalité",
    "banque": "Banque & Assurance",
    "marketing": "Marketing & Distribution",
    "commerce_international": "Commerce international",
    "gestion_entreprise": "Management, RH & Gestion d'entreprise",
    "droit_affaires": "Droit des affaires & Juriste",
    "justice": "Justice, Magistrature & Admin. publique",
    "diplomatie": "Diplomatie",
    "relations_internationales": "Relations internationales & ONG",
    "journalisme": "Journalisme & Médias",
    "communication": "Communication & Édition",
    "traduction": "Traduction & Rédaction",
    "tourisme": "Tourisme, Hôtellerie & Événementiel",
    "enseignement": "Enseignement & Pédagogie",
    "sciences_humaines": "Sociologie, Culture & Recherche sociale",
    "grandes_ecoles_recherche": "Prépa Grandes Écoles & Recherche",
    "architecture": "Architecture & Patrimoine",
    "urbanisme": "Urbanisme & Aménagement",
    "design": "Design (Graphique, Produit, Intérieur, 3D)",
    "arts_graphiques": "Arts plastiques & Visuels",
    "militaire_marine": "Carrières militaires & Marine",
}

VILLES = {
    "casablanca": "Casablanca",
    "rabat": "Rabat",
    "marrakech": "Marrakech",
    "fes": "Fès",
    "tanger": "Tanger",
    "agadir": "Agadir",
    "oujda": "Oujda",
    "kenitra": "Kénitra",
    "settat": "Settat",
    "meknes": "Meknès",
    "el_jadida": "El Jadida",
    "tetouan": "Tétouan",
    "mohammedia": "Mohammédia",
    "beni_mellal": "Béni Mellal",
    "errachidia": "Errachidia",
    "benguerir": "Benguérir",
    "ifrane": "Ifrane",
    "safi": "Safi",
    "sale": "Salé",
    "berrechid": "Berrechid",
    "berkane": "Berkane",
    "khouribga": "Khouribga",
    "al_hoceima": "Al Hoceïma",
    "dakhla": "Dakhla",
}

# Matières officielles du Baccalauréat marocain (National, Régional et Contrôle Continu)
MATIERES = {
    "maths": "Mathématiques",
    "physique_chimie": "Physique-Chimie",
    "svt": "SVT",
    "sciences_ingenieur": "Sciences de l'Ingénieur",
    "economie": "Économie générale & statistiques",
    "eoae": "Économie & org. des entreprises",
    "comptabilite": "Comptabilité & maths financières",
    "informatique_gestion": "Informatique de gestion",
    "droit": "Droit",
    "francais": "Français",
    "anglais": "Anglais (LV2)",
    "arabe": "Langue et littérature arabes",
    "philosophie": "Philosophie",
    "histoire_geo": "Histoire-Géographie",
    "traduction": "Traduction",
    "education_islamique": "Éducation islamique",
    "sport": "Éducation physique (EPS)",
    "design": "Design & Arts appliqués",
    "culture_plastique": "Culture plastique & Hist. de l'art",
    "informatique_infographie": "Informatique & Infographie",
}

# Matières de l'examen national (2ème Bac) affichées par série : paires (code_matiere, note_defaut)
MATIERES_PAR_BAC = {
    ("sm",): [
        ("maths", 16.0), ("physique_chimie", 15.0), ("svt", 14.0),
        ("philosophie", 13.0), ("anglais", 15.0),
    ],
    ("spc",): [
        ("maths", 15.0), ("physique_chimie", 16.0), ("svt", 15.0),
        ("philosophie", 13.0), ("anglais", 15.0),
    ],
    ("svt",): [
        ("maths", 14.5), ("svt", 16.0), ("physique_chimie", 15.0),
        ("philosophie", 13.0), ("anglais", 14.5),
    ],
    ("ste", "stm"): [
        ("sciences_ingenieur", 16.0), ("maths", 15.0), ("physique_chimie", 14.0),
        ("philosophie", 12.0), ("anglais", 14.0),
    ],
    ("eco",): [
        ("economie", 15.5), ("comptabilite", 15.0), ("maths", 13.5),
        ("eoae", 14.5), ("philosophie", 13.0), ("anglais", 14.5),
    ],
    ("tgc",): [
        ("comptabilite", 15.5), ("eoae", 15.0), ("maths", 13.5),
        ("economie", 14.0), ("philosophie", 13.0), ("anglais", 14.5),
    ],
    ("lettres",): [
        ("arabe", 15.0), ("anglais", 15.0), ("histoire_geo", 13.5),
        ("philosophie", 14.0),
    ],
    ("humaines",): [
        ("histoire_geo", 15.0), ("philosophie", 14.5), ("arabe", 14.5),
        ("anglais", 14.5),
    ],
    ("arts_appliques",): [
        ("design", 16.0), ("culture_plastique", 15.0),
        ("philosophie", 13.0), ("anglais", 14.0),
    ],
}

# Matières complémentaires officielles (1ère Bac Régional / Contrôle Continu) propres à chaque série
MATIERES_COMPLEMENTAIRES_PAR_BAC = {
    ("sm",): ["sciences_ingenieur", "francais", "arabe", "histoire_geo", "traduction", "education_islamique", "sport"],
    ("spc",): ["arabe", "histoire_geo", "traduction", "education_islamique", "sport"],
    ("svt",): ["francais", "arabe", "histoire_geo", "traduction", "education_islamique", "sport"],
    ("ste", "stm"): ["francais", "arabe", "education_islamique", "sport"],
    ("eco", "tgc"): ["francais", "histoire_geo", "arabe", "informatique_gestion", "droit", "education_islamique", "sport"],
    ("lettres", "humaines"): ["francais", "maths", "education_islamique", "sport"],
    ("arts_appliques",): ["francais", "informatique_infographie", "maths", "arabe", "education_islamique", "sport"],
}

DEFAULT_INTERETS_PAR_BAC = {
    ("sm", "spc", "svt"):     ["genie_logiciel", "intelligence_artificielle"],
    ("ste", "stm"):           ["electronique", "mecanique"],
    ("eco", "tgc"):           ["finance", "marketing"],
    ("lettres", "humaines"):  ["droit_affaires", "communication"],
}

def _primary_subjects_for_bac(bac_code: str):
    return next(
        (items for group, items in MATIERES_PAR_BAC.items() if bac_code in group),
        MATIERES_PAR_BAC[("sm",)],
    )

def _complementary_subjects_for_bac(bac_code: str):
    return next(
        (items for group, items in MATIERES_COMPLEMENTAIRES_PAR_BAC.items() if bac_code in group),
        MATIERES_COMPLEMENTAIRES_PAR_BAC[("sm",)],
    )

def partition_balanced_portfolio(pool: list, top_n: int) -> dict:
    """Réorganise les résultats déjà classés par Prolog selon les 3 catégories sans recalcul."""
    per_cat = max(1, (top_n + 2) // 3)
    return {
        cat: [item for item in pool if item.get("categorie") == cat][:per_cat]
        for cat in ("Ambitieux", "Réaliste", "Sûr")
    }

def render_score_chart(items: list):
    """Affiche un graphique empilé des 4 composantes de score (40/25/20/15)."""
    rows = []
    criteria = [
        ("interets", "Intérêts (/40)"),
        ("academique_seuil", "Seuil & sélectivité (/25)"),
        ("matieres_cles", "Matières clés (/20)"),
        ("ville", "Ville (/15)"),
    ]
    order = []
    for item in items:
        details = item.get("score_details")
        if not details:
            continue
        label = f"#{item['rang']} {item['nom']}"
        order.append(label)
        for key, crit_label in criteria:
            rows.append({
                "Formation": label,
                "Critère": crit_label,
                "Points": float(details[key]["score"]),
            })
    if not rows:
        return
    df_chart = pd.DataFrame(rows)
    chart = (
        alt.Chart(df_chart)
        .mark_bar()
        .encode(
            x=alt.X("Points:Q", title="Contribution au score (/100)", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("Formation:N", sort=order, title=None),
            color=alt.Color("Critère:N", title="Critère"),
            tooltip=["Formation:N", "Critère:N", alt.Tooltip("Points:Q", format=".1f")],
        )
        .properties(height=max(140, len(order) * 34))
    )
    st.altair_chart(
        chart,
        alt="Répartition du score sur 100 entre intérêts, seuil, matières clés et ville pour les formations affichées",
    )

def _format_type_label(type_code: str) -> str:
    return (type_code or "").replace("_", " ").capitalize()

def build_concise_reason(item: dict) -> str:
    """Construit une explication synthétique en une ligne à partir des sorties Prolog."""
    parts = []
    interets_communs = item.get("interets_communs") or []
    details = item.get("score_details") or {}
    if interets_communs:
        labels = [INTERETS.get(i, i.replace("_", " ")) for i in interets_communs[:2]]
        parts.append("Intérêts alignés (" + ", ".join(labels) + ")")
    elif "interets" in details:
        s_int = details["interets"]
        parts.append(f"Intérêts : {s_int['satisfaits']}/{s_int['demandes']}")

    diff = float(item.get("diff", 0.0))
    if item.get("mode_selection") == "ouvert":
        parts.append("accès ouvert")
    elif diff >= 0:
        parts.append(f"moyenne +{diff:.2f} pt au-dessus du seuil ({item['seuil']}/20)")
    else:
        parts.append(f"à {diff:+.2f} pt du seuil ({item['seuil']}/20)")

    forts = item.get("points_forts") or []
    if forts:
        parts.append("points forts : " + ", ".join(MATIERES.get(m, m) for m in forts[:2]))
    return " · ".join(parts) + "."

def render_recommendation_card(item: dict, view_mode: str):
    """Affiche une recommandation selon 3 niveaux progressifs (résumé, détails, XAI Prolog)."""
    cat = item.get("categorie", "Réaliste")
    diff = float(item.get("diff", 0.0))
    frais_txt = "gratuit" if item["frais"] == 0 else f"{item['frais']:,} DH/an"
    ville_lbl = VILLES.get(item["ville"], item["ville"].capitalize())
    type_lbl = _format_type_label(item.get("type", ""))
    details = item.get("score_details")

    with st.container():
        # Niveau 1 : toujours visible
        left, right = st.columns([5, 1])

        with left:
            st.markdown(
                f"### {item['rang']}. {item['nom']} "
                f"{badge_html(cat)}",
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="meta-row">'
                f"{type_lbl} · "
                f"{ville_lbl} · "
                f"{item['duree']} ans · "
                f"{item['statut'].capitalize()} · "
                f"{frais_txt}"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.caption(build_concise_reason(item))

        with right:
            st.markdown(
                f'<div style="text-align:center">'
                f'<div class="score-label">{item["score"]}</div>'
                f'<div class="score-sub">/ 100</div>'
                f"</div>",
                unsafe_allow_html=True,
            )

        # Niveau 2 : replié par défaut
        with st.expander("Détails", expanded=False, key=f"exp_{view_mode}_{item['id']}"):
            if details:
                st.markdown("**Décomposition du score (40 / 25 / 20 / 15)**")
                b1, b2 = st.columns(2)
                s_int = details["interets"]
                s_seu = details["academique_seuil"]
                s_mat = details["matieres_cles"]
                s_vil = details["ville"]
                with b1:
                    st.progress(
                        min(1.0, float(s_int["score"]) / 40.0),
                        text=f"Intérêts : {s_int['score']} / 40 ({s_int['satisfaits']}/{s_int['demandes']})",
                    )
                    st.progress(
                        min(1.0, float(s_seu["score"]) / 25.0),
                        text=f"Seuil & sélectivité : {s_seu['score']} / 25",
                    )
                with b2:
                    st.progress(
                        min(1.0, float(s_mat["score"]) / 20.0),
                        text=f"Matières clés : {s_mat['score']} / 20 (moy. {s_mat['moyenne_cles']}/20)",
                    )
                    st.progress(
                        min(1.0, float(s_vil["score"]) / 15.0),
                        text=f"Localisation : {s_vil['score']} / 15",
                    )

            c1, c2 = st.columns(2)

            with c1:
                st.markdown("**Pourquoi cette formation ?**")
                if item["mode_selection"] == "ouvert":
                    st.write("Accès ouvert — aucun seuil éliminatoire.")
                elif diff >= 0:
                    st.write(f"Moyenne au-dessus du seuil de {item['seuil']}/20 (+{diff:.2f} pt).")
                else:
                    st.write(f"Moyenne légèrement en dessous du seuil ({diff:+.2f} pt).")
                if item.get("interets_communs"):
                    st.write("Débouchés en phase : " + ", ".join(item["interets_communs"]) + ".")
                if item.get("points_forts"):
                    forts_lbl = [MATIERES.get(m, m) for m in item["points_forts"]]
                    st.write("Bonnes notes en : " + ", ".join(forts_lbl) + " (≥ 14/20).")

            with c2:
                st.markdown("**Points de vigilance**")
                if item.get("alertes"):
                    alertes_lbl = [MATIERES.get(m, m) for m in item["alertes"]]
                    st.warning("Note faible en : " + ", ".join(alertes_lbl) + " (< 12/20).")
                else:
                    st.write("Aucune matière clé en difficulté.")

                if details:
                    evaluees = details["matieres_cles"].get("evaluees", [])
                    manquantes = details["matieres_cles"].get("manquantes", [])
                    if manquantes:
                        manq_lbl = ", ".join(MATIERES.get(m, m) for m in manquantes)
                        if not evaluees:
                            st.info(
                                f"Matières clés non renseignées ({manq_lbl}) : score plafonné à ≤ 9/20 sans bonus. "
                                "Complétez-les dans « Autres matières » pour affiner."
                            )
                        else:
                            eval_lbl = ", ".join(MATIERES.get(m, m) for m in evaluees)
                            st.caption(
                                f"Matière(s) clé(s) non renseignée(s) : {manq_lbl} "
                                f"(évaluation basée sur : {eval_lbl})."
                            )

                if item["mode_selection"] == "concours":
                    st.write("Concours d'entrée éliminatoire.")

                if item.get("repli"):
                    st.caption(f"Repli conseillé : {item['repli']}")

        # Niveau 3 : explication avancée Prolog & trace technique (expander frère, replié par défaut)
        with st.expander(
            "Explication avancée (Prolog & XAI)",
            expanded=False,
            key=f"exp_adv_{view_mode}_{item['id']}",
        ):
            if item.get("regles_appliquees"):
                st.markdown("**Règles symboliques activées (Prolog)**")
                for regle in item["regles_appliquees"]:
                    st.caption(f"• {regle}")

            st.markdown("**Paramètres d'inférence et trace de score**")
            st.caption(
                f"Catégorie : {cat} · Mode d'admission : {item['mode_selection']} · "
                f"Seuil indicatif : {item['seuil']}/20 · Écart : {diff:+.2f} pt"
            )
            if details:
                s_int = details["interets"]
                s_seu = details["academique_seuil"]
                s_mat = details["matieres_cles"]
                s_vil = details["ville"]
                eval_txt = ", ".join(s_mat.get("evaluees", [])) or "aucune"
                manq_txt = ", ".join(s_mat.get("manquantes", [])) or "aucune"
                st.caption(
                    f"Intérêts : {s_int['score']}/{s_int['max']} ({s_int['satisfaits']}/{s_int['demandes']}) · "
                    f"Seuil : {s_seu['score']}/{s_seu['max']} (écart {s_seu['diff']:+.2f})"
                )
                st.caption(
                    f"Matières clés : {s_mat['score']}/{s_mat['max']} (moy. {s_mat['moyenne_cles']}/20 ; "
                    f"évaluées : {eval_txt} ; manquantes : {manq_txt}) · "
                    f"Ville : {s_vil['score']}/{s_vil['max']} (statut : {s_vil['statut']})"
                )

        st.markdown('<hr class="thin">', unsafe_allow_html=True)

def render_diagnostic_panel(
    df_formations,
    pool: list,
    displayed_ids: set,
    bac: str,
    moyenne: float,
    villes_t: tuple,
    budget: int,
    statut: str,
    duree_pref: str,
    top_n: int,
    view_mode: str,
):
    """Panneau interactif « Pourquoi pas cette formation ? » basé sur diagnostiquer_json/7."""
    with st.expander(
        "Pourquoi pas cette formation ? — Diagnostic d'éligibilité",
        expanded=False,
        key="diag_expander",
    ):
        if df_formations is None or df_formations.empty:
            st.error("Fichier formations.csv introuvable.")
            return

        labels_by_id = {
            int(row["ID"]): f"{row['Name']} — {VILLES.get(row['City'], row['City'])} ({row['Type']})"
            for _, row in df_formations.iterrows()
        }
        ids = list(labels_by_id.keys())
        st.session_state.setdefault("diag_formation_id", ids[0])
        diag_id = st.selectbox(
            "Choisir une formation à diagnostiquer",
            options=ids,
            format_func=lambda fid: labels_by_id[fid],
            key="diag_formation_id",
        )
        diag = diagnostiquer(diag_id, bac, moyenne, villes_t, budget, statut, duree_pref)
        if not diag:
            st.error("Impossible de récupérer le diagnostic depuis SWI-Prolog.")
            return

        if diag.get("eligible"):
            match = next((r for r in pool if r.get("id") == diag_id), None)
            if match is not None:
                if diag_id in displayed_ids:
                    st.success(
                        f"**{diag['nom']}** est éligible et affichée dans vos recommandations — "
                        f"catégorie **{match['categorie']}**, score **{match['score']}/100**, "
                        f"rang global **#{match['rang']}** sur {len(pool)} formation(s) éligible(s)."
                    )
                else:
                    st.info(
                        f"**{diag['nom']}** est éligible (hors Top {top_n} affiché) — "
                        f"catégorie **{match['categorie']}**, score **{match['score']}/100**, "
                        f"rang global **#{match['rang']}** sur {len(pool)} formation(s) éligible(s)."
                    )
                    if view_mode == "classement":
                        st.caption(
                            f"Elle n'apparaît pas dans le Top {top_n} actuel uniquement parce que "
                            f"{match['rang'] - 1} autre(s) formation(s) éligible(s) obtiennent un meilleur score."
                        )
                    else:
                        st.caption(
                            f"En mode portefeuille équilibré ({top_n} places), d'autres formations de sa catégorie "
                            "sont retenues en priorité."
                        )
            else:
                st.info(
                    f"**{diag.get('nom', 'Cette formation')}** est éligible selon le diagnostic Prolog "
                    f"(catégorie : **{diag.get('categorie', '—')}**), mais son rang global est indisponible "
                    "dans les résultats retournés."
                )
        else:
            st.error(f"**{diag.get('nom', 'Formation')}** est exclue (inéligible) pour votre profil actuel :")
            for raison in diag.get("raisons", []):
                st.write(f"- {raison.get('message', '')}")

# Initialisation de l'état de session avant instanciation des widgets
st.session_state.setdefault("bac_input", "sm")
st.session_state.setdefault("moy", 15.5)
st.session_state.setdefault("villes", ["casablanca", "rabat"])
st.session_state.setdefault("budget", 1000)
st.session_state.setdefault("statut", "public")
st.session_state.setdefault("duree_pref", "indifferent")
st.session_state.setdefault("top_n", 5)

with st.sidebar:
    st.markdown("### Votre profil")
    st.caption("Les résultats se mettent à jour automatiquement.")

    bac = st.selectbox(
        "Série du bac",
        list(BACS.keys()),
        format_func=lambda k: BACS[k],
        key="bac_input",
    )

    moyenne = st.slider("Moyenne générale (/20)", 10.0, 20.0, step=0.1, key="moy")

    st.markdown("**Notes par matière**")
    st.caption("Matières de l'examen national (2ème Bac).")
    col1, col2 = st.columns(2)
    notes = {}

    primary_subjects = _primary_subjects_for_bac(bac)
    mid = (len(primary_subjects) + 1) // 2
    for idx, (code, default_val) in enumerate(primary_subjects):
        target_col = col1 if idx < mid else col2
        pri_key = f"n_pri_{code}"
        st.session_state.setdefault(pri_key, default_val)
        with target_col:
            notes[code] = st.number_input(
                MATIERES[code], 0.0, 20.0, step=0.5, key=pri_key
            )

    complementary_codes = _complementary_subjects_for_bac(bac)
    with st.expander("Autres matières de cette série (Régional / CC, optionnel)", expanded=False):
        st.caption("Seules les matières officielles complémentaires de la série sélectionnée sont proposées.")
        opt_c1, opt_c2 = st.columns(2)
        opt_mid = (len(complementary_codes) + 1) // 2
        for idx, code in enumerate(complementary_codes):
            target_col = opt_c1 if idx < opt_mid else opt_c2
            opt_key = f"n_opt_{code}"
            st.session_state.setdefault(opt_key, None)
            with target_col:
                val = st.number_input(
                    MATIERES[code],
                    min_value=0.0,
                    max_value=20.0,
                    step=0.5,
                    placeholder="Optionnel",
                    key=opt_key,
                )
                if val is not None:
                    notes[code] = val

    st.markdown("**Centres d'intérêt**")
    def_int = next((v for k, v in DEFAULT_INTERETS_PAR_BAC.items() if bac in k), ["design", "architecture"])
    int_key = f"int_{bac}"
    st.session_state.setdefault(int_key, list(def_int))

    interets = st.multiselect(
        "Centres d'intérêt",
        list(INTERETS.keys()),
        format_func=lambda k: INTERETS[k],
        key=int_key,
        label_visibility="collapsed",
    )

    st.markdown("**Villes acceptées**")
    villes = st.multiselect(
        "Villes acceptées",
        list(VILLES.keys()),
        format_func=lambda k: VILLES[k],
        key="villes",
        label_visibility="collapsed",
    )

    st.markdown("**Budget, statut & durée**")
    c1, c2 = st.columns(2)
    with c1:
        budget = st.number_input(
            "Budget max (DH)",
            min_value=0,
            max_value=150000,
            step=1000,
            key="budget",
            help=(
                "1 000 DH par défaut pour inclure les frais d'inscription publics "
                "(ISTA / BTS ~800 DH/an). Réglez à 0 DH pour exclure toute formation à frais > 0."
            ),
        )
    with c2:
        statut = st.selectbox("Statut", ["public","prive","indifferent"],
                              format_func=lambda s: {"public":"Public","prive":"Privé",
                                                     "indifferent":"Indifférent"}[s],
                              key="statut")

    duree_pref = st.selectbox(
        "Durée d'études souhaitée",
        list(DUREES_PREF.keys()),
        format_func=lambda d: {
            "indifferent": "Indifférente (2 à 7 ans)",
            "courte": "Courte (2 à 3 ans — BTS, ISTA, EST, Licence, FST)",
            "moyenne": "Moyenne (4 à 5 ans — Ingénieur, ENCG, ENSAD)",
            "longue": "Longue (6 à 7 ans — Médecine, Dentaire, Architecture, IAV)",
        }[d],
        key="duree_pref",
    )

    top_n = st.slider("Nombre de résultats", 3, 10, key="top_n")

    if st.button("Recalculer", width="stretch"):
        st.cache_data.clear()
        st.rerun()


# ── Calcul ─────────────────────────────────────────────────────────────────────

notes_t   = tuple((m, float(notes[m])) for m in notes)
interets_t = tuple(interets)
villes_t   = tuple(villes)

pool = recommander(bac, moyenne, notes_t, interets_t, villes_t, budget, statut, duree_pref, 100)
resultats = pool[:top_n]
df_formations = load_formations_df()


# ── En-tête ────────────────────────────────────────────────────────────────────

st.markdown("## Orientation post-bac au Maroc")
st.caption(
    f"Bac **{BACS[bac]}** · moyenne **{moyenne:.2f}/20** · "
    f"budget **{budget:,} DH** · statut **{statut}** · durée **{DUREES_PREF[duree_pref]}**"
)
st.markdown('<hr class="thin">', unsafe_allow_html=True)


# ── Onglets ────────────────────────────────────────────────────────────────────

tab_res, tab_comment, tab_data = st.tabs(
    ["Recommandations", "Comment ça marche ?", "Toutes les formations"]
)


# ── Tab 1 : Recommandations ────────────────────────────────────────────────────

with tab_res:
    st.session_state.setdefault("mode_affichage", "classement")
    view_mode = st.segmented_control(
        "Mode de présentation",
        options=["classement", "equilibre"],
        format_func=lambda m: {
            "classement": "Classement par score (Top N)",
            "equilibre": "Portefeuille équilibré (Sûr / Réaliste / Ambitieux)",
        }[m],
        selection_mode="single",
        required=True,
        key="mode_affichage",
    )
    if view_mode is None:
        view_mode = "classement"

    if not pool:
        if villes:
            st.warning("Aucune formation ne correspond à votre profil dans les villes sélectionnées.")
        else:
            st.warning(
                "Aucune formation ne correspond aux contraintes sélectionnées "
                "(bac, budget, statut, durée et seuil d'admission)."
            )
        displayed_items = []
    else:
        counts = {
            cat: sum(1 for item in pool if item.get("categorie") == cat)
            for cat in ("Sûr", "Réaliste", "Ambitieux")
        }
        st.caption(
            f"Répartition éligible : **{counts['Sûr']} Sûr** · "
            f"**{counts['Réaliste']} Réaliste** · **{counts['Ambitieux']} Ambitieux**"
        )

        if view_mode == "classement":
            displayed_items = resultats
            export_items = resultats
        else:
            grouped = partition_balanced_portfolio(pool, top_n)
            displayed_items = [item for cat in ("Ambitieux", "Réaliste", "Sûr") for item in grouped[cat]]
            export_items = displayed_items

        col_titre, col_dl = st.columns([4, 1], vertical_alignment="bottom")
        with col_titre:
            if view_mode == "classement":
                st.markdown(f"**Top {len(displayed_items)} sur {len(pool)} formation(s) éligible(s)**")
            else:
                st.markdown(
                    f"**Portefeuille équilibré ({len(displayed_items)} sélectionnée(s) sur {len(pool)} éligibles)**"
                )
        with col_dl:
            st.download_button(
                "Télécharger la fiche",
                data=export_md(export_items, BACS[bac], moyenne, interets, villes, budget, statut, duree_pref),
                file_name="orientation.md",
                mime="text/markdown",
                width="stretch",
            )

        with st.expander("Comparaison visuelle des scores (40 / 25 / 20 / 15)", expanded=False, key="chart_exp"):
            render_score_chart(displayed_items)

        if view_mode == "classement":
            for item in displayed_items:
                render_recommendation_card(item, view_mode)
        else:
            st.caption("Réorganisation par catégorie à partir des rangs et scores calculés par Prolog.")
            for cat in ("Ambitieux", "Réaliste", "Sûr"):
                cat_items = grouped[cat]
                st.markdown(f"#### {badge_html(cat)} ({len(cat_items)})", unsafe_allow_html=True)
                if not cat_items:
                    st.caption("Aucune formation éligible dans cette catégorie pour les critères actuels.")
                else:
                    for item in cat_items:
                        render_recommendation_card(item, view_mode)

    displayed_ids = {item["id"] for item in displayed_items}
    render_diagnostic_panel(
        df_formations, pool, displayed_ids, bac, moyenne, villes_t, budget, statut, duree_pref, top_n, view_mode
    )


# ── Tab 2 : Comment ça marche ──────────────────────────────────────────────────

with tab_comment:
    st.markdown("""
L'orientation repose sur un moteur à règles logiques (**SWI-Prolog**) qui évalue votre dossier en quatre étapes :

1. **Filtrage strict de vos contraintes** — Seules les formations compatibles avec votre série de bac, les villes sélectionnées (ou toutes les villes si aucune n'est choisie), votre budget annuel, votre préférence public/privé, la durée d'études souhaitée et le seuil minimal sont retenues.
2. **Score de compatibilité (/100)** — Chaque formation éligible est notée selon vos centres d'intérêt (**40 pts**), votre marge par rapport au seuil (**25 pts**), vos notes dans les matières clés (**20 pts**) et la localisation (**15 pts**).
3. **Catégorie de risque** — Les recommandations sont classées en **Sûr**, **Réaliste** ou **Ambitieux** pour composer un portefeuille équilibré.
4. **Explications transparentes** — Chaque recommandation détaille ses atouts, les matières manquantes ou fragiles, une piste de repli et un diagnostic d'éligibilité.
""")

    with st.expander("Détails techniques (Moteur Prolog)", expanded=False, key="tech_prolog_exp"):
        st.markdown("""
- **Éligibilité (`est_eligible_profil/7`)** : vérifie de manière conjonctive le bac accepté, l'appartenance stricte de la ville (`est_eligible_ville/2`, liste vide = toutes villes), le budget (`Budget >= Frais`), le statut, la durée souhaitée (`est_eligible_duree/2`) et le plancher sélectif (`Moyenne >= Seuil - 1,5` hors filières à accès ouvert).
- **Décomposition du score (`calculer_score_detaille/9`)** : somme bornée dans `[0, 100]` de quatre composantes exactes — intérêts (`0..40`, avec table de synonymes `synonyme_interet/2`), seuil et sélectivité (`0..25`), matières clés (`0..20`, moyenne pondérée plafonnée à `<= 9/20` si aucune matière clé n'est renseignée) et ville (`15` si ville acceptée, `10` si indifférent).
- **Catégorisation (`evaluer_categorie/5`)** : **Sûr** (`accès ouvert`, filière courte à `>= +0,5 pt` ou sélective hors concours dès `+2,5 pts`), **Ambitieux** (`concours` / très sélective admissible dès `-1,5 pt`, ou `-1,5 <= écart < +0,8 pt`), **Réaliste** (`écart >= +0,8 pt` hors cas précédents).
- **Diagnostic et repli (`diagnostiquer_ineligibilite/9`, `suggerer_repli_contextuel/3`)** : explique toute exclusion critère par critère (`bac`, `ville`, `budget`, `statut`, `duree`, `seuil`) et propose une filière alternative distincte adaptée au profil.
""")


# ── Tab 3 : Toutes les formations ──────────────────────────────────────────────

with tab_data:
    if df_formations is not None:
        df = df_formations

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Formations", len(df))
        c2.metric("Villes", df["City"].nunique())
        c3.metric("Publiques", (df["Status"].str.lower() == "public").sum())
        c4.metric("Privées",   (df["Status"].str.lower() == "prive").sum())

        f1, f2 = st.columns(2)
        with f1:
            vf = st.multiselect(
                "Ville",
                sorted(df["City"].unique()),
                format_func=lambda v: VILLES.get(v, v.capitalize()),
                key="f_ville",
            )
        with f2:
            tf = st.multiselect(
                "Type",
                sorted(df["Type"].unique()),
                format_func=_format_type_label,
                key="f_type",
            )

        df_view = df.copy()
        if vf: df_view = df_view[df_view["City"].isin(vf)]
        if tf: df_view = df_view[df_view["Type"].isin(tf)]

        st.dataframe(
            df_view,
            width="stretch",
            height=440,
            hide_index=True,
            column_config={
                "ID": st.column_config.NumberColumn("ID", format="%d", width="small"),
                "Name": st.column_config.TextColumn("Formation", width="medium"),
                "Type": st.column_config.TextColumn("Type", width="small"),
                "City": st.column_config.TextColumn("Ville", width="small"),
                "AcceptedBacs": st.column_config.TextColumn("Bacs acceptés", width="medium"),
                "Threshold": st.column_config.NumberColumn("Seuil", format="%.1f"),
                "KeySubjects": st.column_config.TextColumn("Matières clés", width="medium"),
                "SelectionMode": st.column_config.TextColumn("Sélection", width="small"),
                "Duration": st.column_config.NumberColumn("Durée (ans)", format="%d"),
                "Debouches": st.column_config.TextColumn("Débouchés", width="medium"),
                "Status": st.column_config.TextColumn("Statut", width="small"),
                "AnnualFees": st.column_config.NumberColumn("Frais (DH/an)", format="%d"),
            },
            alt="Catalogue filtrable des 100 formations post-bac au Maroc",
        )
        st.caption(f"{len(df_view)} formation(s) affichée(s) sur {len(df)}.")
    else:
        st.error("Fichier formations.csv introuvable.")
