#!/usr/bin/env python3
"""
main.py — Point d'entree du Job Hunter.

Usage :
  python main.py scan                     # Scanner les offres (tout)
  python main.py scan --jour              # Offres du jour
  python main.py scan --semaine           # Offres de la semaine
  python main.py scan --mois              # Offres du mois
  python main.py generer                  # Generer LM pour toutes les offres du dernier scan
  python main.py generer --top 5          # Generer pour les 5 meilleures offres
  python main.py generer --offre 3        # Generer pour l'offre #3 du rapport
  python main.py tout                     # Scan + scoring + generation (top 10)
  python main.py tout --semaine --top 5   # Scan semaine + top 5
"""

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

from scraper import scanner
from matcher import filtrer_et_trier, generer_rapport_txt
from generator import generer_lettre


def charger_config():
    """Charge la configuration depuis config.yml."""
    chemin = Path("config.yml")
    if not chemin.exists():
        print("Erreur : config.yml introuvable. Lancez depuis le dossier job-hunter/")
        sys.exit(1)
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f)


def cmd_scan(args, config):
    """Commande : scanner les offres."""
    filtre = None
    if args.jour:
        filtre = "jour"
    elif args.semaine:
        filtre = "semaine"
    elif args.mois:
        filtre = "mois"

    offres = scanner(config, filtre_temps=filtre)

    if not offres:
        print("Aucune nouvelle offre trouvee.")
        return []

    offres_scorees = filtrer_et_trier(offres, config)

    date_str = datetime.now().strftime("%Y-%m-%d_%H%M")
    chemin_rapport = Path(f"resultats/offres/offres_{date_str}.txt")
    generer_rapport_txt(offres_scorees, chemin_rapport)

    print(f"\n{len(offres_scorees)} offres pertinentes (score >= {config.get('parametres', {}).get('score_minimum', 5)})")
    print(f"Rapport : {chemin_rapport}")

    # Top 5
    print(f"\n{'─' * 50}")
    print("  Top 5 :")
    print(f"{'─' * 50}")
    for i, o in enumerate(offres_scorees[:5], 1):
        print(f"  {i}. [{o['score']}/100] {o['titre']} — {o['entreprise']}")
    print()

    return offres_scorees


def cmd_generer(args, config):
    """Commande : generer des lettres de motivation."""
    dossier_offres = Path("resultats/offres")
    if not dossier_offres.exists():
        print("Aucun rapport d'offres trouve. Lancez d'abord : python main.py scan")
        return

    rapports = sorted(dossier_offres.glob("offres_*.txt"), reverse=True)
    if not rapports:
        print("Aucun rapport trouve. Lancez d'abord : python main.py scan")
        return

    dernier = rapports[0]
    print(f"Chargement du rapport : {dernier.name}")

    offres = _parser_rapport(dernier)
    if not offres:
        print("Aucune offre dans le rapport.")
        return

    if args.offre is not None:
        idx = args.offre - 1
        if 0 <= idx < len(offres):
            offres = [offres[idx]]
        else:
            print(f"Offre #{args.offre} introuvable (max: {len(offres)})")
            return
    elif args.top:
        offres = offres[:args.top]

    print(f"\nGeneration de lettres pour {len(offres)} offre(s)...\n")

    for offre in offres:
        print(f"  [{offre.get('score', '?')}/100] {offre['titre']} — {offre['entreprise']}")
        generer_lettre(offre, config)
        print()

    print(f"Termine. Fichiers dans resultats/lettres/")


def cmd_tout(args, config):
    """Commande : scan + scoring + generation."""
    offres = cmd_scan(args, config)
    if not offres:
        return

    top = args.top or 10
    offres_top = offres[:top]

    print(f"\nGeneration de lettres pour le top {len(offres_top)}...\n")

    for offre in offres_top:
        print(f"  [{offre['score']}/100] {offre['titre']} — {offre['entreprise']}")
        generer_lettre(offre, config)
        print()

    print(f"Termine. Fichiers dans resultats/lettres/")


def _parser_rapport(chemin):
    """Parse un rapport txt pour en extraire les offres."""
    texte = chemin.read_text(encoding="utf-8")
    offres = []
    bloc_courant = {}

    for ligne in texte.split("\n"):
        if ligne.startswith("#") and "Score:" in ligne:
            if bloc_courant.get("titre"):
                offres.append(bloc_courant)
            score_match = re.search(r"Score:\s*(\d+)/100", ligne)
            bloc_courant = {"score": int(score_match.group(1)) if score_match else 0}
        elif ligne.startswith("Titre") and ":" in ligne:
            bloc_courant["titre"] = ligne.split(":", 1)[1].strip()
        elif ligne.startswith("Entreprise") and ":" in ligne:
            bloc_courant["entreprise"] = ligne.split(":", 1)[1].strip()
        elif ligne.startswith("Lieu") and ":" in ligne:
            bloc_courant["localisation"] = ligne.split(":", 1)[1].strip()
        elif ligne.startswith("URL") and ":" in ligne:
            bloc_courant["url"] = ligne.split(":", 1)[1].strip()
            if bloc_courant["url"].startswith(" "):
                bloc_courant["url"] = bloc_courant["url"].strip()
        elif ligne.startswith("Source") and ":" in ligne:
            bloc_courant["source"] = ligne.split(":", 1)[1].strip()
        elif ligne.startswith("Extrait") and ":" in ligne:
            bloc_courant["description"] = ligne.split(":", 1)[1].strip()

    if bloc_courant.get("titre"):
        offres.append(bloc_courant)

    return offres


def main():
    parser = argparse.ArgumentParser(
        description="Job Hunter — Scraping et scoring d'offres d'emploi",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="commande")

    # scan
    p_scan = sub.add_parser("scan", help="Scanner les offres d'emploi")
    p_scan.add_argument("--jour", action="store_true", help="Offres du jour uniquement")
    p_scan.add_argument("--semaine", action="store_true", help="Offres de la semaine")
    p_scan.add_argument("--mois", action="store_true", help="Offres du mois")

    # generer
    p_gen = sub.add_parser("generer", help="Generer des lettres de motivation")
    p_gen.add_argument("--top", type=int, default=None, help="Nombre d'offres (top N)")
    p_gen.add_argument("--offre", type=int, default=None, help="Numero de l'offre specifique")

    # tout
    p_tout = sub.add_parser("tout", help="Scan + scoring + generation de lettres")
    p_tout.add_argument("--jour", action="store_true")
    p_tout.add_argument("--semaine", action="store_true")
    p_tout.add_argument("--mois", action="store_true")
    p_tout.add_argument("--top", type=int, default=10, help="Top N offres (defaut: 10)")

    args = parser.parse_args()

    if not args.commande:
        parser.print_help()
        print("\nExemples :")
        print("  python main.py scan --semaine          # Offres de la semaine")
        print("  python main.py generer --top 5         # Lettres pour le top 5")
        print("  python main.py tout --mois --top 10    # Tout-en-un")
        sys.exit(0)

    config = charger_config()

    if args.commande == "scan":
        cmd_scan(args, config)
    elif args.commande == "generer":
        cmd_generer(args, config)
    elif args.commande == "tout":
        cmd_tout(args, config)


if __name__ == "__main__":
    main()
