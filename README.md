# Système Expert d'Orientation Universitaire Post-Bac (Maroc)

**Module :** Fondements Avancés de l'Intelligence Artificielle (Master IA – S1)  
**Enseignante :** Pr. Hasna ELALAOUI  
**Année universitaire :** 2026-2027

---

## Présentation

Ce projet implémente un **système expert hybride (SWI-Prolog + Streamlit)** d'aide à l'orientation post-baccalauréat au Maroc. Le moteur symbolique en Prolog constitue la source unique de vérité pour l'éligibilité, le classement, le scoring et l'explicabilité (XAI) sur une base de **100 formations réelles réparties dans 24 villes du Maroc**.

### Points clés de l'architecture
- **Filtrage strict avant classement (`est_eligible_profil/7`) :** Série du Bac acceptée, appartenance stricte aux villes sélectionnées (`est_eligible_ville/2` en logique OU ; liste vide = toutes les villes), budget maximal, préférence `public` / `prive` / `indifferent`, durée d'études souhaitée (`est_eligible_duree/2` : `indifferent`, `courte` $\le 3$ ans, `moyenne` $4$–$5$ ans, `longue` $\ge 6$ ans ou plafond entier) et plancher d'admissibilité (`Moyenne >= Seuil - 1,5` pour les filières sélectives). Rétrocompatibilité préservée avec `est_eligible_profil/5` et `/6`.
- **Scoring normalisé sur 100 points (`calculer_score_detaille/9`) :**
  - **Centres d'intérêt & débouchés :** `0 à 40 pts` (avec taxonomie de synonymes `synonyme_interet/2`).
  - **Positionnement académique & sélectivité :** `0 à 25 pts`.
  - **Maîtrise des matières clés :** `0 à 20 pts` (plafonné sous la base neutre à `<= 9/20` si aucune matière clé n'est évaluée, sans équivalence implicite).
  - **Localisation :** `15 pts` si la ville fait partie des villes choisies, `10 pts` si aucune contrainte géographique n'est imposée.
- **Catégorisation (`evaluer_categorie/5`) :** `Sûr`, `Réaliste`, `Ambitieux` et `Hors portée`.
- **Explicabilité (XAI) et diagnostic :** Trace des 6 règles appliquées (`expliquer_recommandation_regles/7`), alternative de repli contextuelle non circulaire (`suggerer_repli_contextuel/3`) et diagnostic d'éligibilité/exclusion par critère (`diagnostiquer_json/7`, `/6` et `/5`).
- **Conformité aux programmes du Bac marocain :** Matières authentiques et isolées par série (ex. `Physique-Chimie` unifiée, aucune `Informatique` ni `Français` dans les épreuves nationales du Bac ; `Français` retiré totalement de Bac SPC et déplacé dans les matières complémentaires Régional/CC pour les autres séries).
- **Interface progressive (Streamlit) :** Vue directe des résultats essentiels (Niveau 1), détails de score et vigilance repliés (Niveau 2), trace Prolog avancée repliée (Niveau 3), graphique comparatif `40/25/20/15`, mode classement Top N ou portefeuille équilibré, panneau de diagnostic interactif et catalogue filtrable des 100 formations.

---

## Structure du Projet

```text
.
├── formations.csv              # Base source (100 formations, 12 attributs)
├── build_kb.py                 # Générateur CSV -> faits Prolog
├── knowledge_base.pl           # Base de faits Prolog générée automatiquement (100 faits)
├── expert_system.pl            # Moteur d'inférence, scoring XAI, repli et diagnostic JSON
├── app.py                      # Interface Web Streamlit (devoilement progressif)
├── run.bat                     # Lanceur rapide Windows (vérification Python/SWI-Prolog + Streamlit)
├── requirements.txt            # Dépendances Python (streamlit, pandas, altair, pytest)
├── tests/
│   └── test_expert_system.py   # Suite de 39 tests unitaires, Prolog et UI (AppTest)
├── DOCUMENTATION_PROJET.md     # Documentation technique et scientifique complète
└── README.md                   # Guide d'utilisation et de livraison
```

---

## Prérequis et Installation

1. **Python 3.10+** (testé avec Python 3.13)
2. **SWI-Prolog** installé et accessible dans le `PATH` (ou dans `C:\Program Files\swipl\bin\swipl.exe`) — téléchargement : [swi-prolog.org](https://www.swi-prolog.org/download/stable)

Installation manuelle des dépendances Python :

```powershell
pip install -r requirements.txt
```

---

## Exécution

### 1. Lancement rapide (Windows)

Double-cliquez sur [run.bat](file:///C:/Users/Nouaman/Documents/M1/found_IA/projet_F-IA/Syst-me-Expert-d-Orientation-Universitaire-des-Bacheliers/run.bat) ou exécutez depuis PowerShell :

```powershell
.\run.bat
```

Le script vérifie Python, installe au besoin les paquets de `requirements.txt`, détecte SWI-Prolog (PATH ou chemins standards Windows), régénère `knowledge_base.pl` s'il est absent, puis démarre l'application sur `http://localhost:8501`.

### 2. Lancement manuel Streamlit

```powershell
streamlit run app.py
```

### 3. Mode Console SWI-Prolog

```powershell
swipl -s expert_system.pl -g "lancer_conseiller."
```

Exemple de requête directe en Prolog :

```prolog
?- [expert_system].
?- recommander_profil(sm, 16.5, [[maths, 17], [physique_chimie, 16]], [genie_logiciel, intelligence_artificielle], [casablanca, rabat], 1000, public, 5).
```

---

## Tests et Vérification

```powershell
# Vérification statique SWI-Prolog
swipl -s expert_system.pl -g "check, halt."

# Suite complète (39 tests : données CSV, Prolog, Phase 1/2/3/3.1, durée souhaitée, programmes Bac et UI AppTest)
pytest tests/test_expert_system.py -v
```

### Régénération de la base de connaissances

Après toute modification de `formations.csv` :

```powershell
python build_kb.py
```

---

## Remarques sur les Données et Livraison ZIP

- **Établissements non vérifiables en l'état :** 5 libellés ISTA/BTS historiques (`IDs 94, 95, 97, 98, 100`) ont été conservés sans substitution arbitraire (détails documentés dans [DOCUMENTATION_PROJET.md](file:///C:/Users/Nouaman/Documents/M1/found_IA/projet_F-IA/Syst-me-Expert-d-Orientation-Universitaire-des-Bacheliers/DOCUMENTATION_PROJET.md)).
- **Livraison archive ZIP :** Exclure `.git/`, `.venv/`, `venv/`, `__pycache__/`, `.pytest_cache/` et fichiers temporaires ; conserver l'ensemble des fichiers listés dans la structure ci-dessus.
