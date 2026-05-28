"""
generator.py — Generation de lettres de motivation en .docx.

Genere une lettre de motivation personnalisee pour chaque offre.
"""

import re
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


def generer_lettre(offre, config, dossier_sortie=None):
    """Genere une lettre de motivation .docx personnalisee."""
    profil = config.get("profil", {})
    dossier_sortie = Path(dossier_sortie or "resultats/lettres")
    dossier_sortie.mkdir(parents=True, exist_ok=True)

    slug = _slugify(f"{offre['entreprise']}_{offre['titre']}")
    chemin_sortie = dossier_sortie / f"LM_{profil.get('nom', 'LM').replace(' ', '_')}_{slug}.docx"

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(6)

    mots_cles = _extraire_mots_cles_offre(offre)

    # En-tete expediteur
    expediteur = doc.add_paragraph()
    expediteur.add_run(profil.get("nom", "")).bold = True
    expediteur.add_run(f"\n{profil.get('localisation', '')}")
    expediteur.add_run(f"\n{profil.get('email', '')}")
    expediteur.add_run(f"\n{profil.get('telephone', '')}")

    doc.add_paragraph("")

    # Destinataire
    dest = doc.add_paragraph()
    dest.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    dest.add_run(offre.get("entreprise", "Entreprise"))
    dest.add_run(f"\n{offre.get('localisation', '')}")

    doc.add_paragraph("")

    # Date
    date_p = doc.add_paragraph()
    date_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    mois_fr = [
        "", "janvier", "fevrier", "mars", "avril", "mai", "juin",
        "juillet", "aout", "septembre", "octobre", "novembre", "decembre"
    ]
    now = datetime.now()
    date_p.add_run(f"Le {now.day} {mois_fr[now.month]} {now.year}")

    doc.add_paragraph("")

    # Objet
    objet = doc.add_paragraph()
    run_obj = objet.add_run(f"Objet : Candidature au poste de {offre['titre']}")
    run_obj.bold = True

    doc.add_paragraph("")

    # Corps
    doc.add_paragraph("Madame, Monsieur,")
    doc.add_paragraph("")

    accroche = _generer_paragraphe_accroche_lm(offre, config, mots_cles)
    doc.add_paragraph(accroche)

    experience = _generer_paragraphe_experience_lm(offre, config, mots_cles)
    doc.add_paragraph(experience)

    competences = _generer_paragraphe_competences_lm(offre, config, mots_cles)
    doc.add_paragraph(competences)

    motivation = _generer_paragraphe_motivation_lm(offre, config)
    doc.add_paragraph(motivation)

    doc.add_paragraph(
        "Je serais ravi de pouvoir echanger avec vous lors d'un entretien "
        "afin de vous presenter plus en detail mon parcours et ma motivation. "
        "Je reste a votre disposition pour toute information complementaire."
    )

    doc.add_paragraph("")
    doc.add_paragraph("Cordialement,")

    signature = doc.add_paragraph()
    run_sig = signature.add_run(profil.get("nom", ""))
    run_sig.bold = True

    doc.save(str(chemin_sortie))
    print(f"  ✓ Lettre generee : {chemin_sortie.name}")
    return chemin_sortie


# ── Generateurs de contenu ──────────────────────────────────────────

def _generer_paragraphe_accroche_lm(offre, config, mots_cles):
    """Paragraphe d'accroche pour la lettre de motivation."""
    titre = offre.get("titre", "ce poste")
    entreprise = offre.get("entreprise", "votre entreprise")
    return (
        f"Diplome d'un Master en ingenierie "
        f"et fort d'une experience en gestion de projets, je souhaite vous "
        f"faire part de ma candidature au poste de {titre} au sein de {entreprise}. "
        f"Mon parcours alliant expertise technique et competences manageriales correspond "
        f"aux exigences de ce poste."
    )


def _generer_paragraphe_experience_lm(offre, config, mots_cles):
    """Paragraphe experience pour la lettre de motivation."""
    desc_lower = offre.get("description", "").lower()

    if any(mot in desc_lower for mot in ["immobilier", "real estate", "construction", "batiment"]):
        return (
            "Au cours de mes experiences professionnelles, j'ai pilote des projets immobiliers "
            "d'envergure couvrant la gestion budgetaire, contractuelle et la supervision "
            "de la sous-traitance, developpant une rigueur dans la coordination "
            "multi-parties prenantes et le respect des delais."
        )
    elif any(mot in desc_lower for mot in ["data", "analyse", "bi", "analytics"]):
        return (
            "Ma formation et mes experiences m'ont permis "
            "de developper des competences solides en analyse de donnees et en "
            "developpement (Python, SQL). J'ai realise "
            "du developpement full-stack et travaille sur des systemes de donnees "
            "complexes, une experience qui m'a forme a la "
            "rigueur technique et a la gestion de projets techniques."
        )
    else:
        return (
            "J'ai acquis une experience solide en gestion de projets "
            "couvrant le pilotage budgetaire, la coordination entre parties prenantes, "
            "le suivi de planning et la supervision de sous-traitants. Mes experiences "
            "m'ont par ailleurs permis de developper des competences techniques "
            "en developpement web et gestion de bases de donnees SQL."
        )


def _generer_paragraphe_competences_lm(offre, config, mots_cles):
    """Paragraphe competences pour la lettre de motivation."""
    desc_lower = offre.get("description", "").lower()
    competences = []

    if any(m in desc_lower for m in ["budget", "financ", "cout"]):
        competences.append("la gestion budgetaire")
    if any(m in desc_lower for m in ["planning", "gantt", "jalon", "milestone"]):
        competences.append("la planification (Gantt, WBS, jalons)")
    if any(m in desc_lower for m in ["python", "sql", "data", "developpement"]):
        competences.append("le developpement technique (Python, SQL)")
    if any(m in desc_lower for m in ["anglais", "english", "international"]):
        competences.append("la communication en anglais courant")
    if any(m in desc_lower for m in ["equipe", "team", "collaborat"]):
        competences.append("le travail en equipe")
    if any(m in desc_lower for m in ["agile", "scrum", "sprint"]):
        competences.append("les methodologies agiles")

    if not competences:
        competences = [
            "la gestion de projet structuree",
            "l'analyse de donnees",
            "la communication en anglais"
        ]

    liste = ", ".join(competences[:-1]) + f" et {competences[-1]}" if len(competences) > 1 else competences[0]
    return (
        f"Mes competences en {liste} me permettront d'apporter une contribution "
        f"immediate a vos projets. Ma formation et mon experience "
        f"me conferent une vision globale "
        f"et une adaptabilite qui sont des atouts dans un environnement dynamique."
    )


def _generer_paragraphe_motivation_lm(offre, config):
    """Paragraphe motivation pour la lettre de motivation."""
    entreprise = offre.get("entreprise", "votre entreprise")
    if entreprise and entreprise != "Inconnu":
        return (
            f"Rejoindre {entreprise} represente pour moi une opportunite "
            f"de mettre mes competences au service d'une organisation reconnue "
            f"et de contribuer activement a ses projets. Je suis convaincu que "
            f"mon profil alliant rigueur technique et sens du relationnel "
            f"s'integrerait efficacement dans vos equipes."
        )
    return (
        "Je suis convaincu que mon profil alliant rigueur technique, "
        "experience en gestion de projets et sens du relationnel "
        "s'integrerait efficacement dans vos equipes et contribuerait "
        "a la reussite de vos projets."
    )


# ── Utilitaires ─────────────────────────────────────────────────────

def _extraire_mots_cles_offre(offre):
    """Extrait les mots-cles significatifs de l'offre."""
    texte = f"{offre.get('titre', '')} {offre.get('description', '')}".lower()
    stop_words = {
        "le", "la", "les", "de", "du", "des", "un", "une", "et", "ou",
        "en", "a", "au", "aux", "pour", "par", "sur", "dans", "avec",
        "the", "a", "an", "and", "or", "in", "on", "at", "to", "for",
        "of", "is", "are", "we", "you", "our", "your", "this", "that",
        "qui", "que", "ce", "ces", "son", "sa", "ses", "nos", "vos",
    }
    mots = re.findall(r"[a-zàâäéèêëïîôùûüç]+", texte)
    return [m for m in set(mots) if len(m) > 3 and m not in stop_words]


def _slugify(texte):
    """Convertit un texte en slug pour nom de fichier."""
    texte = texte.lower()
    texte = re.sub(r"[àâä]", "a", texte)
    texte = re.sub(r"[éèêë]", "e", texte)
    texte = re.sub(r"[ïî]", "i", texte)
    texte = re.sub(r"[ôö]", "o", texte)
    texte = re.sub(r"[ùûü]", "u", texte)
    texte = re.sub(r"[^a-z0-9]+", "_", texte)
    texte = texte.strip("_")
    return texte[:60]
