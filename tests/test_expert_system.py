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
