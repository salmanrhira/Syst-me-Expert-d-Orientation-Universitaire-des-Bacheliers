# Documentation Technique et Scientifique : Système Expert d'Orientation Post-Bac (Maroc)

**Module :** Fondements Avancés de l'Intelligence Artificielle (Master IA – S1)  
**Enseignante :** Pr. Hasna ELALAOUI  
**Année universitaire :** 2026-2027

---

## Table des Matières
1. [Contexte et Problématique](#1-contexte-et-problématique)
2. [Architecture Générale Hybride](#2-architecture-générale-hybride)
3. [Base de Connaissances et Audit des Données](#3-base-de-connaissances-et-audit-des-données)
4. [Moteur d'Inférence, Règles et Scoring (Prolog)](#4-moteur-dinférence-règles-et-scoring-prolog)
5. [Explicabilité (XAI) et Diagnostic d'Éligibilité](#5-explicabilité-xai-et-diagnostic-déligibilité)
6. [Interface Utilisateur Streamlit (Dévoilement Progressif)](#6-interface-utilisateur-streamlit-dévoilement-progressif)
7. [Validation Expérimentale et Plan de Tests](#7-validation-expérimentale-et-plan-de-tests)
8. [Guide d'Installation, Exécution et Livraison](#8-guide-dinstallation-exécution-et-livraison)

---

## 1. Contexte et Problématique

L'orientation post-baccalauréat au Maroc confronte chaque bachelier à une grande diversité de filières (classes préparatoires CPGE, écoles d'ingénieurs ENSA/ENSAM, facultés de médecine FMP/FMD, ENCG/ISCAE, FST, EST, ISPITS, ISTA/OFPPT, BTS et facultés à accès ouvert). Les décisions reposent simultanément sur des règles réglementaires strictes (série du Bac, budget, statut public/privé, localisation, seuil minimal) et sur des critères d'adéquation plus fins (affinités avec les débouchés, marge au seuil, matières clés).

L'objectif du projet est de fournir un **système expert explicable** dans lequel **SWI-Prolog** reste la source unique de vérité pour toute règle logique, filtrage, scoring, catégorisation et diagnostic, tandis que **Streamlit** assure une saisie réactive des profils et une restitution pédagogique claire.

---

## 2. Architecture Générale Hybride

```text
formations.csv (source éditable : 100 formations)
        │  python build_kb.py
        ▼
knowledge_base.pl (100 faits Prolog formation/12)
        │  :- [knowledge_base].
        ▼
expert_system.pl (Moteur SWI-Prolog : filtrage strict, scoring 40/25/20/15, XAI JSON)
        ▲  subprocess (requêtes recommander_json/8 et diagnostiquer_json/6)
        │
app.py (IHM Streamlit : filtres Bac/durée/villes/budget, devoilement progressif 3 niveaux, diagnostic)
```

Ce découplage garantit qu'aucune logique d'éligibilité, de calcul de score ou de classification n'est dupliquée en Python.

---

## 3. Base de Connaissances et Audit des Données

### 3.1 Schéma du prédicat `formation/12`
```prolog
formation(Id, Nom, Type, Ville, BacsAcceptes, Seuil, MatieresCles,
          ModeSelection, DureeAnnees, Debouches, Statut, FraisAnnuels).
```
- **Volume :** 100 formations couvrant 24 villes du Maroc et 33 types d'établissements (`public` / `prive`).
- **Génération :** `build_kb.py` lit `formations.csv` (encodage UTF-8, gestion CSV standard des champs contenant des virgules), normalise les atomes Prolog et génère `knowledge_base.pl`.

### 3.2 Alignement sur les programmes officiels du Baccalauréat marocain
Un audit complet des programmes du Ministère de l'Éducation Nationale (MENPS / Massar) a conduit aux corrections suivantes :
- **Physique-Chimie unifiée (`physique_chimie`) :** Fusion des anciennes matières séparées `physique` et `chimie` en une matière unique `Physique-Chimie` dans `formations.csv`, `knowledge_base.pl`, `app.py` et les tests.
- **Épreuves nationales vs Régional/CC :**
  - Les champs principaux **Notes par matière** (`MATIERES_PAR_BAC`) n'exposent plus `Français` (évalué au Régional de 1ère année et non à l'Examen National de 2ème année) pour aucune des 10 séries.
  - Pour la série **Physique-Chimie (`spc`)**, `Informatique` et `Français` sont exclus de la liste des matières affichées.
  - **Isolation stricte par série :** Chaque élève ne voit que les matières nationales de sa série et, dans l'expander optionnel, uniquement ses matières complémentaires officielles (`MATIERES_COMPLEMENTAIRES_PAR_BAC`) — par exemple `informatique_gestion` et `droit` uniquement pour `eco`/`tgc`, `traduction` uniquement pour `sm`/`spc`/`svt`, et `design` / `culture_plastique` / `informatique_infographie` uniquement pour `arts_appliques`.
- **Suppression des matières synthétiques :** Suppression de `analyse`, `litterature`, `logique`, `logistique`, `pedagogie`, `creativite` et du pseudo-code `langues` (ainsi que de l'équivalence implicite `note_matiere_eleve(langues, ...)`).

### 3.3 Audit des noms et localisations d'établissements
- **Corrections officielles :** Expansion des sigles vers les dénominations officielles complètes (ENSA, ENCG, FST, FMPC/FMPR/FMPM/FMPO/FMDR/FMDC, **ID 33 FMPDF Fès** incluant la Médecine Dentaire, ENSAM, Lycées CPGE incluant *Lycée Mohammed V* Casablanca, AIAC Nouaceur, UM6P / SAP+D, UIR, ENSAD Casablanca, ISPITS, EST, ESITH, ENA, ARM, ERN, INPT, INSEA, ESI, ISITT, INBA, ESEF, ENS, EMSI, Université Al Akhawayn, facultés FSJES/FLSH/FS, ISTA NTIC Sidi Maârouf / Hay Riad, ISTA Taddart Anza et Centre BTS Lycée Technique Al Khawarizmi).
- **Correction géographique :** `ID 54` (*ENIAD Rabat*) a été corrigé en **École Nationale de l'Intelligence Artificielle et du Digital de Berkane (ENIAD Berkane)** avec `Ville = berkane` (et ajout de `berkane` dans `VILLES`).
- **Établissements non vérifiables conservés sans substitution arbitraire :**
  - `ID 94` (`ISTA Marrakech Daoudiate`) : l'établissement OFPPT de Daoudiate identifié officiellement concerne le textile et la confection, tandis que *Gestion des Entreprises* relève notamment de *ISGI Marrakech* / *ISTA Bab Doukkala*.
  - `ID 95` (`ISTA Tanger Ibn Battouta`) : aucun ISTA officiel portant ce nom exact n'a été confirmé dans le réseau OFPPT.
  - `ID 97` (`BTS DSI Lycée Mohammedia`) et `ID 98` (`BTS CG Lycée Rabat`) : appellations génériques ne permettant pas d'identifier avec certitude un lycée unique sans supposition.
  - `ID 100` (`BTS Électrotechnique Ibn Al Haytham Marrakech`) : le centre BTS officiel *Lycée Technique Ibn Al Haytam* se situe à Ouarzazate, alors que les centres BTS publics de Marrakech identifiés sont les lycées *Mohammed VI* et *Hassan II*.

---

## 4. Moteur d'Inférence, Règles et Scoring (Prolog)

### 4.1 Filtrage strict avant classement (`est_eligible_profil/7`)
Une formation `Id` est éligible si et seulement si toutes les conditions conjonctives suivantes sont satisfaites :
1. **Bac accepté :** `member(BacEleve, BacsAcceptes)` ou `member(toutes, BacsAcceptes)`.
2. **Filtre géographique strict (`est_eligible_ville/2`) :**
   - Si `VillesPref = []` (indifférent), toutes les villes sont admises.
   - Sinon, `memberchk(Ville, VillesPref)` impose une logique OU stricte sur les villes sélectionnées, sans recommandation hors sélection.
3. **Budget :** `BudgetEleve >= Frais`.
4. **Statut juridique :** `StatutPref` vaut `indifferent` (`tout`) ou égale `Statut`.
5. **Durée d'études souhaitée (`est_eligible_duree/2`) :**
   - `indifferent` / `tout` : toutes durées admises (`2 à 7 ans`).
   - `courte` (`<= 3 ans`), `moyenne` (`4..5 ans`), `longue` (`>= 6 ans`), ou plafond entier `MaxAns`.
6. **Plancher sélectif :** Accès toujours ouvert si `ModeSelection == ouvert`, sinon `MoyenneEleve >= Seuil - 1.5`.

La compatibilité ascendante avec les appelants à 5 et 6 arguments est préservée via `est_eligible_profil/5` et `est_eligible_profil/6` (délégant avec `VillesPref = []` et/ou `DureePref = indifferent`).

### 4.2 Modèle de scoring normalisé sur 100 points (`calculer_score_detaille/9`)
Chaque formation éligible (hors catégorie `'Hors portée'`) est notée par sommation bornée dans `[0, 100]` de quatre composantes exactes :

1. **Intérêts & débouchés (`0..40 pts`, `calculer_score_interets/5`) :**
   - Appariement sans double comptage via `correspond_interet/2` et la taxonomie `synonyme_interet/2`.
   - Si `NbSatisfaits > 0` : $\min(40, \frac{\text{NbSatisfaits}}{\text{NbTotal}} \times 28 + \min(12, \text{NbSatisfaits} \times 4))$. Sinon `0.0`.
2. **Seuil académique & sélectivité (`0..25 pts`, `calculer_score_seuil/4`) :**
   - Accès `ouvert` : `16.0 pts`.
   - Si $\text{Diff} = \text{Moyenne} - \text{Seuil} \ge 0$ : $\min(25, 15 + \min(6, \text{Diff} \times 2.4) + \min(4, \max(0, (\text{Seuil} - 12.0) \times 0.8)))$.
   - Si $\text{Diff} \in [-0.5, 0[$ : $10.0 + (\text{Diff} + 0.5) \times 10.0$.
   - Si $\text{Diff} \in [-1.5, -0.5[$ : $\max(2.0, 2.0 + (\text{Diff} + 1.5) \times 8.0)$.
3. **Matières clés (`0..20 pts`, `calculer_score_matieres/7`) :**
   - Résolution directe sans équivalence implicite (`note_matiere_eleve/3`).
   - Score brut : $\max(0, \min(20, 10.0 + (\text{MoyCles} - 12.0) \times 2.5))$.
   - Protection anti-biais : si aucune matière clé n'est évaluée (`Evaluees == []`), $\text{MoyCles} = \min(12.0, \text{Moyenne})$ et le score matières est plafonné à `<= 9.0 pts` (sous la base neutre `10.0`) pour qu'un manque de notes ne favorise jamais une filière sans rapport.
4. **Adéquation géographique (`calculer_score_ville/4`, max `15 pts`) :**
   - `15.0 pts` (`statut: acceptee`) lorsque la ville appartient à `VillesPref`.
   - `10.0 pts` (`statut: indifferent`) lorsque `VillesPref = []`.

### 4.3 Catégorisation exclusive (`evaluer_categorie/5`)
- **Sûr :** Filière `ouvert` ; OU filière courte (`formation_professionnelle`, `technique`, `education`) hors concours avec `Moyenne >= Seuil + 0.5` ; OU filière non `concours` hors types très sélectifs (`prepa`, `medecine`, `dentaire`, `architecture`, `militaire`, `marine`, `polytechnique`) avec `Diff >= 2.5`.
- **Ambitieux :** Filière `concours` ou type très sélectif admissible dès `Diff >= -1.5` ; OU toute filière éligible dans la fenêtre `Diff in [-1.5, +0.8[`.
- **Réaliste :** Formations éligibles restantes avec `Diff >= 0.8`.
- **Hors portée :** `Diff < -1.5` (écartées avant classement).

---

## 5. Explicabilité (XAI) et Diagnostic d'Éligibilité

- **Décomposition JSON (`recommander_json/9` et `/8`) :** Retourne pour chaque recommandation `score_details` (`interets`, `academique_seuil`, `matieres_cles` avec `evaluees` / `manquantes`, `ville`), `interets_communs`, `points_forts`, `alertes`, `regles_appliquees` (trace des 6 règles activées par `expliquer_recommandation_regles/7`) et `repli`.
- **Repli pédagogique non circulaire (`suggerer_repli_contextuel/3`) :** Propose une alternative distincte couvrant les 33 types du CSV et tenant compte de la série du Bac.
- **Diagnostic critère par critère (`diagnostiquer_ineligibilite/9` et `diagnostiquer_json/7`) :** Vérifie indépendamment `bac`, `ville`, `budget`, `statut`, `duree` et `seuil` (tout en conservant `/7` & `/8` et `/5` & `/6` pour la rétrocompatibilité).

---

## 6. Interface Utilisateur Streamlit (Dévoilement Progressif)

L'interface [app.py](file:///C:/Users/Nouaman/Documents/M1/found_IA/projet_F-IA/Syst-me-Expert-d-Orientation-Universitaire-des-Bacheliers/app.py) suit un modèle à trois niveaux et trois onglets sans profils de démonstration préremplis :
- **Barre latérale :** Série du Bac, moyenne générale, notes de l'examen national uniquement, notes complémentaires Régional/CC strictement filtrées par série, centres d'intérêt, villes acceptées, budget, statut, durée d'études souhaitée et nombre de résultats.
- **Onglet 1 (`Recommandations`) :**
  - Mode `Classement par score (Top N)` ou `Portefeuille équilibré (Sûr / Réaliste / Ambitieux)` (réorganisation des résultats Prolog sans recalcul).
  - État vide explicite lorsque la sélection géographique ne contient aucune formation compatible (`"Aucune formation ne correspond à votre profil dans les villes sélectionnées."`).
  - **Niveau 1 (visible) :** Rang, nom officiel, badge de catégorie, type, ville, durée, statut, frais, score `/100` et synthèse en une ligne (`build_concise_reason/1`).
  - **Niveau 2 (`Détails`, replié par défaut) :** Barres `40 / 25 / 20 / 15`, atouts, points de vigilance, matières manquantes et repli conseillé.
  - **Niveau 3 (`Explication avancée (Prolog & XAI)`, replié par défaut) :** Règles symboliques activées et paramètres détaillés du calcul.
  - Graphique Altair comparatif (`chart_exp`) et panneau interactif *« Pourquoi pas cette formation ? »* (`diag_expander`), tous deux repliés par défaut, distinguant les formations inéligibles, les formations éligibles classées hors Top N et celles présentes dans le Top N.
- **Onglets 2 et 3 (`Comment ça marche ?`, `Toutes les formations`) :** Vulgarisation du raisonnement avec détails techniques Prolog repliés, métriques du catalogue et tableau filtrable des 100 formations.

---

## 7. Validation Expérimentale et Plan de Tests

La suite automatisée [tests/test_expert_system.py](file:///C:/Users/Nouaman/Documents/M1/found_IA/projet_F-IA/Syst-me-Expert-d-Orientation-Universitaire-des-Bacheliers/tests/test_expert_system.py) regroupe **39 tests** couvrant :
- **Intégrité CSV et génération KB :** 100 lignes sans valeurs nulles, domaines valides et exécution de `build_kb.py`.
- **Phase 1 & 2 (exactitude et XAI) :** Synonymes sans double comptage, budget `1000` DH vs `0` DH, repli non circulaire sur les 100 formations, alignement éligibilité/catégorisation, protection matières manquantes, bornes exactes `40/25/20/15 = 100`, rétrocompatibilité des prédicats hérités et diagnostic `diagnostiquer_ineligibilite`.
- **Phase 3 & 3.1 (UI Streamlit `AppTest` & filtre ville strict) :** Absence des presets démo, 3 onglets, devoilement progressif replié par défaut, mode portefeuille équilibré, diagnostic inéligible/hors Top N/affiché, filtre mono-ville et multi-ville strict sans fuite géographique, état vide en ville contrainte.
- **Exactitude des données marocaines :** `Physique-Chimie` unifiée, absence de `Français` dans les épreuves nationales et d'`Informatique`/`Français` en `SPC`, isolation stricte des matières UI par série Bac, suppression d'équivalence implicite `langues`, et corrections d'établissements dont `ENIAD Berkane`.

---

## 8. Guide d'Installation, Exécution et Livraison

### Prérequis
- Python 3.10+ (`streamlit>=1.41.0`, `pandas>=2.0.0`, `altair>=5.0.0`, `pytest>=8.0.0`)
- SWI-Prolog (`swipl` dans le `PATH` ou dans le répertoire d'installation Windows standard)

### Commandes utiles
```powershell
# Lancement automatisé (Windows)
.\run.bat

# Installation manuelle des dépendances et exécution manuelle
pip install -r requirements.txt
streamlit run app.py

# Vérification Prolog et suite complète des tests
swipl -s expert_system.pl -g "check, halt."
pytest tests/test_expert_system.py -v
```

### Préparation de l'archive ZIP de livraison
Pour livrer un dépôt propre, inclure uniquement : `app.py`, `expert_system.pl`, `knowledge_base.pl`, `formations.csv`, `build_kb.py`, `run.bat`, `requirements.txt`, `README.md`, `DOCUMENTATION_PROJET.md` et `tests/test_expert_system.py` (en excluant `.git/`, `.venv/`, `venv/`, `__pycache__/` et `.pytest_cache/`).
