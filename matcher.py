"""
matcher.py — Scoring local des offres sans LLM.

Score basé sur :
- Correspondance titre ↔ titres cibles
- Mots-clés de compétences dans la description
- Localisation
- Exclusions (score = 0 si match)
"""

import re


def scorer_offre(offre, config):
    """Calcule un score de pertinence pour une offre (0-100)."""
    score = 0
    details = []
    titre = offre.get("titre", "").lower()
    description = offre.get("description", "").lower()
    localisation = offre.get("localisation", "").lower()
    texte_complet = f"{titre} {description} {localisation}"

    # Exclusions — score 0 immédiat
    for excl in config.get("exclusions", []):
        if excl.lower() in titre:
            return 0, [f"EXCLU: '{excl}' dans le titre"]

    # 1. Correspondance titre (max 30 pts)
    titres_cibles = config.get("titres_cibles", [])
    meilleur_match_titre = 0
    for t in titres_cibles:
        t_lower = t.lower()
        if t_lower in titre:
            longueur_ratio = len(t_lower) / max(len(titre), 1)
            pts = min(30, int(15 + 15 * longueur_ratio))
            if pts > meilleur_match_titre:
                meilleur_match_titre = pts
                details.append(f"Titre: '{t}' (+{pts})")
    score += meilleur_match_titre

    # 2. Compétences fortes (max 25 pts)
    fortes = config.get("competences", {}).get("fortes", [])
    pts_fortes = 0
    for mot in fortes:
        if mot.lower() in texte_complet:
            pts_fortes += 3
            details.append(f"Compétence forte: '{mot}' (+3)")
    score += min(25, pts_fortes)

    # 3. Compétences moyennes (max 15 pts)
    moyennes = config.get("competences", {}).get("moyennes", [])
    pts_moy = 0
    for mot in moyennes:
        if mot.lower() in texte_complet:
            pts_moy += 2
            details.append(f"Compétence moyenne: '{mot}' (+2)")
    score += min(15, pts_moy)

    # 4. Compétences bonus (max 10 pts)
    bonus = config.get("competences", {}).get("bonus", [])
    pts_bonus = 0
    for mot in bonus:
        if mot.lower() in texte_complet:
            pts_bonus += 1
            details.append(f"Bonus: '{mot}' (+1)")
    score += min(10, pts_bonus)

    # 5. Localisation (max 20 pts)
    locs = config.get("localisations", {})
    loc_score = 0
    for loc in locs.get("prioritaires", []):
        if loc.lower() in texte_complet:
            loc_score = max(loc_score, 20)
            details.append(f"Localisation prioritaire: '{loc}' (+20)")
            break
    if loc_score == 0:
        for loc in locs.get("acceptees", []):
            if loc.lower() in texte_complet:
                loc_score = max(loc_score, 12)
                details.append(f"Localisation acceptée: '{loc}' (+12)")
                break
    if loc_score == 0:
        for loc in locs.get("tolérées", []):
            if loc.lower() in texte_complet:
                loc_score = max(loc_score, 5)
                details.append(f"Localisation tolérée: '{loc}' (+5)")
                break
    score += loc_score

    return min(100, score), details


def filtrer_et_trier(offres, config):
    """Score, filtre et trie les offres par pertinence décroissante."""
    score_min = config.get("parametres", {}).get("score_minimum", 5)
    resultats = []

    for offre in offres:
        score, details = scorer_offre(offre, config)
        if score >= score_min:
            offre["score"] = score
            offre["score_details"] = details
            resultats.append(offre)

    resultats.sort(key=lambda o: o["score"], reverse=True)
    return resultats


def generer_rapport_txt(offres, chemin_sortie):
    """Génère un fichier txt avec les offres triées par score."""
    lignes = []
    lignes.append("=" * 70)
    lignes.append(f"  OFFRES D'EMPLOI — {len(offres)} résultats")
    lignes.append(f"  Généré le {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lignes.append("=" * 70)
    lignes.append("")

    for i, offre in enumerate(offres, 1):
        score = offre.get("score", 0)
        etoiles = "★" * (score // 20) + "☆" * (5 - score // 20)
        lignes.append(f"{'─' * 70}")
        lignes.append(f"#{i:03d} | Score: {score}/100 {etoiles}")
        lignes.append(f"Titre      : {offre['titre']}")
        lignes.append(f"Entreprise : {offre['entreprise']}")
        lignes.append(f"Lieu       : {offre.get('localisation', 'N/A')}")
        lignes.append(f"Source     : {offre['source']}")
        lignes.append(f"URL        : {offre['url']}")
        if offre.get("date_publication"):
            lignes.append(f"Publié     : {offre['date_publication']}")
        if offre.get("description"):
            desc = offre["description"][:300]
            if len(offre["description"]) > 300:
                desc += "..."
            lignes.append(f"Extrait    : {desc}")
        if offre.get("score_details"):
            lignes.append(f"Détails    : {', '.join(offre['score_details'][:5])}")
        lignes.append("")

    lignes.append("=" * 70)
    lignes.append(f"  Fin du rapport — {len(offres)} offres")
    lignes.append("=" * 70)

    texte = "\n".join(lignes)
    chemin_sortie.parent.mkdir(parents=True, exist_ok=True)
    chemin_sortie.write_text(texte, encoding="utf-8")
    print(f"✓ Rapport sauvé : {chemin_sortie}")
    return chemin_sortie
