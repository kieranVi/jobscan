#!/usr/bin/env python3
"""
interactif.py — Mode interactif : pose des questions avant de scanner.

Usage :
  python interactif.py
"""

import sys
from datetime import datetime
from pathlib import Path
from copy import deepcopy

import yaml

from scraper import scanner
from matcher import filtrer_et_trier, generer_rapport_txt


def charger_config():
    chemin = Path("config.yml")
    if not chemin.exists():
        print("Erreur : config.yml introuvable.")
        sys.exit(1)
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f)


def demander_choix(question, options, defaut=None):
    """Pose une question avec des options numerotees."""
    print(f"\n{question}")
    for i, (label, _) in enumerate(options, 1):
        marqueur = " (defaut)" if defaut is not None and i - 1 == defaut else ""
        print(f"  {i}. {label}{marqueur}")
    while True:
        reponse = input("\n→ ").strip()
        if not reponse and defaut is not None:
            return options[defaut][1]
        try:
            idx = int(reponse) - 1
            if 0 <= idx < len(options):
                return options[idx][1]
        except ValueError:
            pass
        print(f"  Choix invalide. Tape un numero entre 1 et {len(options)}.")


def demander_texte(question, defaut=None):
    """Pose une question texte libre."""
    suffix = f" [{defaut}]" if defaut else ""
    reponse = input(f"\n{question}{suffix}\n→ ").strip()
    return reponse if reponse else defaut


def demander_oui_non(question, defaut=True):
    """Pose une question oui/non."""
    suffix = "[O/n]" if defaut else "[o/N]"
    reponse = input(f"\n{question} {suffix}\n→ ").strip().lower()
    if not reponse:
        return defaut
    return reponse in ("o", "oui", "y", "yes")


def main():
    config = charger_config()

    print("=" * 55)
    print("  Job Hunter — Mode interactif")
    print("=" * 55)

    # 1. Localisation
    locs_config = config.get("localisations", {}).get("prioritaires", ["Paris"])
    loc_defaut = locs_config[0] if locs_config else "Paris"

    localisation = demander_choix(
        "Ou cherches-tu ?",
        [
            ("Paris / Ile-de-France", "Paris"),
            ("Nice / Cote d'Azur", "Nice"),
            ("Lyon", "Lyon"),
            ("Remote / Teletravail", "Remote"),
            ("Partout (sans filtre)", None),
            ("Autre (saisie libre)", "__custom__"),
        ],
        defaut=0,
    )

    if localisation == "__custom__":
        localisation = demander_texte("Quelle ville ou region ?", loc_defaut)

    if localisation:
        print(f"  ✓ Localisation : {localisation}")
    else:
        print("  ✓ Localisation : partout")

    # 2. Type de poste
    postes_defaut = config.get("titres_cibles", [])
    poste = demander_choix(
        "Quel type de poste ?",
        [
            ("Chef de projet (tous domaines)", ["Chef de projet", "Charge de projet", "Project Manager", "Responsable de projet"]),
            ("Chef de projet IT / Digital", ["IT Project Manager", "Digital Project Manager", "Chef de projet SI", "Chef de projet Data", "Technical Project Manager"]),
            ("PMO / Coordinateur", ["PMO", "Project Coordinator", "Coordinateur de projet", "Programme Manager"]),
            ("Business Analyst / MOA", ["Business Analyst", "MOA", "AMOA", "Functional Analyst"]),
            ("Tout (config par defaut)", postes_defaut),
            ("Personnalise (saisie libre)", "__custom__"),
        ],
        defaut=0,
    )

    if poste == "__custom__":
        saisie = demander_texte("Quels titres de poste ? (separes par des virgules)")
        poste = [p.strip() for p in saisie.split(",") if p.strip()] if saisie else postes_defaut

    print(f"  ✓ Postes : {', '.join(poste[:4])}{'...' if len(poste) > 4 else ''}")

    # 3. Periode
    periode = demander_choix(
        "Quelle periode ?",
        [
            ("Aujourd'hui", "jour"),
            ("Cette semaine", "semaine"),
            ("Ce mois", "mois"),
            ("Tout (sans filtre)", None),
        ],
        defaut=1,
    )

    label_periode = {"jour": "aujourd'hui", "semaine": "cette semaine", "mois": "ce mois"}.get(periode, "tout")
    print(f"  ✓ Periode : {label_periode}")

    # 4. Adapter la config
    config_scan = deepcopy(config)
    config_scan["titres_cibles"] = poste

    if localisation:
        config_scan["localisations"]["prioritaires"] = [localisation]
        dept_map = {
            "paris": "75", "nice": "06", "lyon": "69", "marseille": "13",
            "toulouse": "31", "bordeaux": "33", "nantes": "44", "lille": "59",
            "strasbourg": "67", "montpellier": "34", "rennes": "35",
        }
        dept = dept_map.get(localisation.lower(), "")
        if dept:
            config_scan.setdefault("sources", {}).setdefault("sites_directs", {}).setdefault("france_travail", {})["departement"] = dept
    else:
        config_scan["localisations"]["prioritaires"] = []

    # Adapter les recherches SerpAPI
    if localisation and localisation not in ("Remote",):
        recherches_custom = []
        for titre in poste[:4]:
            recherches_custom.append({
                "nom": f"LinkedIn — {titre} {localisation}",
                "query": f'site:linkedin.com/jobs "{titre}" {localisation}',
                "enabled": True,
            })
            recherches_custom.append({
                "nom": f"Indeed — {titre} {localisation}",
                "query": f'site:indeed.fr "{titre}" {localisation}',
                "enabled": True,
            })
        config_scan["sources"]["recherches"] = recherches_custom

    # 5. Resume et confirmation
    print(f"\n{'━' * 55}")
    print("  Resume de la recherche :")
    print(f"  • Postes    : {', '.join(poste[:4])}")
    print(f"  • Lieu      : {localisation or 'partout'}")
    print(f"  • Periode   : {label_periode}")
    sources_count = len([a for a in config_scan.get("sources", {}).get("apis", []) if a.get("enabled", True)])
    print(f"  • Sources   : {sources_count} APIs + sites directs + SerpAPI")
    print(f"{'━' * 55}")

    if not demander_oui_non("Lancer le scan ?", defaut=True):
        print("Scan annule.")
        return

    # 6. Lancer le scan
    offres = scanner(config_scan, filtre_temps=periode)

    if not offres:
        print("Aucune nouvelle offre trouvee.")
        return

    offres_scorees = filtrer_et_trier(offres, config_scan)

    date_str = datetime.now().strftime("%Y-%m-%d_%H%M")
    chemin_rapport = Path(f"resultats/offres/offres_{date_str}.txt")
    generer_rapport_txt(offres_scorees, chemin_rapport)

    print(f"\n{len(offres_scorees)} offres pertinentes")
    print(f"Rapport : {chemin_rapport}")

    # Top 10
    print(f"\n{'─' * 55}")
    print("  Top 10 :")
    print(f"{'─' * 55}")
    for i, o in enumerate(offres_scorees[:10], 1):
        print(f"  {i:2d}. [{o['score']:3d}/100] {o['titre'][:45]:45s} — {o['entreprise']}")
    print()

    # Proposer la generation de lettres
    if offres_scorees:
        from generator import generer_lettre

        generer = demander_oui_non(
            f"Generer des lettres de motivation pour les meilleures offres ?",
            defaut=True,
        )
        if generer:
            nb = demander_texte("Combien d'offres ? (top N)", "5")
            try:
                nb = int(nb)
            except ValueError:
                nb = 5

            top = offres_scorees[:nb]

            print(f"\nGeneration pour {len(top)} offre(s)...\n")
            for offre in top:
                print(f"  [{offre['score']}/100] {offre['titre']} — {offre['entreprise']}")
                generer_lettre(offre, config_scan)
                print()

            print(f"Termine !")
            print(f"  → Lettres : resultats/lettres/")
            print(f"  → Rapport : {chemin_rapport}")


if __name__ == "__main__":
    main()
