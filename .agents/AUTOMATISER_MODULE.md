# Protocole d'Automatisation de Module dans ProjectQ

Ce document est le **référentiel technique et le cahier de commande d'automatisation haute précision et haute vitesse** pour Antigravity et l'équipe de qualification.

---

## ⚡ Objectifs de Performance & Qualité

- **Vitesse :** Qualification complète d'un parcours sans aller-retour ni tâtonnement.
- **Précision :** Zéro violation du mode strict Playwright (`strict mode violation`).
- **Exhaustivité (« Une étape est une étape ») :** Chaque champ (obligatoire ou contextuel : civilité, indicatif pays, dates, etc.) doit faire l'objet d'une étape de test explicite en base de données.

---

## 📋 1. Modèle de Commande Rapide à envoyer à l'Agent

Pour automatiser un nouveau module sans discussion, envoyez ce bloc dans le chat :

```markdown
!qualif:auto

- Projet : [Code PRJ-XXX] Nom du Projet
- Application : Nom de l'application (URL: https://...)
- Environnement : Recette (URL: https://...)
- Cas de Test : [P1] Intitulé du parcours de bout en bout
- Données de test :
  - Civilité : Monsieur
  - Nom : Traore
  - Prénoms : Aliou (>= 5 lettres)
  - Date de naissance : 15/01/2000
  - Lieu de naissance : Bamako
  - Nationalité : Malienne
  - Indicatif pays : 223
  - Téléphone : 70123456
  - Email : aliou.traore@example.com
```

---

## 🧩 2. Bibliothèque des Motifs UI Standardisés (Design Patterns)

L'application cible reposant sur **Angular + Ng-Zorro + Formly**, les composants UI doivent impérativement être manipulés selon les motifs suivants pour éviter tout échec :

| Type de Composant                     | Comportement Angular / DOM                                              | Sélecteur Playwright Recommandé                                                                                                                                                                                                                            | Action à programmer                                            |
| ------------------------------------- | ----------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| **Bouton / Tuile de choix**           | Classes CSS partagées                                                   | `div.cursor-pointer.bloc_main_background:has-text("Texte")`                                                                                                                                                                                                | `CLICK`                                                        |
| **Bouton Header / CTA**               | Classes génériques                                                      | `button.btn_other_background`                                                                                                                                                                                                                              | `ASSERT_VISIBLE` puis `CLICK`                                  |
| **Radio bouton / Case**               | Multiples inputs avec le même nom                                       | `input[name="choixCompte"] >> nth=0`                                                                                                                                                                                                                       | `CHECK`                                                        |
| **Select simple (`nz-select`)**       | Modale CDK détachée du DOM local                                        | 1. `nz-select:has([id*="civilite"])`<br>2. `.cdk-overlay-container .ant-select-item-option >> nth=0`                                                                                                                                                       | `CLICK`<br>`CLICK`                                             |
| **Select avec recherche (Indicatif)** | Champ de recherche combiné à un menu déroulant                          | 1. `nz-select:has([id*="indicatif_principal"])`<br>2. `.cdk-overlay-container .ant-select-item-option:has-text("223")`                                                                                                                                     | `CLICK`<br>`CLICK`                                             |
| **Champ Texte Standard**              | Validation `minLength` côté Formly                                      | `input[placeholder="Nom"]`<br>`input[placeholder="Prénoms"]` (>= 5 car.)                                                                                                                                                                                   | `FILL`                                                         |
| **Calendrier (`nz-date-picker`)**     | Validation `disabledDate` (âge minimal) & refus du `.fill()` texte brut | **Séquence en 6 sous-étapes :**<br>1. `nz-date-picker`<br>2. `.ant-picker-header-year-btn`<br>3. `.ant-picker-header-super-prev-btn`<br>4. `.ant-picker-header-super-prev-btn`<br>5. `td:has-text("2000")`<br>6. `.ant-picker-cell-in-view:has-text("15")` | `CLICK`<br>`CLICK`<br>`CLICK`<br>`CLICK`<br>`CLICK`<br>`CLICK` |
| **Modale OTP / Popup d'action**       | Fenêtre modale surgissante (`nz-modal`)                                 | 1. `input[placeholder="Code OTP"]`<br>2. `button:has-text("Confirmer")`                                                                                                                                                                                    | `FILL`<br>`CLICK`                                              |

---

## 🚀 3. Optimisation de la Vitesse & Robustesse (Playwright Runner)

Dans le moteur de qualification `runner_service.py` :

1. **Événement de chargement de page :** Toujours privilégier `wait_until='load'` à `networkidle` pour éviter les timeouts artificiels sur les flux vidéo/télémesure en arrière-plan.
2. **Attente dynamique :** Utiliser `page.locator(cible).wait_for(state='visible', timeout=10000)` avant toute action sensible.
3. **Mode Headed vs Headless :**
   - Pour l'inspection et démonstration : `headless=False, slow_mo=300`.
   - Pour les tirs de qualification intensifs / CI-CD : `headless=True, slow_mo=0`.

---

## 🗄️ 4. Automatisation via Script CLI / Spécification JSON

Pour aller encore plus vite, un module peut être instantanément chargé et exécuté via un fichier de spécification JSON :

```bash
python manage.py automatiser_module --spec module_template.json --run
```

### Exemple de structure `module_template.json` :

```json
{
  "code_projet": "PRJ-BDM-01",
  "nom_projet": "BDM Kunkan - Banque Digitale",
  "application": "Portail Public BDM Kunkan",
  "url_base": "https://test.bdmkunkan.ml/public/home",
  "suite": "Suite Ouverture de Compte",
  "cas_de_test": "Ouverture d'un Compte Courant Personne Physique",
  "etapes": [
    {
      "action": "GOTO",
      "cible": "https://test.bdmkunkan.ml/public/home",
      "valeur": ""
    },
    {
      "action": "ASSERT_VISIBLE",
      "cible": "button.btn_other_background",
      "valeur": ""
    },
    { "action": "CLICK", "cible": "button.btn_other_background", "valeur": "" },
    {
      "action": "CLICK",
      "cible": "div.cursor-pointer.bloc_main_background:has-text(\"Ouverture de compte\")",
      "valeur": ""
    },
    {
      "action": "CHECK",
      "cible": "input[name=\"choixCompte\"] >> nth=0",
      "valeur": ""
    },
    { "action": "CLICK", "cible": "nz-select", "valeur": "" },
    {
      "action": "CLICK",
      "cible": ".ant-select-item-option >> nth=0",
      "valeur": ""
    },
    {
      "action": "CLICK",
      "cible": "button:has-text(\"Suivant\")",
      "valeur": ""
    },
    {
      "action": "CLICK",
      "cible": "nz-select:has([id*=\"civilite\"])",
      "valeur": ""
    },
    {
      "action": "CLICK",
      "cible": ".cdk-overlay-container .ant-select-item-option >> nth=0",
      "valeur": ""
    },
    {
      "action": "FILL",
      "cible": "input[placeholder=\"Nom\"]",
      "valeur": "Traore"
    },
    {
      "action": "FILL",
      "cible": "input[placeholder=\"Prénoms\"]",
      "valeur": "Aliou"
    },
    { "action": "CLICK", "cible": "nz-date-picker", "valeur": "" },
    { "action": "CLICK", "cible": ".ant-picker-header-year-btn", "valeur": "" },
    {
      "action": "CLICK",
      "cible": ".ant-picker-header-super-prev-btn",
      "valeur": ""
    },
    {
      "action": "CLICK",
      "cible": ".ant-picker-header-super-prev-btn",
      "valeur": ""
    },
    { "action": "CLICK", "cible": "td:has-text(\"2000\")", "valeur": "" },
    {
      "action": "CLICK",
      "cible": ".ant-picker-cell-in-view:has-text(\"15\")",
      "valeur": ""
    },
    {
      "action": "FILL",
      "cible": "input[placeholder=\"Lieu de naissance\"]",
      "valeur": "Bamako"
    },
    {
      "action": "FILL",
      "cible": "input[placeholder=\"Nationalité\"]",
      "valeur": "Malienne"
    },
    {
      "action": "CLICK",
      "cible": "nz-select:has([id*=\"indicatif_principal\"])",
      "valeur": ""
    },
    {
      "action": "CLICK",
      "cible": ".cdk-overlay-container .ant-select-item-option:has-text(\"223\")",
      "valeur": ""
    },
    {
      "action": "FILL",
      "cible": "input[id*=\"telephone_principal\"]",
      "valeur": "70123456"
    },
    {
      "action": "FILL",
      "cible": "input[placeholder=\"Email\"]",
      "valeur": "aliou.traore@example.com"
    },
    { "action": "CLICK", "cible": "button:has-text(\"Suivant\")", "valeur": "" }
  ]
}
```


---

## 🌐 5. Protocole d'Exploration pour Nouvelles Plateformes

Lors de la découverte d'une nouvelle application ou interface (React, Vue, Web Components, portails bancaires tiers, etc.) :

1. **Détection Rapide de la Stack (10 secondes) :**
   - Identification du framework et de la librairie UI (Material UI, Ant Design, Tailwind, Bootstrap...).
   - Diagnostic immédiat des éléments sensibles (Shadow DOM, modales détachées, iframes, protections anti-bot).

2. **Stratégie de Sélecteurs Universels et Résilients :**
   - **Niveau 1 :** Attributs fonctionnels stables (`input[name="..."]`, `id` métier).
   - **Niveau 2 :** Accessibilité et placeholders (`input[placeholder="..."]`, `[aria-label="..."]`).
   - **Niveau 3 :** Textes visibles stricts (`button:has-text("...")`).
   - **Niveau 4 :** Index Playwright anti-ambiguïté (`>> nth=...`) si multi-occurrences.

3. **Cycle de Qualification Collaboratif :**
   - **Étape 1 (Inspection) :** L'agent explore la page, effectue une capture d'écran et restitue le tableau des sélecteurs CSS découverts.
   - **Étape 2 (Validation) :** L'utilisateur valide les données de test associées.
   - **Étape 3 (Tir) :** Injection en base de données et tir Playwright immédiat avec reporting synthétique.
