"""
Système Expert d'Orientation Post-Bac au Maroc
Module : Fondements Avancés de l'IA (Master IA - S1) — Pr. Hasna ELALAOUI
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
import streamlit as st
import pandas as pd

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

@st.cache_data(show_spinner=False)
def recommander(bac, moyenne, notes_t, interets_t, villes_t, budget, statut, top_n):
    notes_pl    = "[" + ", ".join(f"[{m}, {float(n):.1f}]" for m, n in notes_t) + "]"
    interets_pl = "[" + ", ".join(interets_t) + "]"
    villes_pl   = "[" + ", ".join(villes_t) + "]"
    query = (
        f"recommander_json({bac}, {moyenne:.2f}, {notes_pl}, {interets_pl}, "
        f"{villes_pl}, {budget}, {statut}, {top_n}), halt."
    )
    try:
        proc = subprocess.run(
            [SWIPL, "-q", "-s", EXPERT_PL_PATH, "-g", query],
            cwd=str(BASE_DIR), capture_output=True,
            text=True, encoding="utf-8", timeout=10
        )
        raw = proc.stdout.strip()
        s, e = raw.find("["), raw.rfind("]")
        if s != -1 and e >= s:
            return json.loads(raw[s:e+1])
        return []
    except FileNotFoundError:
        st.error(
            "SWI-Prolog est introuvable. "
            "Installez-le depuis [swi-prolog.org](https://www.swi-prolog.org/download/stable) "
            "et ajoutez-le au PATH."
        )
        return []
    except Exception as e:
        st.error(f"Erreur moteur Prolog : {e}")
        return []

def badge_html(cat):
    cls  = {"Sûr": "badge-sur", "Réaliste": "badge-real", "Ambitieux": "badge-ambi"}.get(cat, "badge-real")
    return f'<span class="badge {cls}">{cat}</span>'

def export_md(resultats, bac_nom, moyenne, interets, villes, budget, statut):
    lines = [
        "# Fiche d'orientation post-bac",
        f"**Bac :** {bac_nom}  |  **Moyenne :** {moyenne:.2f}/20  |  "
        f"**Budget :** {budget:,} DH  |  **Statut :** {statut}",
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
        if r.get("points_forts"):
            lines.append(f"- Points forts : {', '.join(r['points_forts'])}")
        if r.get("alertes"):
            lines.append(f"- À surveiller : {', '.join(r['alertes'])}")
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
    "khouribga": "Khouribga",
    "al_hoceima": "Al Hoceïma",
    "dakhla": "Dakhla",
}

MATIERES = {
    "maths": "Maths",
    "physique": "Physique",
    "chimie": "Chimie",
    "svt": "SVT",
    "technologie": "Sc. Ingénieur",
    "informatique": "Informatique",
    "economie": "Économie",
    "comptabilite": "Comptabilité",
    "francais": "Français",
    "anglais": "Anglais",
    "arabe": "Arabe",
    "philosophie": "Philo",
    "litterature": "Littérature",
    "histoire": "Histoire-Géo",
    "dessin": "Dessin & Arts",
    "creativite": "Créativité",
    "analyse": "Analyse mathématique",
    "langues": "Langues (moyenne)",
    "pedagogie": "Pédagogie",
    "logique": "Logique",
    "logistique": "Logistique",
    "sport": "Éducation physique",
}

# Matières principales par groupe de bac : liste de paires (code_matiere, defaut)
MATIERES_PAR_BAC = {
    ("sm", "spc", "svt"): [
        ("maths", 16.0), ("physique", 15.0), ("chimie", 15.0), ("svt", 14.0),
        ("informatique", 15.0), ("francais", 14.0), ("anglais", 15.0), ("philosophie", 13.0),
    ],
    ("ste", "stm"): [
        ("maths", 15.0), ("physique", 14.0), ("technologie", 16.0), ("informatique", 14.0),
        ("francais", 13.0), ("anglais", 14.0), ("philosophie", 12.0),
    ],
    ("eco", "tgc"): [
        ("economie", 15.5), ("comptabilite", 15.0), ("maths", 13.5), ("informatique", 14.0),
        ("francais", 14.0), ("anglais", 14.5), ("philosophie", 13.0),
    ],
    ("lettres", "humaines"): [
        ("francais", 14.0), ("arabe", 15.0), ("litterature", 14.5),
        ("histoire", 13.5), ("philosophie", 14.0), ("anglais", 15.0),
    ],
    ("arts_appliques",): [
        ("dessin", 16.0), ("creativite", 16.0), ("francais", 14.0),
        ("philosophie", 13.0), ("anglais", 14.0), ("maths", 12.0),
    ],
}

with st.sidebar:
    st.markdown("### Votre profil")
    st.caption("Les résultats se mettent à jour automatiquement.")

    bac = st.selectbox("Série du bac", list(BACS.keys()),
                       format_func=lambda k: BACS[k], key="bac_input")

    moyenne = st.slider("Moyenne générale (/20)", 10.0, 20.0, 15.5, 0.1, key="moy")

    st.markdown("**Notes par matière**")
    col1, col2 = st.columns(2)
    notes = {}

    primary_subjects = next(
        (items for group, items in MATIERES_PAR_BAC.items() if bac in group),
        MATIERES_PAR_BAC[("sm", "spc", "svt")],
    )
    mid = (len(primary_subjects) + 1) // 2
    for idx, (code, default_val) in enumerate(primary_subjects):
        target_col = col1 if idx < mid else col2
        with target_col:
            notes[code] = st.number_input(
                MATIERES[code], 0.0, 20.0, default_val, 0.5, key=f"n_pri_{code}"
            )

    primary_codes = {code for code, _ in primary_subjects}
    optional_codes = [code for code in MATIERES if code not in primary_codes]
    with st.expander("Autres matières (optionnel)", expanded=False):
        st.caption("Renseignez ces notes si elles concernent une filière spécifique (ENA, ISTA, ARM, etc.).")
        opt_c1, opt_c2 = st.columns(2)
        opt_mid = (len(optional_codes) + 1) // 2
        for idx, code in enumerate(optional_codes):
            target_col = opt_c1 if idx < opt_mid else opt_c2
            with target_col:
                val = st.number_input(
                    MATIERES[code],
                    min_value=0.0,
                    max_value=20.0,
                    value=None,
                    step=0.5,
                    placeholder="Optionnel",
                    key=f"n_opt_{code}",
                )
                if val is not None:
                    notes[code] = val

    st.markdown("**Centres d'intérêt**")
    defaults = {
        ("sm", "spc", "svt"):     ["genie_logiciel", "intelligence_artificielle"],
        ("ste", "stm"):           ["electronique", "mecanique"],
        ("eco", "tgc"):           ["finance", "marketing"],
        ("lettres", "humaines"):  ["droit_affaires", "communication"],
    }
    def_int = next((v for k, v in defaults.items() if bac in k), ["design", "architecture"])

    interets = st.multiselect(
        "Centres d'intérêt",
        list(INTERETS.keys()),
        default=def_int,
        format_func=lambda k: INTERETS[k],
        key=f"int_{bac}",
        label_visibility="collapsed",
    )

    st.markdown("**Villes acceptées**")
    villes = st.multiselect(
        "Villes acceptées",
        list(VILLES.keys()),
        default=["casablanca", "rabat"],
        format_func=lambda k: VILLES[k],
        key="villes",
        label_visibility="collapsed",
    )

    st.markdown("**Budget & statut**")
    c1, c2 = st.columns(2)
    with c1:
        budget = st.number_input(
            "Budget max (DH)",
            min_value=0,
            max_value=150000,
            value=1000,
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
    st.caption("1 000 DH inclut les frais d'inscription publics (ISTA/BTS ~800 DH/an). Mettez 0 DH pour 0 frais.")

    top_n = st.slider("Nombre de résultats", 3, 10, 5, key="top_n")

    if st.button("Recalculer", width="stretch"):
        st.cache_data.clear()
        st.rerun()


# ── Calcul ─────────────────────────────────────────────────────────────────────

notes_t   = tuple((m, float(notes[m])) for m in notes)
interets_t = tuple(interets)
villes_t   = tuple(villes)

resultats = recommander(bac, moyenne, notes_t, interets_t, villes_t, budget, statut, top_n)


# ── En-tête ────────────────────────────────────────────────────────────────────

st.markdown("## Orientation post-bac au Maroc")
st.caption(
    f"Bac **{BACS[bac]}** · moyenne **{moyenne:.2f}/20** · "
    f"budget **{budget:,} DH** · statut **{statut}**"
)
st.markdown('<hr class="thin">', unsafe_allow_html=True)


# ── Onglets ────────────────────────────────────────────────────────────────────

tab_res, tab_comment, tab_data = st.tabs(
    ["Recommandations", "Comment ça marche ?", "Toutes les formations"]
)


# ── Tab 1 : Recommandations ────────────────────────────────────────────────────

with tab_res:
    if not resultats:
        st.warning(
            "Aucune formation ne correspond à ces critères. "
            "Essayez d'élargir les villes, le budget, ou de baisser légèrement le filtre de statut."
        )
    else:
        col_titre, col_dl = st.columns([4, 1])
        with col_titre:
            st.markdown(f"**{len(resultats)} formation(s) recommandée(s)**")
        with col_dl:
            st.download_button(
                "Télécharger la fiche",
                data=export_md(resultats, BACS[bac], moyenne, interets, villes, budget, statut),
                file_name="orientation.md",
                mime="text/markdown",
                width="stretch",
            )

        for item in resultats:
            cat  = item.get("categorie", "Réaliste")
            diff = item.get("diff", 0.0)

            with st.container():
                left, right = st.columns([5, 1])

                with left:
                    st.markdown(
                        f"### {item['rang']}. {item['nom']} "
                        f"{badge_html(cat)}",
                        unsafe_allow_html=True,
                    )
                    frais_txt = "gratuit" if item["frais"] == 0 else f"{item['frais']:,} DH/an"
                    ville_lbl = VILLES.get(item["ville"], item["ville"].capitalize())
                    st.markdown(
                        f'<div class="meta-row">'
                        f"{ville_lbl} · "
                        f"{item['duree']} ans · "
                        f"{item['statut'].capitalize()} · "
                        f"{frais_txt}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

                with right:
                    st.markdown(
                        f'<div style="text-align:center">'
                        f'<div class="score-label">{item["score"]}</div>'
                        f'<div class="score-sub">/ 100</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )

                with st.expander("Détails", expanded=(item["rang"] <= 2)):
                    c1, c2 = st.columns(2)

                    with c1:
                        st.markdown("**Pourquoi cette formation ?**")
                        # Accès
                        if item["mode_selection"] == "ouvert":
                            st.write("Accès ouvert — aucun seuil éliminatoire.")
                        elif diff >= 0:
                            st.write(f"Moyenne au-dessus du seuil de {item['seuil']}/20 (+{diff:.2f} pt).")
                        else:
                            st.write(f"Moyenne légèrement en dessous du seuil ({diff:+.2f} pt).")
                        # Intérêts communs
                        if item.get("interets_communs"):
                            st.write("Débouchés en phase : " + ", ".join(item["interets_communs"]) + ".")
                        # Points forts
                        if item.get("points_forts"):
                            st.write("Bonnes notes en : " + ", ".join(item["points_forts"]) + " (≥ 14/20).")

                    with c2:
                        st.markdown("**Points de vigilance**")
                        if item.get("alertes"):
                            st.warning("Note faible en : " + ", ".join(item["alertes"]) + " (< 12/20).")
                        else:
                            st.write("Aucune matière clé en difficulté.")

                        if item["mode_selection"] == "concours":
                            st.write("Concours d'entrée éliminatoire.")

                        if villes and item["ville"] not in villes:
                            ville_lbl = VILLES.get(item["ville"], item["ville"].capitalize())
                            st.write(f"Hors de vos villes prioritaires ({ville_lbl}).")

                        if item.get("repli"):
                            st.caption(f"Repli conseillé : {item['repli']}")

                st.markdown('<hr class="thin">', unsafe_allow_html=True)


# ── Tab 2 : Comment ça marche ──────────────────────────────────────────────────

with tab_comment:
    st.markdown("""
Le moteur d'inférence est écrit en **Prolog pur** (SWI-Prolog). Il raisonne en quatre étapes :

1. **Éligibilité** — Seules les formations compatibles avec votre bac, votre budget et votre
   préférence public/privé sont retenues. Les filières très sélectives sont écartées si votre
   moyenne est inférieure de plus de 1,5 point au seuil indicatif.

2. **Score d'adéquation (sur 100)** — Quatre critères sont pondérés :
   - Correspondance entre vos centres d'intérêt et les débouchés de la filière (35 pts)
   - Marge par rapport au seuil et niveau dans les matières clés (40 pts)
   - Localisation dans vos villes préférées (15 pts)
   - Conformité avec votre préférence public / privé (10 pts)

3. **Catégorisation** —
   - **Sûr** : accès ouvert ou marge confortable (> 2,5 pts).
   - **Réaliste** : profil solide au-dessus du seuil.
   - **Ambitieux** : filière sélective à concours, ou seuil très proche de votre moyenne.

4. **Explication** — Pour chaque résultat, le système identifie vos points forts,
   signale les matières à risque et propose une alternative de repli.
""")


# ── Tab 3 : Toutes les formations ──────────────────────────────────────────────

with tab_data:
    csv_file = BASE_DIR / "formations.csv"
    if csv_file.exists():
        df = pd.read_csv(csv_file)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Formations", len(df))
        c2.metric("Villes", df["City"].nunique())
        c3.metric("Publiques", (df["Status"].str.lower() == "public").sum())
        c4.metric("Privées",   (df["Status"].str.lower() == "prive").sum())

        f1, f2 = st.columns(2)
        with f1:
            vf = st.multiselect("Ville", sorted(df["City"].unique()), key="f_ville")
        with f2:
            tf = st.multiselect("Type",  sorted(df["Type"].unique()),  key="f_type")

        df_view = df.copy()
        if vf: df_view = df_view[df_view["City"].isin(vf)]
        if tf: df_view = df_view[df_view["Type"].isin(tf)]

        st.dataframe(df_view, width="stretch", height=440)
        st.caption(f"{len(df_view)} formation(s) affichée(s) sur {len(df)}.")
    else:
        st.error("Fichier formations.csv introuvable.")
