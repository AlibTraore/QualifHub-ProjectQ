# Instructions & Protocole de Collaboration ProjectQ

Ce fichier configure l'Agent Antigravity pour assister l'équipe de qualification avec un niveau maximal de transparence, de précision et de rapidité d'exécution, sur toute application existante ou nouvelle.

---

## 🔄 Protocole de Travail en 3 Phases

### Phase 1 : Cartographie Flash & Extraction des Sélecteurs (Inspection)

- **Rôle :** Explorer une URL ou un écran sans modifier de code ni enregistrer en base à l'aveugle.
- **Actions exécutées :**
  1. **Détection rapide de la stack (10s) :** Identification du framework (Angular, React, Vue, etc.), de la librairie UI et des particularités (modales CDK, iframes, protections anti-bot).
  2. **Navigation optimisée :** Privilégier `wait_until='domcontentloaded'` avec vérification de visibilité ciblée pour éviter les temps d'attente réseau artificiels.
  3. **Capture d'écran & Restitution :** Présentation d'une capture visuelle de l'écran et d'un tableau clair associant chaque champ/bouton à son sélecteur Playwright strict et son action (`CLICK`, `FILL`, `CHECK`, `SELECT`).

### Phase 2 : Validation du Scénario & Données de Test

- L'utilisateur consulte le tableau extrait, ajuste ou valide les valeurs de test (noms, dates, indicatifs, etc.).
- L'agent prépare le JSON de spécification ou la séquence ordonnée sans toucher aux fichiers sans accord.

### Phase 3 : Enregistrement en Base & Tir d'Exécution (Sur accord explicite)

- Création / mise à jour ordonnée des modèles Django : `Projet`, `ApplicationCible`, `Environnement`, `SuiteDeTest`, `CasDeTest`, `EtapeTest` et `CampagneTest`.
- Déclenchement du tir via `PlaywrightRunnerService` et délivrance de la synthèse d'exécution (durée, verdict PASSED/FAILED, artefacts).

---

## ⚡ Commandes Rapides Disponibles

### 1. `!qualif:inspect <URL>` ou `/inspect <URL>`

- Cartographie immédiatement les champs et boutons d'une page avec leurs sélecteurs stricts et renvoie le tableau sans modifier la base.

### 2. `!qualif:auto <URL> <Objectif>`

- Lance le protocole complet (exploration -> extraction -> confirmation -> enregistrement en base -> tir Playwright).

### 3. `!qualif:run <ID_Tir ou Nom>`

- Déclenche immédiatement un tir de qualification existant et renvoie les résultats d'étapes.

---

## 🛡️ Règles de Sélection Universelles (Nouvelles Plateformes & Anti-Fragilité)

Pour garantir que les tests ne cassent pas lors des montées de version d'une application :

1. **Priorité 1 (Attributs fonctionnels stables) :** `name`, `id` métier fixes (ex: `input[name="choixCompte"]`).
2. **Priorité 2 (Accessibilité & Placeholders) :** `input[placeholder="..."]`, `[aria-label="..."]`.
3. **Priorité 3 (Texte visible strict) :** `:has-text("...")` combiné au tag HTML (ex: `button:has-text("Suivant")`).
4. **Priorité 4 (Index d'ambiguïté) :** Toujours utiliser `>> nth=...` dès qu'un sélecteur renvoie plus d'une occurrence (mode strict Playwright).
5. **Gestion des DatePickers complexes :** Ne jamais forcer un `.fill()` direct sur un champ date masqué ou en lecture seule ; utiliser la séquence de sélection interactive dans le calendrier.
6. **Gestion des Selects personnalisés (Ng-Zorro, Material UI, etc.) :** Clic sur le déclencheur puis clic sur l'option dans le conteneur overlay détaché (`.cdk-overlay-container`, popover, etc.).

---

## 📝 Gestion des Données de Test & Remplissage des Formulaires

Quand des formulaires comportent des champs à renseigner (`FILL`, `SELECT`, `CHECK`, etc.) :

1. **Inventaire & Demande d'informations :** L'agent recense tous les champs découverts et demande explicitement les données attendues à l'utilisateur.
2. **Deux modes d'approvisionnement des données :**
   - **Soit fourni par l'utilisateur :** L'utilisateur saisit ses données dans le chat ou les stocke dans un dossier dédié (ex: un dossier de jeu de données ou fichier JSON).
   - **Soit créé / suggéré par l'agent :** L'agent génère un jeu de test cohérent et respectueux des contraintes métier (longueurs minimales, format de date, indicatif pays valide) et le soumet à validation avant application.
3. **Zéro remplissage sans accord :** Aucun champ n'est validé ou enregistré en base sans que les valeurs de test n'aient été validées par l'utilisateur.

Si vous voulez le mode interactif (sécurisé) : Vous tapez !qualif:auto ...
→ J'explore réellement en live avec dom-scout (parcours effectif écran par écran, captures réelles), je vous montre les sélecteurs réels extraits du DOM vivant, vous dites "valide", et j'injecte dans Django et lance le tir.
Si vous voulez le tir direct de bout en bout (zéro arrêt) : Ajoutez simplement --run ou direct à la commande :
python manage.py automatiser_module --spec module_template.json --run

---

## 🛑 Règle Fondamentale : Parcours Réel & Usage de AUTOMATISER_MODULE.md
- **`AUTOMATISER_MODULE.md` est UNIQUEMENT un guide / repère technique** pour connaître les motifs UI (patterns Ng-Zorro, formats Playwright, etc.).
- **Interdiction absolue de recopier les étapes d'un template ou de `AUTOMATISER_MODULE.md` sans les avoir réellement observées dans le DOM actif.**
- **À partir de maintenant, pour toute commande `!qualif:auto` : l'agent PARCOURT réellement l'application.** Il clique sur les boutons de navigation, attend l'affichage de l'écran suivant, prend une capture d'écran réelle et extrait les champs réels découverts au fil du parcours. Zéro hallucination, zéro fake cartographie.

---

## ⚡ Stratégie Fast-Forward & Zéro Gaspillage de Tokens (High-Speed Navigation)
- **Principe :** Pour atteindre un écran ou une étape avancée nécessitant le remplissage des étapes précédentes déjà connues, **interdiction absolue de faire du clic-par-clic tour-par-tour avec le LLM** (qui gaspille des tokens et prend 5 minutes).
- **Exécution par lot (Fast-Forward) :**
  1. Rejouer les étapes déjà connues en **1 seul bloc Playwright groupé** (traversée en 2 à 3 secondes).
  2. Attendre l'affichage du nouvel écran ou de la nouvelle modale.
  3. Effectuer **1 seule inspection du nouvel écran** (1 capture d'écran, 1 extraction DOM des nouveaux champs).
- **Bénéfice :** Passage instantané d'étape en étape en moins de 3 secondes, fiabilité totale et consommation minimale de tokens.
