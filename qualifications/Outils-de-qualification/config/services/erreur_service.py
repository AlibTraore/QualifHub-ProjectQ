def traduire_erreur_playwright(message: str) -> str:
    """
    Traduit une erreur technique Playwright en un résumé clair en français
    pour les pages de synthèse (/erreurs/, /executions/).
    La trace brute reste visible dans le détail des étapes.
    """
    raw = (message or "").strip()
    if not raw:
        return "Erreur d'exécution non précisée."

    msg = raw.lower()

    if "targetclosederror" in msg or "browser has been closed" in msg or "target page, context or browser has been closed" in msg:
        return "Le navigateur ou l'onglet a été fermé avant la fin de l'action."
    if "strict mode violation" in msg:
        return "Sélecteur ambigu : plusieurs éléments correspondent sur la page."
    if "timeouterror" in msg or "exceeded" in msg or "timeout" in msg:
        return "Délai dépassé : l'élément attendu n'est pas apparu ou n'a pas répondu à temps."
    if "err_connection_refused" in msg or "err_name_not_resolved" in msg or "net::err_" in msg:
        return "Serveur cible inaccessible : vérifiez l'URL ou la disponibilité de l'application."
    if "assertionerror" in msg:
        return raw.replace("AssertionError:", "").strip() or "Une vérification (assertion) a échoué."
    if "valueerror" in msg:
        return raw.replace("ValueError:", "").strip() or "Paramètre d'étape invalide."

    return "Erreur technique lors de l'exécution de l'étape."
