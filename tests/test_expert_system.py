"""
Tests automatisés pour le Système Expert d'Orientation Post-Bac au Maroc.
Valide l'intégrité de la base de données, la génération de la base Prolog,
et le bon fonctionnement du moteur d'inférence.
"""

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

BASE_DIR = Path(__file__).parent.parent.resolve()
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
CSV_PATH = BASE_DIR / "formations.csv"
KB_PL_PATH = BASE_DIR / "knowledge_base.pl"
EXPERT_PL_PATH = BASE_DIR / "expert_system.pl"

def find_swipl():
    candidate = shutil.which("swipl")
    if candidate:
        return candidate
    common_paths = [
        r"C:\Program Files\swipl\bin\swipl.exe",
        r"C:\Program Files (x86)\swipl\bin\swipl.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\swipl\bin\swipl.exe"),
    ]
    for p in common_paths:
        if Path(p).exists():
            return p
    return "swipl"

SWIPL_PATH = find_swipl()


class TestDataIntegrity:
    """Vérification de la base de données source (formations.csv)"""

    def test_csv_exists_and_not_empty(self):
        assert CSV_PATH.exists(), "Le fichier formations.csv est introuvable."
        df = pd.read_csv(CSV_PATH)
        assert len(df) >= 100, f"Attendu au moins 100 formations, trouvé : {len(df)}"

    def test_required_columns_present(self):
        required_cols = [
            "ID", "Name", "Type", "City", "AcceptedBacs", "Threshold",
            "KeySubjects", "SelectionMode", "Duration", "Debouches", "Status", "AnnualFees"
        ]
        df = pd.read_csv(CSV_PATH)
        for col in required_cols:
            assert col in df.columns, f"Colonne manquante : {col}"

    def test_no_null_values(self):
        df = pd.read_csv(CSV_PATH)
        null_counts = df.isnull().sum()
        assert null_counts.sum() == 0, f"Valeurs nulles détectées :\n{null_counts[null_counts > 0]}"

    def test_thresholds_valid_range(self):
        df = pd.read_csv(CSV_PATH)
        assert (df["Threshold"] >= 10.0).all(), "Certains seuils sont inférieurs à 10.0"
        assert (df["Threshold"] <= 20.0).all(), "Certains seuils sont supérieurs à 20.0"

    def test_durations_valid(self):
        df = pd.read_csv(CSV_PATH)
        assert (df["Duration"] >= 2).all(), "Durée minimale attendue >= 2 ans"
        assert (df["Duration"] <= 7).all(), "Durée maximale attendue <= 7 ans"

    def test_statuses_valid(self):
        df = pd.read_csv(CSV_PATH)
        valid_statuses = {"public", "prive"}
        unique_statuses = set(df["Status"].str.strip().str.lower().unique())
        assert unique_statuses.issubset(valid_statuses), f"Statuts invalides : {unique_statuses - valid_statuses}"


class TestKnowledgeBaseGeneration:
    """Validation du script de build de la base de faits Prolog"""

    def test_build_kb_execution(self):
        from build_kb import generate_knowledge_base
        generate_knowledge_base()
        assert KB_PL_PATH.exists(), "knowledge_base.pl n'a pas été généré."
        
        with open(KB_PL_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Vérifie qu'il y a 100 faits formation/12
        occurrences = content.count("formation(")
        assert occurrences >= 100, f"Moins de 100 faits formation/12 trouvés ({occurrences})"


class TestPrologInferenceEngine:
    """Validation du moteur d'inférence SWI-Prolog"""

    @pytest.fixture(autouse=True)
    def check_swipl(self):
        result = shutil.which(SWIPL_PATH)
        if not result and not Path(SWIPL_PATH).exists():
            pytest.skip("SWI-Prolog n'est pas installé ou accessible dans le PATH.")

    def test_prolog_syntax(self):
        """Vérifie que expert_system.pl se charge sans erreur de syntaxe."""
        cmd = [SWIPL_PATH, "-q", "-s", str(EXPERT_PL_PATH), "-g", "halt."]
        proc = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, encoding="utf-8")
        assert proc.returncode == 0, f"Erreur de syntaxe Prolog :\n{proc.stderr}"

    def test_recommander_json_structure(self):
        """Vérifie que la requête JSON renvoie des données bien formées avec toutes les clés."""
        query = (
            "recommander_json(sm, 16.5, [[maths, 17], [physique, 16]], "
            "[genie_logiciel, intelligence_artificielle], [casablanca, rabat], 0, public, 3), halt."
        )
        cmd = [SWIPL_PATH, "-q", "-s", str(EXPERT_PL_PATH), "-g", query]
        proc = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, encoding="utf-8")
        assert proc.returncode == 0, f"Erreur d'exécution Prolog : {proc.stderr}"

        output = proc.stdout.strip()
        start = output.find("[")
        end = output.rfind("]")
        assert start != -1 and end != -1, f"Pas de JSON valide dans la sortie :\n{output}"

        data = json.loads(output[start:end+1])
        assert len(data) > 0, "Aucune recommandation renvoyée pour un profil SM 16.5"
        
        expected_keys = {
            "rang", "id", "nom", "score", "categorie", "ville", "type",
            "duree", "statut", "frais", "seuil", "diff", "mode_selection",
            "interets_communs", "points_forts", "alertes", "repli"
        }
        for item in data:
            assert expected_keys.issubset(item.keys()), f"Clés manquantes dans l'élément : {expected_keys - item.keys()}"
            assert item["categorie"] in ["Sûr", "Réaliste", "Ambitieux"]
            assert 0 <= item["score"] <= 100

    def test_budget_zero_only_returns_public(self):
        """Vérifie qu'un budget de 0 DH n'inclut aucune formation payante privée."""
        query = (
            "recommander_json(spc, 15.0, [[maths, 14], [physique, 15]], "
            "[genie_civil], [casablanca], 0, public, 5), halt."
        )
        cmd = [SWIPL_PATH, "-q", "-s", str(EXPERT_PL_PATH), "-g", query]
        proc = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, encoding="utf-8")
        assert proc.returncode == 0

        output = proc.stdout.strip()
        start = output.find("[")
        end = output.rfind("]")
        data = json.loads(output[start:end+1])

        for item in data:
            assert item["statut"] == "public", f"Formation non publique avec budget 0 : {item['nom']}"
            assert item["frais"] == 0, f"Frais > 0 avec budget 0 : {item['frais']} pour {item['nom']}"

    def test_bac_lettres_filtering(self):
        """Vérifie qu'un élève de Bac Lettres n'a pas accès à des écoles d'ingénieurs exclusives aux séries scientifiques."""
        query = (
            "recommander_json(lettres, 14.5, [[francais, 16], [arabe, 15], [litterature, 15]], "
            "[droit_affaires, communication], [rabat, casablanca], 0, public, 5), halt."
        )
        cmd = [SWIPL_PATH, "-q", "-s", str(EXPERT_PL_PATH), "-g", query]
        proc = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, encoding="utf-8")
        assert proc.returncode == 0

        output = proc.stdout.strip()
        start = output.find("[")
        end = output.rfind("]")
        data = json.loads(output[start:end+1])

        for item in data:
            assert item["type"] not in ["ecole_ingenieur", "prepa", "medecine"], (
                f"Formation scientifique/médicale incompatible recommandée pour Bac Lettres : {item['nom']}"
            )


def _extract_app_constants():
    """Lit INTERETS, VILLES et MATIERES depuis app.py sans exécuter Streamlit."""
    tree = ast.parse((BASE_DIR / "app.py").read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in {"INTERETS", "VILLES", "MATIERES", "MATIERES_PAR_BAC"}:
                found[name] = ast.literal_eval(node.value)
    return found


class TestPhase1AlignmentAndSynonyms:
    """Validation de la Phase 1 : vocabulaire UI/KB, synonymes, villes, matières et budget."""

    @pytest.fixture(autouse=True)
    def check_swipl(self):
        result = shutil.which(SWIPL_PATH)
        if not result and not Path(SWIPL_PATH).exists():
            pytest.skip("SWI-Prolog n'est pas installé ou accessible dans le PATH.")

    def _run_prolog(self, goal: str) -> str:
        cmd = [SWIPL_PATH, "-q", "-s", str(EXPERT_PL_PATH), "-g", goal]
        proc = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, encoding="utf-8")
        assert proc.returncode == 0, f"Erreur Prolog : {proc.stderr}"
        return proc.stdout.strip()

    def test_cities_and_subjects_match_csv(self):
        """Vérifie que toutes les villes et matières clés du CSV existent dans app.py."""
        df = pd.read_csv(CSV_PATH)
        consts = _extract_app_constants()

        csv_cities = {c.strip() for c in df["City"]}
        assert set(consts["VILLES"].keys()) == csv_cities

        csv_subjects = {s.strip() for row in df["KeySubjects"] for s in row.split(";")}
        assert set(consts["MATIERES"].keys()) == csv_subjects

        # Chaque série de Bac dans MATIERES_PAR_BAC utilise uniquement des matières connues
        for items in consts["MATIERES_PAR_BAC"].values():
            for code, _ in items:
                assert code in consts["MATIERES"]

    def test_all_ui_interests_match_and_cover_csv_debouches(self):
        """Vérifie que chaque intérêt UI correspond à ≥1 débouché et que tout le CSV est couvert."""
        df = pd.read_csv(CSV_PATH)
        consts = _extract_app_constants()
        ui_interests = list(consts["INTERETS"].keys())
        csv_debouches = sorted({d.strip() for row in df["Debouches"] for d in row.split(";")})

        ui_pl = "[" + ", ".join(ui_interests) + "]"
        deb_pl = "[" + ", ".join(csv_debouches) + "]"
        goal = (
            f"forall(member(I, {ui_pl}), once((member(D, {deb_pl}), correspond_interet(I, D)))), "
            f"findall(D, (member(D, {deb_pl}), \\+ (member(I, {ui_pl}), correspond_interet(I, D))), NonCouverts), "
            "json_write_dict(current_output, NonCouverts), halt."
        )
        raw = self._run_prolog(goal)
        uncovered = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        assert uncovered == [], f"Débouchés non couverts par app.INTERETS : {uncovered}"

    def test_synonym_matching_and_no_double_counting(self):
        """Vérifie les synonymes, la rétrocompatibilité directe et l'absence de double comptage."""
        goal = (
            "compter_interets_satisfaits([genie_logiciel], [developpement_web, administration_reseaux, base_de_donnees], N1), "
            "compter_interets_satisfaits([genie_logiciel, genie_logiciel], [developpement_web, administration_reseaux, base_de_donnees], N2), "
            "interets_correspondants([genie_logiciel], [developpement_web, administration_reseaux, base_de_donnees], C1), "
            "interets_correspondants([droit_affaires], [avocat, juriste_entreprise, diplomatie], C2), "
            "interets_correspondants([design], [design_graphique, design_produit], C3), "
            "interets_correspondants([implantologie], [chirurgie_dentaire, implantologie], C4), "
            "json_write_dict(current_output, _{n1: N1, n2: N2, c1: C1, c2: C2, c3: C3, c4: C4}), halt."
        )
        raw = self._run_prolog(goal)
        res = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])

        assert res["n1"] == 1
        assert res["n2"] == 1
        assert res["c1"] == ["developpement_web", "base_de_donnees"]
        assert res["c2"] == ["avocat", "juriste_entreprise"]
        assert res["c3"] == ["design_graphique", "design_produit"]
        assert res["c4"] == ["implantologie"]

    def test_budget_1000_includes_public_ista_bts(self):
        """Vérifie qu'un budget de 1000 DH inclut les formations publiques ISTA/BTS à 800 DH."""
        goal = (
            "recommander_json(sm, 12.5, [[maths, 13], [informatique, 14]], "
            "[genie_logiciel], [casablanca, mohammedia], 1000, public, 10), halt."
        )
        raw = self._run_prolog(goal)
        data = json.loads(raw[raw.find("["):raw.rfind("]") + 1])

        fees_800 = [item for item in data if item["frais"] == 800 and item["statut"] == "public"]
        assert len(fees_800) > 0, "Les formations publiques ISTA/BTS (800 DH) devraient être incluses à 1000 DH."

    def test_streamlit_ui_defaults_and_budget_zero(self):
        """Vérifie le défaut budget=1000 DH dans l'IHM et la possibilité de revenir à 0 DH."""
        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=15).run()
        assert not at.exception
        assert at.number_input(key="budget").value == 1000
        assert at.selectbox(key="statut").value == "public"

        # Vérifie que l'utilisateur peut toujours basculer sur 0 DH
        at.number_input(key="budget").set_value(0).run()
        assert not at.exception
        assert at.number_input(key="budget").value == 0


class TestPhase2ACorrectness:
    """Validation de la Phase 2A : éligibilité, repli non circulaire, matières manquantes et scoring 40/25/20/15."""

    @pytest.fixture(autouse=True)
    def check_swipl(self):
        result = shutil.which(SWIPL_PATH)
        if not result and not Path(SWIPL_PATH).exists():
            pytest.skip("SWI-Prolog n'est pas installé ou accessible dans le PATH.")

    def _run_prolog(self, goal: str) -> str:
        cmd = [SWIPL_PATH, "-q", "-s", str(EXPERT_PL_PATH), "-g", goal]
        proc = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, encoding="utf-8")
        assert proc.returncode == 0, f"Erreur Prolog : {proc.stderr}"
        return proc.stdout.strip()

    def test_non_circular_fallbacks_for_all_100_formations(self):
        """Vérifie qu'aucune des 100 formations ne se recommande elle-même en repli."""
        goal = (
            "findall(_{id: Id, nom: Nom, type: Type, repli: R}, "
            "(formation(Id, Nom, Type, _, _, _, _, _, _, _, _, _), suggerer_repli_contextuel(Id, sm, R)), L), "
            "json_write_dict(current_output, L), halt."
        )
        raw = self._run_prolog(goal)
        items = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        assert len(items) == 100

        forbidden_self_tokens = {
            "design": ["ensad"],
            "droit": ["fsjes"],
            "economie": ["fsjes"],
            "lettres_sciences_humaines": ["flsh"],
            "formation_professionnelle": ["ista", "ofppt"],
            "universite_sciences": ["faculté des sciences ("],
            "science_technique": ["fst"],
            "technique": ["est ", "bts"],
            "arts_plastiques": ["inba", "génie civil en fst"],
        }
        for item in items:
            rep = item["repli"].lower()
            for token in forbidden_self_tokens.get(item["type"], []):
                assert token not in rep, (
                    f"Repli circulaire pour {item['nom']} ({item['type']}): {item['repli']}"
                )

    def test_eligibility_and_category_thresholds_aligned(self):
        """Vérifie la cohérence de la fenêtre [-1.5, -0.5[ entre éligibilité et catégorisation."""
        goal = (
            "classer_formation(30, 15.2, CatReach), "   # FMP Casa Seuil=16.5, Diff=-1.3
            "classer_formation(30, 14.9, CatOut), "     # Diff=-1.6 -> Hors portée
            "(est_eligible_profil(30, spc, 15.2, 1000, public) -> EligReach=true ; EligReach=false), "
            "(est_eligible_profil(30, spc, 14.9, 1000, public) -> EligOut=true ; EligOut=false), "
            "classer_formation(1, 16.5, CatReal), "     # ENSA Marrakech Seuil=14.5, Diff=+2.0 -> Réaliste
            "classer_formation(1, 17.5, CatSur), "      # Diff=+3.0 -> Sûr
            "classer_formation(89, 10.5, CatOuvert), "  # FS Semlalia ouvert -> Sûr
            "json_write_dict(current_output, _{cat_reach: CatReach, cat_out: CatOut, "
            "elig_reach: EligReach, elig_out: EligOut, cat_real: CatReal, cat_sur: CatSur, cat_ouvert: CatOuvert}), halt."
        )
        raw = self._run_prolog(goal)
        res = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])

        assert res["elig_reach"] is True
        assert res["cat_reach"] == "Ambitieux"
        assert res["elig_out"] is False
        assert res["cat_out"] == "Hors portée"
        assert res["cat_real"] == "Réaliste"
        assert res["cat_sur"] == "Sûr"
        assert res["cat_ouvert"] == "Sûr"

    def test_missing_subjects_never_inflate_unrelated_formations(self):
        """Vérifie qu'un profil SM faible intéressé par l'info ne place pas FLSH/FSJES avant FS SMI."""
        goal = (
            "recommander_json(sm, 10.5, [[maths, 10], [physique, 10], [chimie, 10]], "
            "[genie_logiciel], [casablanca, rabat], 1000, public, 5), halt."
        )
        raw = self._run_prolog(goal)
        recs = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        noms = [r["nom"] for r in recs]
        assert "FS Semlalia (SMI Info)" in noms
        assert all(not n.startswith("FLSH") and not n.startswith("FSJES") for n in noms)

        # Vérifie aussi que missing all subjects donne un score matières <= 9.0 (sous la base neutre 10.0)
        goal_mat = (
            "calculer_score_matieres(88, 16.0, [[maths, 16], [physique, 16]], SUnverified), "
            "calculer_score_matieres(1, 16.0, [[maths, 12], [physique, 12]], SNeutral), "
            "calculer_score_matieres(55, 14.0, [[svt, 15], [francais, 15], [anglais, 15]], SLangInferred), "
            "json_write_dict(current_output, _{unverified: SUnverified, neutral: SNeutral, lang_inferred: SLangInferred}), halt."
        )
        raw_mat = self._run_prolog(goal_mat)
        mat = json.loads(raw_mat[raw_mat.find("{"):raw_mat.rfind("}") + 1])
        assert mat["unverified"] <= 9.0
        assert mat["unverified"] < mat["neutral"]
        assert mat["neutral"] == 10.0
        assert mat["lang_inferred"] == 17.5

    def test_city_order_invariance_and_scoring_bounds(self):
        """Vérifie l'équité des villes acceptées et les bornes 40/25/20/15 = 100."""
        q_a = (
            "recommander_json(sm, 16.5, [[maths, 17], [physique, 16], [informatique, 17]], "
            "[intelligence_artificielle, genie_logiciel], [casablanca, rabat], 1000, public, 8), halt."
        )
        q_b = (
            "recommander_json(sm, 16.5, [[maths, 17], [physique, 16], [informatique, 17]], "
            "[intelligence_artificielle, genie_logiciel], [rabat, casablanca], 1000, public, 8), halt."
        )
        raw_a = self._run_prolog(q_a)
        raw_b = self._run_prolog(q_b)
        recs_a = json.loads(raw_a[raw_a.find("["):raw_a.rfind("]") + 1])
        recs_b = json.loads(raw_b[raw_b.find("["):raw_b.rfind("]") + 1])
        assert [(r["id"], r["score"]) for r in recs_a] == [(r["id"], r["score"]) for r in recs_b]

        # Vérifie que les composantes du score bornent exactement à 40 + 25 + 20 + 15 = 100
        goal_bounds = (
            "calculer_score_interets([genie_logiciel, intelligence_artificielle, cybersecurite], "
            "[genie_logiciel, intelligence_artificielle, cybersecurite], SI), "
            "calculer_score_seuil(concours, 20.0, 16.0, SS), "
            "calculer_score_matieres(1, 20.0, [[maths, 20], [physique, 20]], SM), "
            "calculer_score_ville([marrakech, rabat], marrakech, SV), "
            "calculer_score_ville([marrakech, rabat], rabat, SV2), "
            "calculer_score_ville([], agadir, SVEmpty), "
            "json_write_dict(current_output, _{si: SI, ss: SS, sm: SM, sv: SV, sv2: SV2, sv_empty: SVEmpty}), halt."
        )
        raw_bounds = self._run_prolog(goal_bounds)
        b = json.loads(raw_bounds[raw_bounds.find("{"):raw_bounds.rfind("}") + 1])
        assert b["si"] == 40.0
        assert b["ss"] <= 25.0
        assert b["sm"] == 20.0
        assert b["sv"] == 15.0 and b["sv2"] == 15.0
        assert b["sv_empty"] == 10.0
        assert b["si"] + 25.0 + b["sm"] + b["sv"] == 100.0

    def test_backward_compatibility_legacy_predicates(self):
        """Vérifie que les prédicats de compatibilité restent fonctionnels."""
        goal = (
            "est_eligible(1, sm, 0), "
            "moyenne_matieres_cles(1, [[maths, 16], [physique, 14]], MC), "
            "calculer_adequation(1, 16.5, [genie_logiciel], Adeq), "
            "suggerer_repli(ecole_ingenieur, Rep), "
            "MC =:= 15.0, Adeq > 0, atom(Rep), halt."
        )
        self._run_prolog(goal)


class TestPhase2BExplainability:
    """Validation de la Phase 2B : score_details (40/25/20/15), trace des règles et diagnostic d'inéligibilité."""

    @pytest.fixture(autouse=True)
    def check_swipl(self):
        result = shutil.which(SWIPL_PATH)
        if not result and not Path(SWIPL_PATH).exists():
            pytest.skip("SWI-Prolog n'est pas installé ou accessible dans le PATH.")

    def _run_prolog(self, goal: str) -> str:
        cmd = [SWIPL_PATH, "-q", "-s", str(EXPERT_PL_PATH), "-g", goal]
        proc = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, encoding="utf-8")
        assert proc.returncode == 0, f"Erreur Prolog : {proc.stderr}"
        return proc.stdout.strip()

    def test_score_details_sum_and_bounds(self):
        """Vérifie la structure XAI, les bornes 40/25/20/15 et la cohérence somme = score."""
        queries = [
            "recommander_json(sm, 17.5, [[maths, 18], [physique, 17], [chimie, 16], [informatique, 17]], [genie_logiciel, intelligence_artificielle], [casablanca, rabat], 1000, public, 5), halt.",
            "recommander_json(lettres, 14.5, [[francais, 16], [arabe, 15], [litterature, 15]], [droit_affaires, communication], [rabat, casablanca], 1000, public, 5), halt.",
            "recommander_json(eco, 12.5, [[economie, 11], [comptabilite, 11], [maths, 11]], [finance, marketing], [casablanca], 1000, public, 5), halt.",
        ]
        for q in queries:
            raw = self._run_prolog(q)
            recs = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
            assert len(recs) > 0
            for item in recs:
                details = item["score_details"]
                assert set(details.keys()) == {"interets", "academique_seuil", "matieres_cles", "ville"}
                assert details["interets"]["max"] == 40
                assert details["academique_seuil"]["max"] == 25
                assert details["matieres_cles"]["max"] == 20
                assert details["ville"]["max"] == 15
                assert details["interets"]["max"] + details["academique_seuil"]["max"] + details["matieres_cles"]["max"] + details["ville"]["max"] == 100

                s_int = details["interets"]["score"]
                s_seuil = details["academique_seuil"]["score"]
                s_mat = details["matieres_cles"]["score"]
                s_ville = details["ville"]["score"]
                assert 0 <= s_int <= 40
                assert 0 <= s_seuil <= 25
                assert 0 <= s_mat <= 20
                assert 0 <= s_ville <= 15
                assert 0 <= item["score"] <= 100
                # Tolérance d'arrondi de 0.2 pt entre somme des sous-scores arrondis et total arrondi
                assert abs((s_int + s_seuil + s_mat + s_ville) - item["score"]) <= 0.2

                regles = item["regles_appliquees"]
                assert isinstance(regles, list) and len(regles) == 6

    def test_diagnostiquer_ineligibilite_all_criteria(self):
        """Vérifie le diagnostic explicatif pour des exclusions simples, multiples, et cas éligibles."""
        # 1. Eligible : ENSA Marrakech (id 1) pour SM 16.5 budget 1000 public
        raw_ok = self._run_prolog("diagnostiquer_json(1, sm, 16.5, 1000, public), halt.")
        d_ok = json.loads(raw_ok[raw_ok.find("{"):raw_ok.rfind("}") + 1])
        assert d_ok["eligible"] is True
        assert d_ok["raisons"] == []

        # 2. Exclusion multiple : UM6P Benguerir (id 50, sm/spc, seuil 15.5, prive, 95000 DH)
        # pour Bac lettres, moyenne 12.0, budget 1000, statut public -> 4 raisons !
        raw_multi = self._run_prolog("diagnostiquer_json(50, lettres, 12.0, 1000, public), halt.")
        d_multi = json.loads(raw_multi[raw_multi.find("{"):raw_multi.rfind("}") + 1])
        assert d_multi["eligible"] is False
        criteres = {r["critere"] for r in d_multi["raisons"]}
        assert criteres == {"bac", "budget", "statut", "seuil"}

        # 3. Exclusion seuil seul : FMP Casablanca (id 30, spc, seuil 16.5) avec 14.5 (-2.0 < -1.5)
        raw_seuil = self._run_prolog("diagnostiquer_json(30, spc, 14.5, 1000, public), halt.")
        d_seuil = json.loads(raw_seuil[raw_seuil.find("{"):raw_seuil.rfind("}") + 1])
        assert d_seuil["eligible"] is False
        assert [r["critere"] for r in d_seuil["raisons"]] == ["seuil"]
        assert d_seuil["raisons"][0]["ecart"] == 2.0

        # 4. ID inconnu géré proprement
        raw_unk = self._run_prolog("diagnostiquer_json(999, sm, 16.0, 1000, public), halt.")
        d_unk = json.loads(raw_unk[raw_unk.find("{"):raw_unk.rfind("}") + 1])
        assert d_unk["eligible"] is False
        assert d_unk["raisons"][0]["critere"] == "id_inconnu"

    def test_cli_expliquer_detail_shows_breakdown(self):
        """Vérifie que l'explication console affiche la décomposition 40/25/20/15."""
        out = self._run_prolog(
            "expliquer_detail(1, sm, 16.5, [[maths, 17], [physique, 16]], [genie_logiciel], [casablanca, rabat]), halt."
        )
        assert "/100" in out
        assert "/40" in out and "/25" in out and "/20" in out and "/15" in out
        assert "ENSA Marrakech" in out
