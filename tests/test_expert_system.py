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
            "recommander_json(sm, 16.5, [[maths, 17], [physique_chimie, 16]], "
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
            "recommander_json(spc, 15.0, [[maths, 14], [physique_chimie, 15]], "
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
            "recommander_json(lettres, 14.5, [[francais, 16], [arabe, 15], [philosophie, 15]], "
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
            if name in {
                "BACS", "INTERETS", "VILLES", "MATIERES",
                "MATIERES_PAR_BAC", "MATIERES_COMPLEMENTAIRES_PAR_BAC",
            }:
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
        assert csv_subjects.issubset(consts["MATIERES"].keys())
        outdated = {
            "physique", "chimie", "informatique", "analyse", "litterature",
            "logique", "logistique", "pedagogie", "creativite", "langues",
            "technologie", "dessin",
        }
        assert csv_subjects.isdisjoint(outdated)
        assert set(consts["MATIERES"].keys()).isdisjoint(outdated)

        # Chaque série de Bac dans MATIERES_PAR_BAC et MATIERES_COMPLEMENTAIRES_PAR_BAC utilise uniquement des matières connues
        for items in consts["MATIERES_PAR_BAC"].values():
            for code, _ in items:
                assert code in consts["MATIERES"]
        for codes in consts["MATIERES_COMPLEMENTAIRES_PAR_BAC"].values():
            for code in codes:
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
            "recommander_json(sm, 12.5, [[maths, 13], [physique_chimie, 14]], "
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
        """Vérifie qu'un profil SM faible intéressé par l'info ne place pas FLSH/FSJES avant FSSM SMI."""
        # 1. Avec filtre multi-villes strict [casablanca, rabat, marrakech], FSSM SMI reste #1
        # devant toute faculté FLSH/FSJES (qui ne comble que la suite d'un petit pool de 3 villes).
        goal_local = (
            "recommander_json(sm, 10.5, [[maths, 10], [physique_chimie, 10]], "
            "[genie_logiciel], [casablanca, rabat, marrakech], 1000, public, 5), halt."
        )
        raw_local = self._run_prolog(goal_local)
        recs_local = json.loads(raw_local[raw_local.find("["):raw_local.rfind("]") + 1])
        assert "FSSM — SMI Info" in recs_local[0]["nom"]
        flsh_fsjes = [r for r in recs_local if "(FLSH" in r["nom"] or "(FSJES" in r["nom"]]
        assert all(r["rang"] > recs_local[0]["rang"] and r["score"] < recs_local[0]["score"] for r in flsh_fsjes)

        # 2. Sans contrainte géographique ([]), aucune FLSH/FSJES n'entre dans le Top 5 national.
        goal_nat = (
            "recommander_json(sm, 10.5, [[maths, 10], [physique_chimie, 10]], "
            "[genie_logiciel], [], 1000, public, 5), halt."
        )
        raw = self._run_prolog(goal_nat)
        recs = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        noms = [r["nom"] for r in recs]
        assert any("FSSM — SMI Info" in n for n in noms)
        assert all("(FLSH" not in n and "(FSJES" not in n for n in noms)

        # Vérifie aussi que missing all subjects donne un score matières <= 9.0 (sans équivalence implicite)
        goal_mat = (
            "calculer_score_matieres(88, 16.0, [[maths, 16], [physique_chimie, 16]], SUnverified), "
            "calculer_score_matieres(1, 16.0, [[maths, 12], [physique_chimie, 12]], SNeutral), "
            "calculer_score_matieres(55, 14.0, [[svt, 15], [francais, 15]], SExact), "
            "json_write_dict(current_output, _{unverified: SUnverified, neutral: SNeutral, exact: SExact}), halt."
        )
        raw_mat = self._run_prolog(goal_mat)
        mat = json.loads(raw_mat[raw_mat.find("{"):raw_mat.rfind("}") + 1])
        assert mat["unverified"] <= 9.0
        assert mat["unverified"] < mat["neutral"]
        assert mat["neutral"] == 10.0
        assert mat["exact"] == 17.5

    def test_city_order_invariance_and_scoring_bounds(self):
        """Vérifie l'équité des villes acceptées et les bornes 40/25/20/15 = 100."""
        q_a = (
            "recommander_json(sm, 16.5, [[maths, 17], [physique_chimie, 16]], "
            "[intelligence_artificielle, genie_logiciel], [casablanca, rabat], 1000, public, 8), halt."
        )
        q_b = (
            "recommander_json(sm, 16.5, [[maths, 17], [physique_chimie, 16]], "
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
            "calculer_score_matieres(1, 20.0, [[maths, 20], [physique_chimie, 20]], SM), "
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
            "moyenne_matieres_cles(1, [[maths, 16], [physique_chimie, 14]], MC), "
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
            "recommander_json(sm, 17.5, [[maths, 18], [physique_chimie, 17], [svt, 16]], [genie_logiciel, intelligence_artificielle], [casablanca, rabat], 1000, public, 5), halt.",
            "recommander_json(lettres, 14.5, [[francais, 16], [arabe, 15], [philosophie, 15]], [droit_affaires, communication], [rabat, casablanca], 1000, public, 5), halt.",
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
            "expliquer_detail(1, sm, 16.5, [[maths, 17], [physique_chimie, 16]], [genie_logiciel], [casablanca, rabat]), halt."
        )
        assert "/100" in out
        assert "/40" in out and "/25" in out and "/20" in out and "/15" in out
        assert "ENSA Marrakech" in out


class TestPhase3StreamlitXAI:
    """Validation Phase 3 : 3 onglets, XAI, portefeuille équilibré, diagnostic et profil sans presets."""

    @pytest.fixture(autouse=True)
    def check_swipl(self):
        result = shutil.which(SWIPL_PATH)
        if not result and not Path(SWIPL_PATH).exists():
            pytest.skip("SWI-Prolog n'est pas installé ou accessible dans le PATH.")

    def test_no_demo_presets_section_and_clean_bac_switching(self):
        """Vérifie l'absence totale de la section Profil de démonstration et la fluidité de saisie du profil."""
        consts = _extract_app_constants()
        assert "DEMO_PRESETS" not in consts

        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception

        all_select_keys = {sb.key for sb in at.selectbox}
        all_select_labels = {sb.label for sb in at.selectbox}
        all_button_labels = {btn.label for btn in at.button}
        assert "preset_select" not in all_select_keys
        assert "Profil de démonstration" not in all_select_labels
        assert "reset_profile_btn" not in {btn.key for btn in at.button}
        assert "Réinitialiser le profil" not in all_button_labels

        # Les saisies normales du profil fonctionnent sans erreur en changeant de série de Bac
        for bac_code in ("spc", "eco", "lettres", "arts_appliques", "sm"):
            at.selectbox(key="bac_input").select(bac_code).run()
            assert not at.exception, f"Exception lors du passage au bac {bac_code}: {at.exception}"
            assert at.selectbox(key="bac_input").value == bac_code

        at.slider(key="moy").set_value(16.0).run()
        at.number_input(key="n_pri_maths").set_value(17.5).run()
        assert not at.exception
        assert at.slider(key="moy").value == 16.0
        assert at.number_input(key="n_pri_maths").value == 17.5

    def test_three_tabs_and_xai_display(self):
        """Vérifie la structure à 3 onglets et l'affichage XAI (40/25/20/15, règles, métriques)."""
        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception
        assert [t.label for t in at.tabs] == [
            "Recommandations", "Comment ça marche ?", "Toutes les formations"
        ]
        # Tab 3 conserve les 4 métriques globales du jeu de données
        assert len(at.metric) == 4
        markdown_text = "\n".join(m.value for m in at.markdown)
        assert "Décomposition du score (40 / 25 / 20 / 15)" in markdown_text
        assert "Règles symboliques activées (Prolog)" in markdown_text

    def test_presentation_mode_switching_and_missing_subject_notice(self):
        """Vérifie le basculement classement <-> portefeuille équilibré et l'alerte matières manquantes."""
        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception

        for bac_code in ("sm", "eco", "spc"):
            at.selectbox(key="bac_input").select(bac_code).run()
            assert not at.exception
            at.segmented_control(key="mode_affichage").set_value("equilibre").run()
            assert not at.exception
            at.segmented_control(key="mode_affichage").set_value("classement").run()
            assert not at.exception

        # Profil Économie à 12.5/20 : les matières optionnelles/hors-série non renseignées déclenchent l'avis XAI
        at.selectbox(key="bac_input").select("eco").run()
        at.slider(key="moy").set_value(12.5).run()
        at.segmented_control(key="mode_affichage").set_value("equilibre").run()
        assert not at.exception
        all_info_caption = "\n".join(
            [i.value for i in at.info] + [c.value for c in at.caption]
        )
        assert "non renseignée" in all_info_caption

    def test_diagnostic_panel_excluded_and_eligible_formations(self):
        """Vérifie le diagnostic « Pourquoi pas cette formation ? » pour un cas exclu, hors Top N et affiché."""
        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception

        # ID 50 = UM6P Benguerir (privé 95 000 DH, Benguérir) : exclu (ville, budget, statut)
        at.selectbox(key="diag_formation_id").select(50).run()
        assert not at.exception
        assert any("exclue" in e.value for e in at.error)

        # ID 1 = ENSA Marrakech : exclu car hors des villes sélectionnées [casablanca, rabat]
        at.selectbox(key="diag_formation_id").select(1).run()
        assert not at.exception
        assert any("exclue" in e.value for e in at.error)
        assert any("hors des villes sélectionnées" in w.value for w in at.markdown)

        # ID 92 = ISTA Sidi Maarouf Casablanca : éligible et présent dans le Top 5 par défaut
        at.selectbox(key="diag_formation_id").select(92).run()
        assert not at.exception
        assert any("éligible" in s.value and "rang global" in s.value for s in at.success)

        # ID 84 = FSJES Casablanca (Eco Gestion) : éligible mais classé au-delà du Top 5
        at.selectbox(key="diag_formation_id").select(84).run()
        assert not at.exception
        assert any("hors Top 5" in i.value and "rang global" in i.value for i in at.info)


class TestPhase31StrictCityAndProgressiveUX:
    """Validation Phase 3.1 : filtre géographique strict en Prolog et dévoilement progressif UI."""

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

    def test_strict_single_city_never_leaks_other_cities(self):
        """(a-b) Une ville sélectionnée agit comme filtre strict et retourne uniquement cette ville."""
        goal = (
            "recommander_json(sm, 15.5, [[maths, 16], [physique_chimie, 15]], "
            "[genie_logiciel, aeronautique], [marrakech], 1000, public, 20), halt."
        )
        raw = self._run_prolog(goal)
        recs = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        assert len(recs) > 0
        assert all(r["ville"] == "marrakech" for r in recs)
        noms = {r["nom"] for r in recs}
        assert "École Nationale des Sciences Appliquées de Marrakech (ENSA Marrakech)" in noms
        assert "Faculté des Sciences Semlalia — Marrakech (FSSM — SMI Info)" in noms
        assert all(r["score_details"]["ville"]["score"] == 15.0 for r in recs)
        assert all(r["score_details"]["ville"]["statut"] == "acceptee" for r in recs)

    def test_strict_city_empty_when_constraints_unsatisfied_in_city(self):
        """(c) Aucune recommandation et aucune fuite géographique si aucune formation ne satisfait tout."""
        # Marrakech ne contient aucune formation privée dans formations.csv
        goal = (
            "recommander_json(sm, 15.5, [[maths, 16]], [genie_logiciel], "
            "[marrakech], 100000, prive, 10), halt."
        )
        raw = self._run_prolog(goal)
        recs = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        assert recs == []

        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception
        at.multiselect(key="villes").set_value(["marrakech"]).run()
        at.number_input(key="budget").set_value(100000).run()
        at.selectbox(key="statut").select("prive").run()
        assert not at.exception
        assert any(
            "Aucune formation ne correspond à votre profil dans les villes sélectionnées." in w.value
            for w in at.warning
        )

    def test_indifferent_city_allows_all_cities_and_neutral_score(self):
        """(d) Liste de villes vide = toutes les villes autorisées avec score neutre 10/15."""
        goal = (
            "recommander_json(sm, 16.5, [[maths, 17], [physique_chimie, 16]], "
            "[genie_logiciel], [], 1000, public, 20), halt."
        )
        raw = self._run_prolog(goal)
        recs = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        assert len(recs) > 0
        villes_retournees = {r["ville"] for r in recs}
        assert len(villes_retournees) >= 2
        assert all(r["score_details"]["ville"]["score"] == 10.0 for r in recs)
        assert all(r["score_details"]["ville"]["statut"] == "indifferent" for r in recs)

    def test_multi_city_or_filter_and_diagnostic_compatibility(self):
        """(e) Plusieurs villes = OU logique strict, sans doublon et diagnostic /5 + /6 compatible."""
        goal = (
            "recommander_json(sm, 15.5, [[maths, 16], [physique_chimie, 15]], "
            "[genie_logiciel], [marrakech, agadir, marrakech], 1000, public, 50), halt."
        )
        raw = self._run_prolog(goal)
        recs = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
        assert len(recs) > 0
        villes = {r["ville"] for r in recs}
        assert villes == {"marrakech", "agadir"}
        ids = [r["id"] for r in recs]
        assert len(ids) == len(set(ids))

        # Diagnostic /6 rejette ID 74 (ESI Rabat) si seul [marrakech] est sélectionné
        raw_d6 = self._run_prolog("diagnostiquer_json(74, sm, 16.5, [marrakech], 1000, public), halt.")
        d6 = json.loads(raw_d6[raw_d6.find("{"):raw_d6.rfind("}") + 1])
        assert d6["eligible"] is False
        assert [r["critere"] for r in d6["raisons"]] == ["ville"]

        # Compatibilité ascendante : est_eligible_profil/5 et diagnostiquer_json/5 restent fonctionnels
        raw_d5 = self._run_prolog(
            "est_eligible_profil(74, sm, 16.5, 1000, public), "
            "diagnostiquer_json(74, sm, 16.5, 1000, public), halt."
        )
        d5 = json.loads(raw_d5[raw_d5.find("{"):raw_d5.rfind("}") + 1])
        assert d5["eligible"] is True
        assert d5["raisons"] == []

    def test_progressive_disclosure_defaults_and_levels(self):
        """(f) Niveau 1 visible, Niveaux 2, 3 et diagnostic repliés par défaut en classement et portefeuille."""
        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception

        # Tous les expanders de détails (Niveau 2), XAI avancé (Niveau 3), graphique, diagnostic et Tab 2 sont repliés
        collapsibles = [
            e for e in at.expander
            if e.key and (
                e.key.startswith("exp_")
                or e.key in {"chart_exp", "diag_expander", "tech_prolog_exp"}
            )
        ]
        assert len(collapsibles) >= 13  # 5 cartes * 2 niveaux + chart + diag + tech_prolog
        assert all(not e.proto.expanded for e in collapsibles)

        # Niveau 1 : explication synthétique visible
        captions = "\n".join(c.value for c in at.caption)
        assert "Intérêts alignés" in captions or "moyenne" in captions

        # Niveau 3 : XAI Prolog et trace technique accessibles
        md = "\n".join(m.value for m in at.markdown)
        assert "Explication" in " ".join(e.label for e in at.expander)
        assert "Règles symboliques activées (Prolog)" in md
        assert "Paramètres d'inférence et trace de score" in md

        # Idem en mode portefeuille équilibré
        at.segmented_control(key="mode_affichage").set_value("equilibre").run()
        assert not at.exception
        collapsibles_eq = [
            e for e in at.expander
            if e.key and (
                e.key.startswith("exp_")
                or e.key in {"chart_exp", "diag_expander", "tech_prolog_exp"}
            )
        ]
        assert all(not e.proto.expanded for e in collapsibles_eq)


class TestDataAccuracyMoroccanBacAndInstitutions:
    """Tests de non-régression : programmes officiels du Bac marocain et noms réels d'établissements."""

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

    def test_all_10_bacs_have_authentic_isolated_subjects(self):
        """Vérifie que Physique-Chimie est combinée, que SPC exclut l'informatique et qu'aucun Bac ne mélange ses matières."""
        consts = _extract_app_constants()
        matieres = consts["MATIERES"]
        assert "physique_chimie" in matieres and matieres["physique_chimie"] == "Physique-Chimie"
        assert "physique" not in matieres and "chimie" not in matieres

        primary_map = consts["MATIERES_PAR_BAC"]
        comp_map = consts["MATIERES_COMPLEMENTAIRES_PAR_BAC"]

        for bac in consts["BACS"]:
            pri_codes = [c for group, items in primary_map.items() if bac in group for c, _ in items]
            comp_codes = [c for group, items in comp_map.items() if bac in group for c in items]
            assert len(pri_codes) >= 4, f"Matières principales manquantes pour {bac}"
            assert "francais" not in pri_codes, f"Français ne doit pas figurer dans les épreuves nationales de {bac}"
            assert set(pri_codes).isdisjoint(comp_codes), f"Doublon primaire/complémentaire pour {bac}"

            all_codes = set(pri_codes) | set(comp_codes)
            if bac in {"sm", "spc", "svt", "ste", "stm", "lettres", "humaines"}:
                assert "informatique" not in all_codes
                assert "informatique_gestion" not in all_codes
                assert "informatique_infographie" not in all_codes
            if bac == "spc":
                assert "francais" not in all_codes
            if bac in {"spc", "svt"}:
                assert "physique_chimie" in pri_codes
                assert {"economie", "comptabilite", "design", "sciences_ingenieur"}.isdisjoint(all_codes)
            if bac in {"eco", "tgc"}:
                assert "informatique_gestion" in comp_codes
                assert {"physique_chimie", "svt", "design"}.isdisjoint(all_codes)
            if bac == "arts_appliques":
                assert "design" in pri_codes
                assert "informatique_infographie" in comp_codes
                assert {"physique_chimie", "svt", "economie"}.isdisjoint(all_codes)

    def test_streamlit_only_shows_subjects_relevant_to_selected_bac(self):
        """Vérifie dynamiquement que l'UI n'affiche que les matières du Bac sélectionné sans Français dans Notes par matière."""
        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception

        # SM par défaut : Notes par matière (n_pri_*) ne doit jamais contenir Français
        sm_pri_labels = {ni.label for ni in at.number_input if ni.key and ni.key.startswith("n_pri_")}
        assert "Français" not in sm_pri_labels
        assert {"Mathématiques", "Physique-Chimie", "SVT", "Philosophie", "Anglais (LV2)"} == sm_pri_labels

        # Bascule vers SPC : doit afficher Physique-Chimie, SVT, Maths mais jamais Français, Informatique, Économie ni Design
        at.selectbox(key="bac_input").select("spc").run()
        assert not at.exception
        spc_inputs = [ni for ni in at.number_input if ni.key and ni.key.startswith(("n_pri_", "n_opt_"))]
        spc_labels = {ni.label for ni in spc_inputs}
        spc_keys = {ni.key for ni in spc_inputs}
        assert {"Mathématiques", "Physique-Chimie", "SVT", "Anglais (LV2)", "Philosophie"}.issubset(spc_labels)
        assert "Français" not in spc_labels
        assert "n_pri_francais" not in spc_keys and "n_opt_francais" not in spc_keys
        assert "Informatique" not in spc_labels
        assert "Informatique de gestion" not in spc_labels
        assert "Physique" not in spc_labels
        assert "Chimie" not in spc_labels
        assert "Économie générale & statistiques" not in spc_labels
        assert "Design & Arts appliqués" not in spc_labels

        # Bascule vers Économie : affiche Économie & Informatique de gestion, masque Physique-Chimie et SVT
        at.selectbox(key="bac_input").select("eco").run()
        assert not at.exception
        eco_labels = {ni.label for ni in at.number_input if ni.key and ni.key.startswith(("n_pri_", "n_opt_"))}
        assert {"Économie générale & statistiques", "Comptabilité & maths financières", "Informatique de gestion", "Droit"}.issubset(eco_labels)
        assert "Physique-Chimie" not in eco_labels
        assert "SVT" not in eco_labels

    def test_no_implicit_langues_equivalence_in_prolog(self):
        """Vérifie qu'aucune équivalence implicite 'langues' n'évalue ISPITS sans ses vraies matières."""
        raw = self._run_prolog(
            "calculer_score_matieres(55, 14.0, [[anglais, 18], [arabe, 18]], Score, _, Eval, _), "
            "json_write_dict(current_output, _{score: Score, eval: Eval}), halt."
        )
        res = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
        assert res["eval"] == []
        assert res["score"] <= 9.0

    def test_verified_official_institution_names_and_eniad_berkane(self):
        """Vérifie les corrections d'intitulés officiels, la stabilité des IDs et la localisation d'ENIAD Berkane."""
        df = pd.read_csv(CSV_PATH).set_index("ID")
        assert len(df) == 100
        assert "ENSA Marrakech" in df.loc[1, "Name"] and "École Nationale des Sciences Appliquées" in df.loc[1, "Name"]
        assert "FMPDF" in df.loc[33, "Name"] and "Médecine Dentaire" in df.loc[33, "Name"]
        assert "Mohammed V" in df.loc[40, "Name"]
        assert "AIAC" in df.loc[49, "Name"]
        assert "ENIAD Berkane" in df.loc[54, "Name"]
        assert df.loc[54, "City"] == "berkane"
        assert "ISTA NTIC Sidi Maârouf" in df.loc[92, "Name"]
        assert "Al Khawarizmi" in df.loc[99, "Name"]

        # ENIAD Berkane (ID 54) ne doit plus être recommandée si seul [rabat] est sélectionné, mais l'être pour [berkane]
        raw_rabat = self._run_prolog(
            "recommander_json(sm, 16.0, [[maths, 16], [physique_chimie, 16]], "
            "[intelligence_artificielle], [rabat], 1000, public, 50), halt."
        )
        recs_rabat = json.loads(raw_rabat[raw_rabat.find("["):raw_rabat.rfind("]") + 1])
        assert all(r["id"] != 54 for r in recs_rabat)

        raw_berkane = self._run_prolog(
            "recommander_json(sm, 16.0, [[maths, 16], [physique_chimie, 16]], "
            "[intelligence_artificielle], [berkane], 1000, public, 10), halt."
        )
        recs_berkane = json.loads(raw_berkane[raw_berkane.find("["):raw_berkane.rfind("]") + 1])
        assert [r["id"] for r in recs_berkane] == [54]


class TestStudyDurationPreference:
    """Tests de non-régression : prise en compte de la durée d'études souhaitée en Prolog et Streamlit."""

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

    def test_prolog_duration_filtering_and_backward_compatibility(self):
        """Vérifie courte (<=3), moyenne (4..5), longue (>=6), max ans et compatibilité /5, /6, /8."""
        queries = {
            "courte": "recommander_json(sm, 16.5, [[maths, 17], [physique_chimie, 16]], [genie_logiciel], [casablanca, rabat], 1000, public, courte, 30), halt.",
            "moyenne": "recommander_json(sm, 16.5, [[maths, 17], [physique_chimie, 16]], [genie_logiciel], [casablanca, rabat], 1000, public, moyenne, 30), halt.",
            "longue": "recommander_json(spc, 16.5, [[svt, 17], [physique_chimie, 16]], [medecine_generale], [casablanca, rabat], 1000, public, longue, 30), halt.",
            "max3": "recommander_json(sm, 16.5, [[maths, 17]], [genie_logiciel], [casablanca, rabat], 1000, public, 3, 30), halt.",
        }
        res = {}
        for k, q in queries.items():
            raw = self._run_prolog(q)
            res[k] = json.loads(raw[raw.find("["):raw.rfind("]") + 1])
            assert len(res[k]) > 0, f"Aucune formation retournée pour durée={k}"

        assert all(r["duree"] <= 3 for r in res["courte"])
        assert all(4 <= r["duree"] <= 5 for r in res["moyenne"])
        assert all(r["duree"] >= 6 for r in res["longue"])
        assert all(r["duree"] <= 3 for r in res["max3"])

        # Diagnostic /7 rejette ENSA Marrakech (5 ans) si durée souhaitée = courte, mais /5 et /6 restent compatibles
        raw_d7 = self._run_prolog("diagnostiquer_json(1, sm, 16.5, [marrakech], 1000, public, courte), halt.")
        d7 = json.loads(raw_d7[raw_d7.find("{"):raw_d7.rfind("}") + 1])
        assert d7["eligible"] is False
        assert [r["critere"] for r in d7["raisons"]] == ["duree"]

        raw_d6 = self._run_prolog("diagnostiquer_json(1, sm, 16.5, [marrakech], 1000, public), halt.")
        d6 = json.loads(raw_d6[raw_d6.find("{"):raw_d6.rfind("}") + 1])
        assert d6["eligible"] is True

    def test_streamlit_duration_widget_filters_and_diagnoses(self):
        """Vérifie le filtre 'Durée d'études souhaitée' dans Streamlit et son interaction avec le diagnostic."""
        at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=20).run()
        assert not at.exception
        assert at.selectbox(key="duree_pref").value == "indifferent"

        # Passe à 'courte' (2 à 3 ans) : toutes les formations affichées doivent avoir duree <= 3 ans
        at.selectbox(key="duree_pref").select("courte").run()
        assert not at.exception
        meta_rows = "\n".join(m.value for m in at.markdown if "ans ·" in m.value)
        assert "2 ans ·" in meta_rows or "3 ans ·" in meta_rows
        assert "5 ans ·" not in meta_rows

        # Diagnostiquer ID 38 (ENSAM Casablanca, 5 ans) sous 'courte' -> exclue pour durée incompatible
        at.selectbox(key="diag_formation_id").select(38).run()
        assert not at.exception
        assert any("exclue" in e.value for e in at.error)
        assert any("Durée des études" in m.value for m in at.markdown)
