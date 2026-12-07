from collections import OrderedDict


def analyser_prerequis(cas_list):
    """
    Analyse une séquence ordonnée de CasDeTest pour détecter :
    - les pré-requis (directs ou transitifs) absents de la sélection,
    - les couples (cas, prerequis_manquant) explicatifs,
    - un ordre d'exécution résolu plaçant automatiquement les pré-requis avant leurs dépendants.
    """
    cas_ordonnes = list(cas_list)
    ids_selection = {c.id for c in cas_ordonnes}
    manquants_map = OrderedDict()
    details = []

    for cas in cas_ordonnes:
        chaine = cas.get_chaine_prerequis()
        for prereq in chaine:
            if prereq.id not in ids_selection:
                if prereq.id not in manquants_map:
                    manquants_map[prereq.id] = prereq
                details.append({"cas": cas, "prerequis": prereq})

    ordre_complet = _ordonner_topologiquement(cas_ordonnes, inclure_manquants=True)
    ordre_selection = _ordonner_topologiquement(cas_ordonnes, inclure_manquants=False)

    return {
        "manquants": list(manquants_map.values()),
        "details": details,
        "ordre_complet": ordre_complet,
        "ordre_selection": ordre_selection,
        "a_des_manquants": bool(manquants_map),
    }


def resoudre_ordre_avec_prerequis(cas_list, inclure_manquants=False):
    """
    Retourne une liste ordonnée de CasDeTest garantissant que tout pré-requis
    (inclus dans la sélection, ou ajouté si inclure_manquants=True) précède
    les cas qui en dépendent, tout en préservant l'ordre initial choisi par l'utilisateur.
    """
    return _ordonner_topologiquement(list(cas_list), inclure_manquants=inclure_manquants)


def _ordonner_topologiquement(cas_ordonnes, inclure_manquants=False):
    ids_selection = {c.id for c in cas_ordonnes}
    resultat = []
    ajoutes = set()

    def visiter(cas, pile):
        if cas.id in ajoutes or cas.id in pile:
            return
        pile.add(cas.id)
        if cas.prerequis_id and cas.prerequis:
            prereq = cas.prerequis
            if inclure_manquants or prereq.id in ids_selection:
                visiter(prereq, pile)
        pile.remove(cas.id)
        if cas.id not in ajoutes:
            ajoutes.add(cas.id)
            resultat.append(cas)

    for cas in cas_ordonnes:
        visiter(cas, set())

    return resultat
