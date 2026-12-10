% ==============================================================================
% MOTEUR D'INFÉRENCE : SYSTÈME EXPERT D'ORIENTATION POST-BAC MAROC (expert_system.pl)
% Module : Fondements Avancés de l'IA (Master IA - S1) - Pr. Hasna ELALAOUI
% ==============================================================================

:- use_module(library(lists)).
:- use_module(library(json)).
:- [knowledge_base].

% --- 1. Base Dynamique du Profil Utilisateur ---
% profil_courant(Bac, Moyenne, NotesMatieres, Interets, VillesPref, BudgetMax, StatutPref).
% NotesMatieres : liste de paires [Matiere, Note] (ex: [[maths, 16], [physique_chimie, 14]])
:- dynamic profil_courant/7.
:- dynamic profil_courant/8.

% Enregistrer ou réinitialiser le profil
definir_profil(Bac, Moyenne, NotesMatieres, Interets, VillesPref, BudgetMax, StatutPref) :-
    retractall(profil_courant(_, _, _, _, _, _, _)),
    assertz(profil_courant(Bac, Moyenne, NotesMatieres, Interets, VillesPref, BudgetMax, StatutPref)).

definir_profil(Bac, Moyenne, NotesMatieres, Interets, VillesPref, BudgetMax, StatutPref, DureePref) :-
    retractall(profil_courant(_, _, _, _, _, _, _, _)),
    assertz(profil_courant(Bac, Moyenne, NotesMatieres, Interets, VillesPref, BudgetMax, StatutPref, DureePref)).

effacer_profil :-
    retractall(profil_courant(_, _, _, _, _, _, _)),
    retractall(profil_courant(_, _, _, _, _, _, _, _)).

% --- 2. Règles d'Éligibilité Stricte ---
% Structure de formation/12 dans knowledge_base.pl :
% formation(Id, Nom, Type, Ville, BacsAcceptes, Seuil, MatieresCles,
%           ModeSelection, DureeAnnees, Debouches, Statut, FraisAnnuels).

% Vérification Bac et Budget (compatibilité descendante)
est_eligible(Id, BacEleve, BudgetEleve) :-
    formation(Id, _, _, _, BacsAcceptes, _, _, _, _, _, _, Frais),
    (member(BacEleve, BacsAcceptes) -> true ; member(toutes, BacsAcceptes)),
    BudgetEleve >= Frais.

% Vérification d'éligibilité géographique (liste vide = toutes les villes acceptées)
est_eligible_ville(_Ville, []) :- !.
est_eligible_ville(Ville, VillesPref) :-
    memberchk(Ville, VillesPref).

% Vérification d'éligibilité selon la durée d'études souhaitée
est_eligible_duree(_Duree, indifferent) :- !.
est_eligible_duree(_Duree, tout) :- !.
est_eligible_duree(Duree, courte) :- !, Duree =< 3.
est_eligible_duree(Duree, moyenne) :- !, Duree >= 4, Duree =< 5.
est_eligible_duree(Duree, longue) :- !, Duree >= 6.
est_eligible_duree(Duree, MaxAns) :- integer(MaxAns), !, Duree =< MaxAns.

% Vérification complète du profil (compatibilité ascendante /5 et /6)
est_eligible_profil(Id, BacEleve, MoyenneEleve, BudgetEleve, StatutPref) :-
    est_eligible_profil(Id, BacEleve, MoyenneEleve, [], BudgetEleve, StatutPref, indifferent).

est_eligible_profil(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref) :-
    est_eligible_profil(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, indifferent).

% Vérification complète du profil avec filtres géographiques et de durée stricts
est_eligible_profil(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, DureePref) :-
    formation(Id, _, _, Ville, BacsAcceptes, Seuil, _, ModeSelection, Duree, _, Statut, Frais),
    % 1. Bac accepté (déterministe : évite les doublons si 'toutes' figure aussi)
    (member(BacEleve, BacsAcceptes) -> true ; member(toutes, BacsAcceptes)),
    % 2. Ville acceptée (contrainte stricte si au moins une ville est sélectionnée)
    est_eligible_ville(Ville, VillesPref),
    % 3. Budget suffisant
    BudgetEleve >= Frais,
    % 4. Statut juridique accepté (public, prive ou indifférent)
    (StatutPref == indifferent ; StatutPref == tout ; Statut == StatutPref),
    % 5. Durée d'études souhaitée (indifferent, courte, moyenne, longue ou max années)
    est_eligible_duree(Duree, DureePref),
    % 6. Seuil minimal de présélection : pour les filières sélectives,
    % une moyenne inférieure de plus de 1.5 point au seuil est éliminatoire
    (ModeSelection == ouvert -> true ; MoyenneEleve >= (Seuil - 1.5)).

% --- 3. Analyse des Matières Clés et Risques ---
% Résout directement la note saisie pour une matière clé sans équivalence implicite.
note_matiere_eleve(Matiere, NotesEleve, Note) :-
    member([Matiere, Note], NotesEleve), !.

% Matière clé considérée comme fragile / à risque si note < 12/20
matiere_faible(Id, NotesEleve, Matiere, Note) :-
    formation(Id, _, _, _, _, _, MatieresCles, _, _, _, _, _),
    member(Matiere, MatieresCles),
    note_matiere_eleve(Matiere, NotesEleve, Note),
    Note < 12.

% Matière clé considérée comme point fort si note >= 14/20
matiere_forte(Id, NotesEleve, Matiere, Note) :-
    formation(Id, _, _, _, _, _, MatieresCles, _, _, _, _, _),
    member(Matiere, MatieresCles),
    note_matiere_eleve(Matiere, NotesEleve, Note),
    Note >= 14.

% Analyse détaillée des matières clés (évaluées vs manquantes) sans biais optimiste
moyenne_matieres_cles_profil(Id, MoyenneEleve, NotesEleve, MoyenneCles, Evaluees, Manquantes) :-
    formation(Id, _, _, _, _, _, MatieresCles, _, _, _, _, _),
    findall(M-N, (member(M, MatieresCles), note_matiere_eleve(M, NotesEleve, N)), Paires),
    findall(M, member(M-_, Paires), Evaluees),
    findall(N, member(_-N, Paires), NotesTrouvees),
    findall(M, (member(M, MatieresCles), \+ member(M, Evaluees)), Manquantes),
    (NotesTrouvees \= [] ->
        sum_list(NotesTrouvees, Somme),
        length(NotesTrouvees, Nb),
        MoyenneCles is Somme / Nb
    ;
        % Aucune matière clé renseignée : borne neutre <= 12.0 alignée sur la moyenne générale
        MoyenneCles is min(12.0, MoyenneEleve)
    ).

% Prédicat compatible conservé pour les appels existants
moyenne_matieres_cles(Id, NotesEleve, MoyenneCles) :-
    moyenne_matieres_cles_profil(Id, 12.0, NotesEleve, MoyenneCles, _, _).

% --- 3b. Taxonomie et Synonymes des Centres d'Intérêt ---
% Relie les intérêts canoniques de l'interface aux débouchés granulaires de la KB
% tout en conservant la compatibilité directe (Interet == Debouche).

synonyme_interet(genie_logiciel, D) :-
    member(D, [genie_logiciel, genie_informatique, developpement_logiciel,
               developpement_applications, developpement_digital, developpement_web,
               fullstack, informatique, computer_science, algorithmique,
               base_de_donnees, systemes_information, gestion_systemes_information,
               informatique_gestion]).
synonyme_interet(intelligence_artificielle, D) :-
    member(D, [intelligence_artificielle, ia_appliquee, recherche_ia,
               systemes_intelligents]).
synonyme_interet(data_science, D) :-
    member(D, [data_science, science_donnees, data_engineering, big_data,
               ingenierie_connaissances, statistique_decisionnelle, statistiques,
               actuariat, mathematiques_appliquees, modelisation_mathematique]).
synonyme_interet(cybersecurite, D) :-
    member(D, [cybersecurite]).
synonyme_interet(reseaux, D) :-
    member(D, [reseaux, reseaux_mobiles, reseaux_telecoms,
               administration_reseaux, administrateur_systemes,
               infrastructure_digitale, support_it,
               cloud, cloud_computing, internet_des_objets]).
synonyme_interet(telecom, D) :-
    member(D, [telecom, telecommunication_aviation, reseaux_mobiles, reseaux_telecoms]).

synonyme_interet(genie_civil, D) :-
    member(D, [genie_civil, batiment, conducteur_chantier, conducteur_travaux,
               dessin_batiment, metreur_verificateur, topographie]).
synonyme_interet(genie_industriel, D) :-
    member(D, [genie_industriel, gestion_production, maintenance_industrielle,
               maintenance, genie_textile, genie_procedes, chimie_industrielle,
               technologies_chimiques, sciences_materiaux, materiaux_avances,
               chimie_appliquee, chimie_analytique, chimie_minerale, chimie]).
synonyme_interet(mecanique, D) :-
    member(D, [mecanique, genie_mecanique, systemes_mecaniques,
               electromecanique, energie_electromecanique, production_automatisee,
               robotique]).
synonyme_interet(electronique, D) :-
    member(D, [electronique, genie_electrique, technicien_electrique,
               systemes_embarques, automatique_industrielle, automatisation,
               automatisme, automatismes_industriels, techniques_instrumentation,
               maintenance_reseaux, robotique]).
synonyme_interet(aeronautique, D) :-
    member(D, [aeronautique, genie_aeronautique, controle_aerien,
               telecommunication_aviation]).
synonyme_interet(energie_environnement, D) :-
    member(D, [energie, energetique, energie_renouvelable, energies_renouvelables,
               green_tech, environnement, eau_environnement, geosciences]).
synonyme_interet(logistique, D) :-
    member(D, [logistique, logistique_internationale, logistique_transport,
               supply_chain, gestion_stocks, gestion_achat]).

synonyme_interet(medecine_generale, D) :-
    member(D, [medecine_generale, specialite_medicale, cardiologie, gynecologie,
               oncologie, pediatrie, urgences, recherche_medicale,
               sante_publique, sante_communautaire]).
synonyme_interet(chirurgie, D) :-
    member(D, [chirurgie, urgences]).
synonyme_interet(dentaire, D) :-
    member(D, [chirurgie_dentaire, orthodontie, implantologie, parodontologie,
               prothese_dentaire, soins_bucco_dentaires]).
synonyme_interet(soins_infirmiers, D) :-
    member(D, [soins_infirmiers, kinesitherapie, orthophonie, sage_femme,
               anesthesie_reanimation, urgences_soins_intensifs, radiologie,
               laboratoire_analyse, sante_famille, sante_environnement]).
synonyme_interet(biologie, D) :-
    member(D, [biologie, biologie_appliquee, biologie_medicale, biotechnologie,
               recherche_biologique, laboratoire_medical]).
synonyme_interet(agronomie, D) :-
    member(D, [agronomie, agroalimentaire, genie_rural, medecine_veterinaire]).

synonyme_interet(finance, D) :-
    member(D, [finance, finance_internationale, finance_marche,
               finance_quantitative, analyse_financiere, banque, banque_assurance,
               gestion_tresorerie]).
synonyme_interet(audit, D) :-
    member(D, [audit, audit_financier, expertise_comptable]).
synonyme_interet(comptabilite, D) :-
    member(D, [comptabilite, comptabilite_finance, comptabilite_gestion,
               gestion_comptable, expertise_comptable, fiscalite]).
synonyme_interet(banque, D) :-
    member(D, [banque, banque_assurance, analyse_financiere, finance_marche]).
synonyme_interet(marketing, D) :-
    member(D, [marketing, marketing_luxe, commerce_distribution]).
synonyme_interet(commerce_international, D) :-
    member(D, [commerce_international, logistique_internationale]).
synonyme_interet(gestion_entreprise, D) :-
    member(D, [gestion_entreprise, gestion_entreprises, gestion_pme,
               gestion_strategique, gestion_achat, management,
               business_administration, conseil_strategique,
               ressources_humaines, developpement_durable]).

synonyme_interet(droit_affaires, D) :-
    member(D, [juriste_entreprise, avocat, contentieux, notariat]).
synonyme_interet(justice, D) :-
    member(D, [magistrature, avocat, notariat, contentieux,
               administration_publique]).
synonyme_interet(diplomatie, D) :-
    member(D, [diplomatie, relations_internationales, international_relations,
               administration_publique]).
synonyme_interet(relations_internationales, D) :-
    member(D, [relations_internationales, international_relations, diplomatie,
               ong]).
synonyme_interet(journalisme, D) :-
    member(D, [journalisme, medias, medias_numeriques, redaction]).
synonyme_interet(communication, D) :-
    member(D, [communication, relations_publiques, edition, medias,
               medias_numeriques, redaction]).
synonyme_interet(traduction, D) :-
    member(D, [traduction, redaction]).
synonyme_interet(tourisme, D) :-
    member(D, [management_touristique, direction_hoteliere, gestion_tourisme,
               evenementiel]).

synonyme_interet(enseignement, D) :-
    member(D, [enseignement_primaire, enseignement_secondaire, enseignement_superieur,
               enseignement_francais, enseignement_anglais, enseignement_langues,
               enseignement_lettres, enseignement_maths, enseignement_philosophie,
               enseignement_sciences, professeur_arabe, professeur_maths,
               professeur_physique, formation_pedagogique, conseil_pedagogique]).
synonyme_interet(sciences_humaines, D) :-
    member(D, [sociologie, recherche_sociale, patrimoine_culturel, ong]).
synonyme_interet(grandes_ecoles_recherche, D) :-
    member(D, [grandes_ecoles_ingenieur, grandes_ecoles_commerce, encg, iscae,
               recherche, enseignement_superieur, mathematiques_fondamentales]).

synonyme_interet(architecture, D) :-
    member(D, [architecture, architecture_durable, habitat_durable,
               patrimoine_architectural, restauration_patrimoine]).
synonyme_interet(urbanisme, D) :-
    member(D, [urbanisme, amenagement_territoire, paysagisme]).
synonyme_interet(design, D) :-
    member(D, [design_graphique, design_produit, design_interieur,
               design_environnemental, design_artistique, conception_visuelle,
               animation_3d]).
synonyme_interet(arts_graphiques, D) :-
    member(D, [arts_plastiques, peinture, sculpture, design_artistique,
               design_graphique, conception_visuelle, animation_3d]).

synonyme_interet(militaire_marine, D) :-
    member(D, [officier_armee_terre, commandement_militaire, transmission_armee,
               officier_marine_royale, navigation_maritime, genie_maritime]).

correspond_interet(Interet, Debouche) :-
    Interet == Debouche, !.
correspond_interet(Interet, Debouche) :-
    synonyme_interet(Interet, Debouche).

% Compte le nombre d'intérêts distincts de l'élève ayant au moins un débouché correspondant
compter_interets_satisfaits(InteretsEleve, Debouches, NbSatisfaits) :-
    list_to_set(InteretsEleve, InteretsUniques),
    findall(
        Interet,
        (
            member(Interet, InteretsUniques),
            once((member(Debouche, Debouches), correspond_interet(Interet, Debouche)))
        ),
        Satisfaits
    ),
    length(Satisfaits, NbSatisfaits).

% Retourne les débouchés de la formation correspondant aux intérêts (sans doublons)
interets_correspondants(InteretsEleve, Debouches, Communs) :-
    list_to_set(InteretsEleve, InteretsUniques),
    findall(
        Debouche,
        (
            member(Debouche, Debouches),
            once((member(Interet, InteretsUniques), correspond_interet(Interet, Debouche)))
        ),
        Communs
    ).

% --- 4. Calcul du Score d'Adéquation Multi-Critères ---
% Modèle normalisé sur 100 points (sans ScoreStatut redondant, déjà filtré à l'éligibilité) :
% - Affinité débouchés / intérêts : 0 à 40 pts (ratio de couverture + étendue)
% - Positionnement seuil & sélectivité : 0 à 25 pts (courbe continue)
% - Maîtrise des matières clés : 0 à 20 pts (0..20 centré à 10 pts pour 12/20)
% - Adéquation géographique : 0 à 15 pts (toutes les villes acceptées à égalité)

arrondir_1(Val, Arr) :-
    Arr is round(Val * 10) / 10.

arrondir_2(Val, Arr) :-
    Arr is round(Val * 100) / 100.

calculer_score_interets([], _Debouches, 0.0, 0, 0) :- !.
calculer_score_interets(InteretsEleve, Debouches, ScoreInterets, NbSatisfaits, NbTotal) :-
    list_to_set(InteretsEleve, InteretsUniques),
    length(InteretsUniques, NbTotal),
    compter_interets_satisfaits(InteretsUniques, Debouches, NbSatisfaits),
    (NbSatisfaits =:= 0 ->
        ScoreInterets is 0.0
    ;
        Ratio is NbSatisfaits / NbTotal,
        ScoreInterets is min(40.0, Ratio * 28.0 + min(12.0, NbSatisfaits * 4.0))
    ).

calculer_score_interets(InteretsEleve, Debouches, ScoreInterets) :-
    calculer_score_interets(InteretsEleve, Debouches, ScoreInterets, _, _).

calculer_score_seuil(ouvert, _Moyenne, _Seuil, 16.0) :- !.
calculer_score_seuil(_ModeSelection, MoyenneEleve, Seuil, ScoreSeuil) :-
    Diff is MoyenneEleve - Seuil,
    (Diff >= 0.0 ->
        BonusMarge is min(6.0, Diff * 2.4),
        BonusSelectivite is min(4.0, max(0.0, (Seuil - 12.0) * 0.8)),
        ScoreSeuil is min(25.0, 15.0 + BonusMarge + BonusSelectivite)
    ; Diff >= -0.5 ->
        ScoreSeuil is 10.0 + (Diff + 0.5) * 10.0
    ; Diff >= -1.5 ->
        ScoreSeuil is max(2.0, 2.0 + (Diff + 1.5) * 8.0)
    ;
        ScoreSeuil is 0.0
    ).

calculer_score_matieres(Id, MoyenneEleve, NotesEleve, ScoreMatieres, MoyCles, Evaluees, Manquantes) :-
    moyenne_matieres_cles_profil(Id, MoyenneEleve, NotesEleve, MoyCles, Evaluees, Manquantes),
    Brut is max(0.0, min(20.0, 10.0 + (MoyCles - 12.0) * 2.5)),
    % Si aucune matière clé n'est évaluée, plafonner sous la base neutre (<= 9.0)
    % afin qu'une absence d'information ne favorise jamais une filière
    (Evaluees == [] ->
        ScoreMatieres is min(9.0, Brut)
    ;
        ScoreMatieres = Brut
    ).

calculer_score_matieres(Id, MoyenneEleve, NotesEleve, ScoreMatieres) :-
    calculer_score_matieres(Id, MoyenneEleve, NotesEleve, ScoreMatieres, _, _, _).

calculer_score_ville([], _Ville, 10.0, indifferent) :- !.
calculer_score_ville(VillesPref, Ville, 15.0, acceptee) :-
    member(Ville, VillesPref), !.
calculer_score_ville(_VillesPref, _Ville, 3.0, hors_liste).

calculer_score_ville(VillesPref, Ville, ScoreVille) :-
    calculer_score_ville(VillesPref, Ville, ScoreVille, _).

% Calcul détaillé exposant la contribution de chaque critère (40 + 25 + 20 + 15 = 100)
calculer_score_detaille(Id, _BacEleve, MoyenneEleve, NotesEleve, InteretsEleve, VillesPref, _StatutPref, ScoreFinal, Details) :-
    formation(Id, _, _, Ville, _, Seuil, _, ModeSelection, _, Debouches, _, _),
    calculer_score_interets(InteretsEleve, Debouches, ScoreInterets, NbSatisfaits, NbTotal),
    calculer_score_seuil(ModeSelection, MoyenneEleve, Seuil, ScoreSeuil),
    calculer_score_matieres(Id, MoyenneEleve, NotesEleve, ScoreMatieres, MoyCles, Evaluees, Manquantes),
    calculer_score_ville(VillesPref, Ville, ScoreVille, StatutVille),
    ScoreBrut is ScoreInterets + ScoreSeuil + ScoreMatieres + ScoreVille,
    ScoreFinal is max(0.0, min(100.0, ScoreBrut)),
    Diff is MoyenneEleve - Seuil,
    arrondir_1(ScoreInterets, SIntArr),
    arrondir_1(ScoreSeuil, SSeuilArr),
    arrondir_1(ScoreMatieres, SMatArr),
    arrondir_1(ScoreVille, SVilleArr),
    arrondir_2(Diff, DiffArr),
    arrondir_2(MoyCles, MoyClesArr),
    Details = _{
        interets: _{
            score: SIntArr,
            max: 40,
            satisfaits: NbSatisfaits,
            demandes: NbTotal
        },
        academique_seuil: _{
            score: SSeuilArr,
            max: 25,
            diff: DiffArr,
            mode_selection: ModeSelection
        },
        matieres_cles: _{
            score: SMatArr,
            max: 20,
            moyenne_cles: MoyClesArr,
            evaluees: Evaluees,
            manquantes: Manquantes
        },
        ville: _{
            score: SVilleArr,
            max: 15,
            statut: StatutVille
        }
    }.

calculer_score_complet(Id, BacEleve, MoyenneEleve, NotesEleve, InteretsEleve, VillesPref, StatutPref, ScoreFinal) :-
    calculer_score_detaille(Id, BacEleve, MoyenneEleve, NotesEleve, InteretsEleve, VillesPref, StatutPref, ScoreFinal, _).

% Prédicat simplifié compatible avec les tests précédents
calculer_adequation(Id, MoyenneEleve, InteretsEleve, Score) :-
    formation(Id, _, _, _, _, Seuil, _, ModeSelection, _, Debouches, _, _),
    compter_interets_satisfaits(InteretsEleve, Debouches, NbInterets),
    Diff is MoyenneEleve - Seuil,
    % Correction : la sélectivité de la formation valorise le choix si l'élève est admissible
    (ModeSelection == ouvert ->
        BonusNiveau is 4.0
    ;
        BonusNiveau is Seuil * 0.5
    ),
    (Diff >= 0.0 ->
        BonusMarge is min(3.0, Diff)
    ;
        BonusMarge is Diff * 2.0
    ),
    Score is BonusNiveau + BonusMarge + (NbInterets * 4.0).

% --- 5. Classification des Recommandations ---
% Les catégories sont mutuellement exclusives : 'Sûr', 'Réaliste', 'Ambitieux', 'Hors portée'

classer_formation(Id, MoyenneEleve, Categorie) :-
    formation(Id, _, Type, _, _, Seuil, _, ModeSelection, _, _, _, _),
    evaluer_categorie(ModeSelection, Type, MoyenneEleve, Seuil, Categorie).

% 1. Choix SÛR :
% - Toutes les filières à accès ouvert (FSJES, FLSH, FS ouvertes)
% - OU filières professionnalisantes courtes (OFPPT, BTS, EST, ESEF) hors concours avec moyenne >= seuil + 0.5
% - OU filières sélectives non ultra-sélectives hors concours avec très large marge (Diff >= 2.5)
evaluer_categorie(ouvert, _, _, _, 'Sûr') :- !.

evaluer_categorie(ModeSelection, Type, MoyenneEleve, Seuil, 'Sûr') :-
    ModeSelection \== concours,
    member(Type, [formation_professionnelle, technique, education]),
    MoyenneEleve >= (Seuil + 0.5), !.

evaluer_categorie(ModeSelection, Type, MoyenneEleve, Seuil, 'Sûr') :-
    ModeSelection \== concours,
    \+ member(Type, [prepa, medecine, dentaire, architecture, militaire, marine, polytechnique]),
    Diff is MoyenneEleve - Seuil,
    Diff >= 2.5, !.

% 2. Choix AMBITIEUX :
% - Filières sur concours ou très sélectives dans la fenêtre d'éligibilité (Diff >= -1.5)
% - OU moyenne proche ou en légère tolérance négative sous le seuil (Diff in [-1.5, +0.8[)
evaluer_categorie(ModeSelection, Type, MoyenneEleve, Seuil, 'Ambitieux') :-
    (ModeSelection == concours ; member(Type, [prepa, medecine, dentaire, architecture, militaire, marine, polytechnique])),
    MoyenneEleve >= (Seuil - 1.5),
    ModeSelection \== ouvert, !.

evaluer_categorie(_, _, MoyenneEleve, Seuil, 'Ambitieux') :-
    Diff is MoyenneEleve - Seuil,
    Diff >= -1.5,
    Diff < 0.8, !.

% 3. Choix RÉALISTE :
% - Moyenne confortable par rapport au seuil (Diff >= 0.8) sans être classé d'office en sûr
evaluer_categorie(_, _, MoyenneEleve, Seuil, 'Réaliste') :-
    Diff is MoyenneEleve - Seuil,
    Diff >= 0.8, !.

% 4. Cas où la moyenne est inférieure au plancher d'éligibilité (-1.5 pt sous le seuil)
evaluer_categorie(_, _, MoyenneEleve, Seuil, 'Hors portée') :-
    Diff is MoyenneEleve - Seuil,
    Diff < -1.5.

% --- 6. Alternatives de Repli Pédagogiques (Non Circulaires) ---
% Propose un plan B réaliste et distinct de la filière évaluée, couvrant les 33 types du CSV.
suggerer_repli(Type, Alternative) :-
    (member(Type, [medecine, dentaire]) ->
        Alternative = 'ISPITS Paramédical ou Faculté des Sciences (Filière SVI Biologie)'
    ; Type == paramedical ->
        Alternative = 'Faculté des Sciences (Filière SVI Biologie) ou Formation Santé OFPPT'
    ; Type == agronomie ->
        Alternative = 'FST (Biologie / Agroalimentaire), EST Agroalimentaire ou Faculté des Sciences (SVI)'
    ; member(Type, [ecole_ingenieur, prepa, polytechnique, telecom, aeronautique,
                    informatique, intelligence_artificielle, science_donnees,
                    statistique, ingenierie, textile]) ->
        Alternative = 'Faculté des Sciences et Techniques (FST MIPC/GEGM) ou EST (Génie Informatique / Électrique)'
    ; Type == science_technique ->
        Alternative = 'Faculté des Sciences (FS : SMI / SMA / SMP) ou EST / BTS Technique'
    ; Type == technique ->
        Alternative = 'ISTA / OFPPT (Technicien Spécialisé) ou Licence Universitaire (FS / FSJES)'
    ; Type == universite_sciences ->
        Alternative = 'ISTA / OFPPT (Développement Digital / Réseaux) ou Licence Professionnelle'
    ; Type == formation_professionnelle ->
        Alternative = 'Licence Universitaire (FS / FSJES / FLSH) ou BTS / EST selon le dossier'
    ; Type == commerce ->
        Alternative = 'EST (Techniques de Management / Gestion) ou FSJES Économie-Gestion'
    ; Type == economie ->
        Alternative = 'EST (Techniques de Management) ou BTS Comptabilité & Gestion'
    ; Type == droit ->
        Alternative = 'ISTA Gestion & Administration ou Licence Sciences Humaines (FLSH)'
    ; Type == architecture ->
        Alternative = 'ENSAD Casablanca (Design), BTS Bâtiment ou Génie Civil en FST'
    ; Type == design ->
        Alternative = 'INBA Tétouan (Beaux-Arts), BTS Design / Multimédia ou ISTA Infographie'
    ; Type == arts_plastiques ->
        Alternative = 'ENSAD Casablanca (Design) ou Médiation Culturelle en FLSH'
    ; Type == journalisme ->
        Alternative = 'FLSH (Communication / Études Françaises) ou Licence Sciences Politiques / Droit'
    ; Type == lettres_sciences_humaines ->
        Alternative = 'ESEF (Métiers de l\'Éducation), ISITT Tourisme ou ISTA Gestion'
    ; member(Type, [education, enseignement]) ->
        Alternative = 'Licence disciplinaire (FS / FLSH) suivie du Master des Métiers de l\'Éducation'
    ; Type == tourisme ->
        Alternative = 'ISTA / EST Gestion Hôtelière & Tourisme ou FLSH (Langues Étrangères)'
    ; member(Type, [militaire, marine]) ->
        Alternative = 'CPGE / École d\'Ingénieurs (ENSA / ENSAM), FST ou EST Technique'
    ; Type == pluridisciplinaire ->
        Alternative = 'UIR, ENCG ou FST selon la spécialité visée (Informatique, Commerce ou Relations Internationales)'
    ;
        Alternative = 'Formation Technicien Spécialisé (OFPPT / EST) ou Licence Universitaire adaptée'
    ).

% Variante contextuelle tenant compte de la série du Bac et évitant toute auto-référence
suggerer_repli_contextuel(Id, BacEleve, Alternative) :-
    formation(Id, _, Type, _, _, _, _, _, _, _, _, _),
    (Type == architecture, \+ member(BacEleve, [sm, spc, svt, ste, stm]) ->
        Alternative = 'ENSAD Casablanca (Design) ou INBA Tétouan (Beaux-Arts)'
    ; Type == commerce, \+ member(BacEleve, [eco, tgc, sm, spc]) ->
        Alternative = 'BTS / ISTA Gestion des Entreprises ou Licence en Sciences Humaines / Droit'
    ;
        suggerer_repli(Type, Alternative)
    ).

% --- 7. Moteur d'Explication Détaillé (XAI) & Diagnostic d'Inéligibilité ---

% Trace symbolique des règles appliquées pour une formation recommandée
expliquer_recommandation_regles(Id, BacEleve, MoyenneEleve, NotesEleve, InteretsEleve, VillesPref, Regles) :-
    formation(Id, _, _Type, Ville, BacsAcceptes, Seuil, _, ModeSelection, Duree, _Debouches, Statut, Frais),
    classer_formation(Id, MoyenneEleve, Cat),
    calculer_score_detaille(Id, BacEleve, MoyenneEleve, NotesEleve, InteretsEleve, VillesPref, Statut, _, Details),
    % 1. Règle Bac
    (member(BacEleve, BacsAcceptes) ->
        format(atom(RegleBac), 'Éligibilité Bac : série ~w explicitement acceptée.', [BacEleve])
    ;
        format(atom(RegleBac), 'Éligibilité Bac : filière ouverte à toutes les séries (dont ~w).', [BacEleve])
    ),
    % 2. Règle Seuil / Catégorie
    Diff is MoyenneEleve - Seuil,
    (ModeSelection == ouvert ->
        format(atom(RegleSeuil), 'Admission : accès ouvert sans seuil éliminatoire (catégorie ~w).', [Cat])
    ; Diff >= 0.0 ->
        format(atom(RegleSeuil), 'Admission (~w) : moyenne ~2f/20 >= seuil indicatif ~1f/20 (+~2f pts).', [Cat, MoyenneEleve, Seuil, Diff])
    ;
        format(atom(RegleSeuil), 'Admission (~w) : moyenne ~2f/20 dans la marge de tolérance sous ~1f/20 (~2f pts).', [Cat, MoyenneEleve, Seuil, Diff])
    ),
    % 3. Règle Intérêts
    NbSat = Details.interets.satisfaits,
    NbDem = Details.interets.demandes,
    SInt = Details.interets.score,
    (NbDem =:= 0 ->
        RegleInt = 'Intérêts : aucun centre d\'intérêt spécifié (0/40 pts).'
    ; NbSat > 0 ->
        format(atom(RegleInt), 'Intérêts : ~w/~w intérêt(s) aligné(s) avec les débouchés (~w/40 pts).', [NbSat, NbDem, SInt])
    ;
        format(atom(RegleInt), 'Intérêts : aucun débouché correspondant aux ~w intérêt(s) saisi(s) (0/40 pts).', [NbDem])
    ),
    % 4. Règle Matières Clés
    Eval = Details.matieres_cles.evaluees,
    Manq = Details.matieres_cles.manquantes,
    SMat = Details.matieres_cles.score,
    MoyC = Details.matieres_cles.moyenne_cles,
    (Eval \= [] ->
        (Manq == [] ->
            format(atom(RegleMat), 'Matières clés : ~2f/20 sur ~w (~w/20 pts).', [MoyC, Eval, SMat])
        ;
            format(atom(RegleMat), 'Matières clés : ~2f/20 sur ~w ; non renseignées : ~w (~w/20 pts).', [MoyC, Eval, Manq, SMat])
        )
    ;
        format(atom(RegleMat), 'Matières clés : ~w non renseignées ; score plafonné sans bonus (~w/20 pts).', [Manq, SMat])
    ),
    % 5. Règle Géographique
    SVille = Details.ville.score,
    StatVille = Details.ville.statut,
    (StatVille == acceptee ->
        format(atom(RegleVille), 'Localisation : ~w fait partie de vos villes acceptées (~w/15 pts).', [Ville, SVille])
    ; StatVille == indifferent ->
        format(atom(RegleVille), 'Localisation : ~w (aucune ville imposée, ~w/15 pts).', [Ville, SVille])
    ;
        format(atom(RegleVille), 'Localisation : ~w hors villes acceptées, mobilité requise (~w/15 pts).', [Ville, SVille])
    ),
    % 6. Statut, durée & frais
    format(atom(RegleStatut), 'Statut, durée & frais : ~w ans, ~w (~w DH/an), mode ~w.', [Duree, Statut, Frais, ModeSelection]),
    Regles = [RegleBac, RegleSeuil, RegleInt, RegleMat, RegleVille, RegleStatut].

% Diagnostic indépendant de toutes les conditions d'éligibilité pour une formation donnée
% Compatibilité ascendante (/7 sans contrainte de ville/durée, /8 sans contrainte de durée)
diagnostiquer_ineligibilite(Id, BacEleve, MoyenneEleve, BudgetEleve, StatutPref, EstEligible, Raisons) :-
    diagnostiquer_ineligibilite(Id, BacEleve, MoyenneEleve, [], BudgetEleve, StatutPref, indifferent, EstEligible, Raisons).

diagnostiquer_ineligibilite(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, EstEligible, Raisons) :-
    diagnostiquer_ineligibilite(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, indifferent, EstEligible, Raisons).

diagnostiquer_ineligibilite(Id, _BacEleve, _MoyenneEleve, _VillesPref, _BudgetEleve, _StatutPref, _DureePref, false, [_{critere: id_inconnu, message: 'Formation introuvable dans la base de connaissances.'}]) :-
    \+ formation(Id, _, _, _, _, _, _, _, _, _, _, _), !.

diagnostiquer_ineligibilite(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, DureePref, EstEligible, Raisons) :-
    formation(Id, _Nom, _Type, Ville, BacsAcceptes, Seuil, _, ModeSelection, Duree, _, Statut, Frais),
    % 1. Bac
    ((member(BacEleve, BacsAcceptes) ; member(toutes, BacsAcceptes)) ->
        R1 = []
    ;
        atomic_list_concat(BacsAcceptes, ', ', BacsTxt),
        format(atom(MsgBac), 'Série ~w non acceptée (séries admises : ~w).', [BacEleve, BacsTxt]),
        R1 = [_{critere: bac, valeur_eleve: BacEleve, requis: BacsAcceptes, message: MsgBac}]
    ),
    % 2. Ville (contrainte stricte si VillesPref non vide)
    (est_eligible_ville(Ville, VillesPref) ->
        R2 = []
    ;
        atomic_list_concat(VillesPref, ', ', VillesTxt),
        format(atom(MsgVille), 'Ville (~w) hors des villes sélectionnées (~w).', [Ville, VillesTxt]),
        R2 = [_{critere: ville, ville_formation: Ville, villes_selectionnees: VillesPref, message: MsgVille}]
    ),
    % 3. Budget
    (BudgetEleve >= Frais ->
        R3 = []
    ;
        Manque is Frais - BudgetEleve,
        format(atom(MsgBudget), 'Frais annuels (~w DH) supérieurs au budget (~w DH, écart : ~w DH).', [Frais, BudgetEleve, Manque]),
        R3 = [_{critere: budget, frais: Frais, budget: BudgetEleve, manquant: Manque, message: MsgBudget}]
    ),
    % 4. Statut juridique
    ((StatutPref == indifferent ; StatutPref == tout ; Statut == StatutPref) ->
        R4 = []
    ;
        format(atom(MsgStatut), 'Statut ~w incompatible avec la préférence (~w).', [Statut, StatutPref]),
        R4 = [_{critere: statut, statut_formation: Statut, preference: StatutPref, message: MsgStatut}]
    ),
    % 5. Durée d'études souhaitée
    (est_eligible_duree(Duree, DureePref) ->
        R5 = []
    ;
        format(atom(MsgDuree), 'Durée des études (~w ans) incompatible avec la préférence (~w).', [Duree, DureePref]),
        R5 = [_{critere: duree, duree_formation: Duree, preference: DureePref, message: MsgDuree}]
    ),
    % 6. Seuil minimal (-1.5 sous le seuil indicatif)
    (ModeSelection == ouvert ->
        R6 = []
    ; MoyenneEleve >= (Seuil - 1.5) ->
        R6 = []
    ;
        Plancher is Seuil - 1.5,
        Ecart is Seuil - MoyenneEleve,
        arrondir_2(Ecart, EcartArr),
        format(atom(MsgSeuil), 'Moyenne (~2f/20) sous le plancher d\'admissibilité (~2f/20, écart de ~2f pts par rapport au seuil indicatif ~1f/20).', [MoyenneEleve, Plancher, Ecart, Seuil]),
        R6 = [_{critere: seuil, moyenne: MoyenneEleve, seuil: Seuil, plancher: Plancher, ecart: EcartArr, message: MsgSeuil}]
    ),
    append([R1, R2, R3, R4, R5, R6], Raisons),
    (Raisons == [] -> EstEligible = true ; EstEligible = false).

diagnostiquer_json(Id, BacEleve, MoyenneEleve, BudgetEleve, StatutPref) :-
    diagnostiquer_json(Id, BacEleve, MoyenneEleve, [], BudgetEleve, StatutPref, indifferent).

diagnostiquer_json(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref) :-
    diagnostiquer_json(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, indifferent).

diagnostiquer_json(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, DureePref) :-
    diagnostiquer_ineligibilite(Id, BacEleve, MoyenneEleve, VillesPref, BudgetEleve, StatutPref, DureePref, EstEligible, Raisons),
    (formation(Id, Nom, Type, Ville, _, Seuil, _, ModeSelection, Duree, _, Statut, Frais) ->
        classer_formation(Id, MoyenneEleve, Cat),
        Out = _{
            id: Id,
            nom: Nom,
            type: Type,
            ville: Ville,
            duree: Duree,
            statut: Statut,
            frais: Frais,
            seuil: Seuil,
            mode_selection: ModeSelection,
            eligible: EstEligible,
            categorie: Cat,
            raisons: Raisons
        }
    ;
        Out = _{
            id: Id,
            eligible: false,
            raisons: Raisons
        }
    ),
    json_write_dict(current_output, Out).

% Justifie la recommandation avec les points forts, risques, villes, scores et alternatives
expliquer_detail(Id, BacEleve, MoyenneEleve, NotesEleve, InteretsEleve, VillesPref) :-
    formation(Id, Nom, _Type, Ville, _, Seuil, _, ModeSelection, Duree, Debouches, Statut, Frais),
    classer_formation(Id, MoyenneEleve, Cat),
    calculer_score_detaille(Id, BacEleve, MoyenneEleve, NotesEleve, InteretsEleve, VillesPref, Statut, ScoreTotal, Details),
    arrondir_1(ScoreTotal, ScoreArr),
    format('======================================================================~n'),
    format('  RECOMMANDATION : ~w [Statut: ~w | ~w ans | Frais: ~w DH]~n', [Nom, Statut, Duree, Frais]),
    format('  Profil de sélection : Catégorie [~w] | Mode d\'admission : ~w~n', [Cat, ModeSelection]),
    format('  Décomposition (~1f/100) : Intérêts ~w/40 | Seuil ~w/25 | Matières ~w/20 | Ville ~w/15~n',
           [ScoreArr, Details.interets.score, Details.academique_seuil.score, Details.matieres_cles.score, Details.ville.score]),
    format('======================================================================~n'),
    % 1. Bac
    format('  [+] Baccalauréat : Votre série (~w) est parfaitement éligible.~n', [BacEleve]),
    % 2. Moyenne et seuil
    Diff is MoyenneEleve - Seuil,
    (ModeSelection == ouvert ->
        format('  [+] Admission : Accès ouvert sans seuil éliminatoire (Seuil indicatif : ~1f/20).~n', [Seuil])
    ; Diff >= 0.0 ->
        format('  [+] Moyenne générale : ~2f/20 dépasse le seuil indicatif (~1f/20) de +~2f pts.~n', [MoyenneEleve, Seuil, Diff])
    ;
        format('  [!] Attention seuil : Moyenne (~2f/20) légèrement inférieure au seuil indicatif (~1f/20, écart: ~2f pts).~n', [MoyenneEleve, Seuil, Diff])
    ),
    % 3. Centres d'intérêt
    interets_correspondants(InteretsEleve, Debouches, InteretsCommuns),
    (InteretsCommuns \= [] ->
        format('  [+] Débouchés & Passion : En phase avec vos centres d\'intérêt : ~w.~n', [InteretsCommuns])
    ;
        format('  [*] Débouchés : Filière offrant des perspectives en : ~w.~n', [Debouches])
    ),
    % 4. Points forts et matières manquantes
    findall(M-N, matiere_forte(Id, NotesEleve, M, N), Fortes),
    (Fortes \= [] ->
        format('  [+] Points forts : Excellentes notes dans les matières clés : ~w.~n', [Fortes])
    ; true),
    (Details.matieres_cles.manquantes \= [] ->
        format('  [*] Matières clés non renseignées : ~w.~n', [Details.matieres_cles.manquantes])
    ; true),
    % 5. Alertes sur les matières clés faibles (< 12)
    findall(M-N, matiere_faible(Id, NotesEleve, M, N), Faibles),
    (Faibles \= [] ->
        format('  [!] Alerte risque : Notes fragiles dans des matières clés de la filière : ~w.~n', [Faibles])
    ; true),
    % 6. Ville (toutes les villes acceptées sont traitées de manière uniforme)
    (VillesPref \= [] ->
        (member(Ville, VillesPref) ->
            format('  [+] Ville : Située dans vos villes acceptées (~w).~n', [Ville])
        ;
            format('  [!] Mobilité : Établissement situé à ~w (en dehors de vos villes acceptées).~n', [Ville])
        )
    ;
        format('  [*] Localisation : ~w.~n', [Ville])
    ),
    % 7. Concours / Sélectivité
    (ModeSelection == concours ->
        format('  [!] Épreuve : Présélection + Concours écrit/oral éliminatoire.~n', [])
    ; true),
    % 8. Alternative de repli
    suggerer_repli_contextuel(Id, BacEleve, Repli),
    format('  [->] Option de repli conseillée en cas d\'imprévu : ~w.~n~n', [Repli]).

% Compatibilité avec l'ancien prédicat expliquer/4
expliquer(Id, BacEleve, MoyenneEleve, NotesEleve) :-
    expliquer_detail(Id, BacEleve, MoyenneEleve, NotesEleve, [], []).

% --- 8. Prédicat de Recommandation TOP N ---
% Calcule et classe toutes les formations admissibles pour le profil courant ou donné

obtenir_recommandations(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, TopN, Resultats) :-
    obtenir_recommandations(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, indifferent, TopN, Resultats).

obtenir_recommandations(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, DureePref, TopN, Resultats) :-
    findall(
        score_formation(Score, Id, Nom, Categorie),
        (
            formation(Id, Nom, _, _, _, _, _, _, _, _, _, _),
            est_eligible_profil(Id, Bac, Moyenne, Villes, Budget, Statut, DureePref),
            classer_formation(Id, Moyenne, Categorie),
            Categorie \== 'Hors portée',
            calculer_score_complet(Id, Bac, Moyenne, Notes, Interets, Villes, Statut, Score)
        ),
        ListeScores
    ),
    % Trier par score décroissant
    sort(1, @>=, ListeScores, ScoresTries),
    % Extraire les TopN
    prendre_premiers(TopN, ScoresTries, Resultats).

prendre_premiers(0, _, []) :- !.
prendre_premiers(_, [], []) :- !.
prendre_premiers(N, [H|T], [H|Reste]) :-
    N > 0,
    N1 is N - 1,
    prendre_premiers(N1, T, Reste).

% Afficher le Top N avec explications complètes
recommander_profil(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, TopN) :-
    recommander_profil(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, indifferent, TopN).

recommander_profil(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, DureePref, TopN) :-
    format('~n==============================================================================~n'),
    format('   SYSTÈME EXPERT D\'ORIENTATION POST-BAC : TOP ~w RECOMMANDATIONS~n', [TopN]),
    format('==============================================================================~n'),
    obtenir_recommandations(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, DureePref, TopN, Recommandations),
    (Recommandations == [] ->
        format('Aucune formation ne correspond exactement à vos critères. Essayez d\'élargir votre budget, votre durée ou vos villes.~n')
    ;
        afficher_liste_recommandations(Recommandations, 1, Bac, Moyenne, Notes, Interets, Villes)
    ).

afficher_liste_recommandations([], _, _, _, _, _, _).
afficher_liste_recommandations([score_formation(Score, Id, _Nom, Cat)|Reste], Rang, Bac, Moyenne, Notes, Interets, Villes) :-
    format('~n>>> RANG #~w | Score d\'adéquation : ~1f/100 | Catégorie : [~w] <<<~n', [Rang, Score, Cat]),
    expliquer_detail(Id, Bac, Moyenne, Notes, Interets, Villes),
    RangSuivant is Rang + 1,
    afficher_liste_recommandations(Reste, RangSuivant, Bac, Moyenne, Notes, Interets, Villes).

% Recommandation basée sur le profil dynamique enregistré
recommander(TopN) :-
    profil_courant(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, DureePref), !,
    recommander_profil(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, DureePref, TopN).
recommander(TopN) :-
    profil_courant(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut), !,
    recommander_profil(Bac, Moyenne, Notes, Interets, Villes, Budget, Statut, indifferent, TopN).
recommander(_) :-
    format('Erreur : Aucun profil utilisateur n\'a été défini. Utilisez definir_profil/7, definir_profil/8 ou lancer_conseiller.~n').

% --- 9. Mode Interactif Console (Questionnaire Dynamique) ---
lancer_conseiller :-
    format('~n==============================================================================~n'),
    format(' BIENVENUE DANS LE SYSTEME EXPERT D\'ORIENTATION UNIVERSITAIRE (POST-BAC MAROC)~n'),
    format(' Module : Fondements Avancés de l\'IA | Master IA - S1~n'),
    format('==============================================================================~n~n'),
    
    % Saisie du type de bac
    format('Quel est votre type de baccalauréat ?~n'),
    format('(sm, spc, svt, eco, tgc, ste, stm, lettres, humaines, arts_appliques)~n> '),
    read(Bac),
    
    % Saisie de la moyenne
    format('~nQuelle est votre moyenne générale estimée ou obtenue au Bac (ex: 15.5) ?~n> '),
    read(Moyenne),
    
    % Saisie des notes clés
    format('~nSaisissez vos notes par matière clé sous forme de liste :~n'),
    format('Exemple : [[maths, 16], [physique_chimie, 14], [francais, 13], [anglais, 15]]~n> '),
    read(NotesMatieres),
    
    % Saisie des centres d\'intérêt
    format('~nQuels sont vos centres d\'intérêt professionnels ?~n'),
    format('Exemple : [genie_logiciel, cybersecurite, intelligence_artificielle, finance]~n> '),
    read(Interets),
    
    % Saisie des villes préférées
    format('~nQuelles sont vos villes préférées par ordre de préférence ?~n'),
    format('Exemple : [casablanca, rabat, marrakech] ou [] si indifférent~n> '),
    read(Villes),
    
    % Saisie du budget
    format('~nQuel est votre budget annuel maximal en Dirhams (ex: 0 pour public seul, 50000) ?~n> '),
    read(Budget),
    
    % Saisie de la préférence statut
    format('~nPréférence d\'établissement (public, prive, ou indifferent) ?~n> '),
    read(Statut),

    % Saisie de la durée d\'études souhaitée
    format('~nDurée d\'études souhaitée (indifferent, courte, moyenne, longue, ou max années ex: 3) ?~n> '),
    read(DureePref),
    
    % Enregistrement et génération des recommandations
    definir_profil(Bac, Moyenne, NotesMatieres, Interets, Villes, Budget, Statut, DureePref),
    recommander(5).

% --- 10. Export JSON pour Intégration IHM / Web ---
recommander_json(Bac, Moyenne, NotesMatieres, Interets, Villes, Budget, Statut, TopN) :-
    recommander_json(Bac, Moyenne, NotesMatieres, Interets, Villes, Budget, Statut, indifferent, TopN).

recommander_json(Bac, Moyenne, NotesMatieres, Interets, Villes, Budget, Statut, DureePref, TopN) :-
    obtenir_recommandations(Bac, Moyenne, NotesMatieres, Interets, Villes, Budget, Statut, DureePref, TopN, Recs),
    findall(
        _{
            rang: Rang,
            id: Id,
            nom: Nom,
            score: ScoreArrondi,
            score_details: Details,
            categorie: Cat,
            ville: Ville,
            type: Type,
            duree: Duree,
            statut: StatutEtab,
            frais: Frais,
            seuil: Seuil,
            diff: DiffArr,
            mode_selection: Mode,
            interets_communs: InteretsCommuns,
            points_forts: PointsFortsNoms,
            alertes: AlertesNoms,
            regles_appliquees: Regles,
            repli: Repli
        },
        (
            nth1(Rang, Recs, score_formation(Score, Id, Nom, Cat)),
            formation(Id, Nom, Type, Ville, _, Seuil, _, Mode, Duree, Debouches, StatutEtab, Frais),
            calculer_score_detaille(Id, Bac, Moyenne, NotesMatieres, Interets, Villes, Statut, _, Details),
            expliquer_recommandation_regles(Id, Bac, Moyenne, NotesMatieres, Interets, Villes, Regles),
            interets_correspondants(Interets, Debouches, InteretsCommuns),
            findall(M, (matiere_forte(Id, NotesMatieres, M, _)), PointsFortsNoms),
            findall(M, (matiere_faible(Id, NotesMatieres, M, _)), AlertesNoms),
            Diff is Moyenne - Seuil,
            arrondir_2(Diff, DiffArr),
            suggerer_repli_contextuel(Id, Bac, Repli),
            arrondir_1(Score, ScoreArrondi)
        ),
        Dicts
    ),
    json_write_dict(current_output, Dicts).
