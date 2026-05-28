"""
scraper.py — Scraping multi-sources zero-token.

Stratégies :
1. APIs job boards (Greenhouse, Ashby, Lever) — JSON direct
2. Sites d'emploi directs (WTTJ, Adzuna, France Travail) — APIs publiques
3. SerpAPI — recherche Google fiable via API (clé gratuite: 100/mois)
4. Fallback Google direct — si pas de clé SerpAPI
"""

import os
import re
import time
import json
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote_plus, urljoin, urlencode

import requests
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/125.0.0.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}

HISTORIQUE_PATH = Path("data/historique.tsv")


def _offre_id(url):
    return hashlib.md5(url.encode()).hexdigest()[:12]


def charger_historique():
    """Charge les URLs déjà vues."""
    vues = set()
    if HISTORIQUE_PATH.exists():
        for ligne in HISTORIQUE_PATH.read_text().splitlines()[1:]:
            parts = ligne.split("\t")
            if parts and parts[0]:
                vues.add(parts[0])
    return vues


def sauver_historique(offres):
    """Ajoute les nouvelles offres à l'historique."""
    HISTORIQUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not HISTORIQUE_PATH.exists():
        HISTORIQUE_PATH.write_text("url\tdate\tsource\ttitre\tentreprise\n")
    lignes = []
    for o in offres:
        lignes.append(f"{o['url']}\t{o['date_scan']}\t{o['source']}\t{o['titre']}\t{o['entreprise']}")
    with open(HISTORIQUE_PATH, "a") as f:
        f.write("\n".join(lignes) + "\n")


# ═══════════════════════════════════════════════════════════════════
# 1. APIs Job Boards (Greenhouse, Ashby, Lever)
# ═══════════════════════════════════════════════════════════════════

def scraper_greenhouse(url, nom_entreprise, timeout=15):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        offres = []
        for job in data.get("jobs", []):
            offres.append({
                "titre": job.get("title", ""),
                "url": job.get("absolute_url", ""),
                "entreprise": nom_entreprise,
                "localisation": job.get("location", {}).get("name", ""),
                "date_publication": job.get("updated_at", "")[:10],
                "source": "greenhouse-api",
                "description": _extraire_texte_html(job.get("content", "")),
            })
        return offres
    except Exception as e:
        print(f"  ✗ Greenhouse {nom_entreprise}: {e}")
        return []


def scraper_ashby(url, nom_entreprise, timeout=15):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        offres = []
        for job in data.get("jobs", []):
            offres.append({
                "titre": job.get("title", ""),
                "url": job.get("jobUrl", ""),
                "entreprise": nom_entreprise,
                "localisation": job.get("location", ""),
                "date_publication": "",
                "source": "ashby-api",
                "description": job.get("descriptionPlain", ""),
            })
        return offres
    except Exception as e:
        print(f"  ✗ Ashby {nom_entreprise}: {e}")
        return []


def scraper_lever(url, nom_entreprise, timeout=15):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, list):
            return []
        offres = []
        for job in data:
            offres.append({
                "titre": job.get("text", ""),
                "url": job.get("hostedUrl", ""),
                "entreprise": nom_entreprise,
                "localisation": job.get("categories", {}).get("location", ""),
                "date_publication": "",
                "source": "lever-api",
                "description": job.get("descriptionPlain", ""),
            })
        return offres
    except Exception as e:
        print(f"  ✗ Lever {nom_entreprise}: {e}")
        return []


PARSERS_API = {
    "greenhouse": scraper_greenhouse,
    "ashby": scraper_ashby,
    "lever": scraper_lever,
}


# ═══════════════════════════════════════════════════════════════════
# 2. Sites d'emploi directs — APIs publiques
# ═══════════════════════════════════════════════════════════════════

def scraper_wttj(query, localisation="Paris", timeout=15, page=1):
    """Welcome to the Jungle — API Algolia publique."""
    try:
        params = {
            "query": query,
            "page": page,
            "aroundQuery": localisation,
            "hitsPerPage": 30,
        }
        url = "https://www.welcometothejungle.com/api/v1/search"
        resp = requests.get(url, params=params, headers={
            **HEADERS,
            "Accept": "application/json",
            "x-requested-with": "XMLHttpRequest",
        }, timeout=timeout)

        if resp.status_code == 200:
            data = resp.json()
            jobs = data.get("jobs", data.get("hits", data.get("results", [])))
            offres = []
            for job in jobs:
                org = job.get("organization", job.get("company", {}))
                slug_org = org.get("slug", org.get("name", "").lower().replace(" ", "-"))
                slug_job = job.get("slug", job.get("reference", job.get("id", "")))
                offres.append({
                    "titre": job.get("name", job.get("title", "")),
                    "url": f"https://www.welcometothejungle.com/fr/companies/{slug_org}/jobs/{slug_job}",
                    "entreprise": org.get("name", ""),
                    "localisation": job.get("office", {}).get("city", localisation) if isinstance(job.get("office"), dict) else localisation,
                    "date_publication": str(job.get("published_at", ""))[:10],
                    "source": "wttj",
                    "description": _extraire_texte_html(job.get("description", job.get("body", ""))),
                })
            return offres

        # Fallback : scraping HTML de la page de recherche
        search_url = f"https://www.welcometothejungle.com/fr/jobs?query={quote_plus(query)}&aroundQuery={quote_plus(localisation)}&page={page}"
        resp2 = requests.get(search_url, headers=HEADERS, timeout=timeout)
        if resp2.status_code != 200:
            return []
        soup = BeautifulSoup(resp2.text, "html.parser")
        offres = []
        for card in soup.select("a[href*='/jobs/']"):
            href = card.get("href", "")
            if "/companies/" not in href:
                continue
            titre_el = card.select_one("h4, h3, [data-testid='search-results-list-item-title']")
            company_el = card.select_one("span, p")
            if titre_el:
                full_url = f"https://www.welcometothejungle.com{href}" if href.startswith("/") else href
                offres.append({
                    "titre": titre_el.get_text(strip=True),
                    "url": full_url,
                    "entreprise": company_el.get_text(strip=True) if company_el else "",
                    "localisation": localisation,
                    "date_publication": "",
                    "source": "wttj",
                    "description": "",
                })
        return offres
    except Exception as e:
        print(f"  ✗ WTTJ '{query}': {e}")
        return []


def _obtenir_token_france_travail():
    """Obtient un token OAuth2 pour l'API France Travail."""
    client_id = os.environ.get("FRANCE_TRAVAIL_CLIENT_ID", "")
    client_secret = os.environ.get("FRANCE_TRAVAIL_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        return None
    try:
        resp = requests.post(
            "https://entreprise.francetravail.fr/connexion/oauth2/access_token",
            params={"realm": "/partenaire"},
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": "api_offresdemploiv2 o2dsoffre",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=10,
        )
        if resp.status_code == 200:
            return resp.json().get("access_token")
        print(f"  ✗ France Travail OAuth: HTTP {resp.status_code}")
        return None
    except Exception as e:
        print(f"  ✗ France Travail OAuth: {e}")
        return None


_ft_token_cache = {"token": None, "expire": 0}


def _get_ft_token():
    """Token avec cache (expire après 1400s)."""
    now = time.time()
    if _ft_token_cache["token"] and now < _ft_token_cache["expire"]:
        return _ft_token_cache["token"]
    token = _obtenir_token_france_travail()
    if token:
        _ft_token_cache["token"] = token
        _ft_token_cache["expire"] = now + 1400
    return token


def scraper_france_travail(query, localisation="75", timeout=15):
    """France Travail (ex-Pôle Emploi) — API Offres d'emploi v2 avec OAuth."""
    token = _get_ft_token()
    if not token:
        return []
    try:
        params = {
            "motsCles": query,
            "departement": localisation,
            "range": "0-49",
            "sort": "1",
        }
        resp = requests.get(
            "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search",
            params=params,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
            timeout=timeout,
        )
        if resp.status_code not in (200, 206):
            if resp.status_code == 204:
                return []
            print(f"  ✗ France Travail API: HTTP {resp.status_code}")
            return []
        data = resp.json()
        offres = []
        for job in data.get("resultats", []):
            offres.append({
                "titre": job.get("intitule", ""),
                "url": job.get("origineOffre", {}).get("urlOrigine",
                    f"https://candidat.francetravail.fr/offres/recherche/detail/{job.get('id', '')}"),
                "entreprise": job.get("entreprise", {}).get("nom", "Confidentiel"),
                "localisation": job.get("lieuTravail", {}).get("libelle", ""),
                "date_publication": job.get("dateCreation", "")[:10],
                "source": "france-travail-api",
                "description": job.get("description", "")[:2000],
            })
        return offres
    except Exception as e:
        print(f"  ✗ France Travail '{query}': {e}")
        return []


def scraper_adzuna(query, localisation="paris", pays="fr", timeout=15):
    """Adzuna — API publique (gratuit: 250 requêtes/mois avec clé, sinon scraping)."""
    config_env = {
        "app_id": os.environ.get("ADZUNA_APP_ID", ""),
        "app_key": os.environ.get("ADZUNA_API_KEY", ""),
    }
    try:
        if config_env["app_id"] and config_env["app_key"]:
            params = {
                "app_id": config_env["app_id"],
                "app_key": config_env["app_key"],
                "what": query,
                "where": localisation,
                "results_per_page": 30,
                "sort_by": "date",
                "content-type": "application/json",
            }
            url = f"https://api.adzuna.com/v1/api/jobs/{pays}/search/1"
            resp = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                offres = []
                for job in data.get("results", []):
                    offres.append({
                        "titre": job.get("title", ""),
                        "url": job.get("redirect_url", ""),
                        "entreprise": job.get("company", {}).get("display_name", ""),
                        "localisation": job.get("location", {}).get("display_name", ""),
                        "date_publication": job.get("created", "")[:10],
                        "source": "adzuna-api",
                        "description": _extraire_texte_html(job.get("description", "")),
                    })
                return offres

        # Scraping HTML fallback
        search_url = f"https://www.adzuna.fr/search?q={quote_plus(query)}&loc={quote_plus(localisation)}"
        resp = requests.get(search_url, headers=HEADERS, timeout=timeout)
        if resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        offres = []
        for card in soup.select("article, .Result, [data-aid='searchResult']"):
            titre_el = card.select_one("h2 a, .result__title a, a[data-aid='jobTitle']")
            if not titre_el:
                continue
            href = titre_el.get("href", "")
            full_url = href if href.startswith("http") else f"https://www.adzuna.fr{href}"
            company_el = card.select_one(".result__company, [data-aid='companyName']")
            loc_el = card.select_one(".result__location, [data-aid='jobLocation']")
            desc_el = card.select_one(".result__description, p")
            offres.append({
                "titre": titre_el.get_text(strip=True),
                "url": full_url,
                "entreprise": company_el.get_text(strip=True) if company_el else "",
                "localisation": loc_el.get_text(strip=True) if loc_el else localisation,
                "date_publication": "",
                "source": "adzuna",
                "description": desc_el.get_text(strip=True)[:500] if desc_el else "",
            })
        return offres
    except Exception as e:
        print(f"  ✗ Adzuna '{query}': {e}")
        return []


def scraper_indeed_fr(query, localisation="Paris", timeout=15):
    """Indeed France — scraping page de résultats."""
    try:
        params = {"q": query, "l": localisation, "sort": "date", "fromage": "7"}
        url = f"https://fr.indeed.com/emplois?{urlencode(params)}"
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        if resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        offres = []
        for card in soup.select(".job_seen_beacon, .resultContent, .slider_container"):
            titre_el = card.select_one("h2 a, .jobTitle a, a[data-jk]")
            if not titre_el:
                continue
            href = titre_el.get("href", "")
            full_url = f"https://fr.indeed.com{href}" if href.startswith("/") else href
            company_el = card.select_one("[data-testid='company-name'], .companyName, .company")
            loc_el = card.select_one("[data-testid='text-location'], .companyLocation")
            desc_el = card.select_one(".job-snippet, .result-snippet")
            offres.append({
                "titre": titre_el.get_text(strip=True),
                "url": full_url,
                "entreprise": company_el.get_text(strip=True) if company_el else "",
                "localisation": loc_el.get_text(strip=True) if loc_el else localisation,
                "date_publication": "",
                "source": "indeed-fr",
                "description": desc_el.get_text(strip=True)[:500] if desc_el else "",
            })
        return offres
    except Exception as e:
        print(f"  ✗ Indeed FR '{query}': {e}")
        return []


def scraper_apec(query, localisation=None, timeout=15):
    """Apec — scraping page de résultats (cadres France)."""
    try:
        params = {"motsCles": query, "page": 0}
        if localisation:
            params["lieux"] = localisation
        url = f"https://www.apec.fr/candidat/recherche-emploi.html/emploi?{urlencode(params)}"
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        if resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        offres = []
        for card in soup.select(".card-offer, .container-result, [class*='CardOffer']"):
            titre_el = card.select_one("h2 a, .card-title a, a[href*='/offres-emploi/']")
            if not titre_el:
                continue
            href = titre_el.get("href", "")
            full_url = f"https://www.apec.fr{href}" if href.startswith("/") else href
            company_el = card.select_one(".card-offer__company, .company-name")
            loc_el = card.select_one(".card-offer__location, .location")
            desc_el = card.select_one(".card-offer__description, .description")
            offres.append({
                "titre": titre_el.get_text(strip=True),
                "url": full_url,
                "entreprise": company_el.get_text(strip=True) if company_el else "",
                "localisation": loc_el.get_text(strip=True) if loc_el else "",
                "date_publication": "",
                "source": "apec",
                "description": desc_el.get_text(strip=True)[:500] if desc_el else "",
            })
        return offres
    except Exception as e:
        print(f"  ✗ Apec '{query}': {e}")
        return []


# ═══════════════════════════════════════════════════════════════════
# 3. SerpAPI — Recherche Google fiable
# ═══════════════════════════════════════════════════════════════════

def recherche_serpapi(query, filtre_temps=None, nb_resultats=20, timeout=15):
    """Recherche Google via SerpAPI (100 requêtes/mois gratuites).

    Clé API : variable d'env SERPAPI_KEY ou dans config.yml > parametres > serpapi_key
    """
    api_key = os.environ.get("SERPAPI_KEY", "")
    if not api_key:
        return None  # pas de clé = fallback Google direct

    tbs = ""
    if filtre_temps == "jour":
        tbs = "qdr:d"
    elif filtre_temps == "semaine":
        tbs = "qdr:w"
    elif filtre_temps == "mois":
        tbs = "qdr:m"

    params = {
        "engine": "google",
        "q": query,
        "api_key": api_key,
        "num": min(nb_resultats, 40),
        "gl": "fr",
        "hl": "fr",
    }
    if tbs:
        params["tbs"] = tbs

    try:
        resp = requests.get("https://serpapi.com/search", params=params, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()

        resultats = []
        for r in data.get("organic_results", []):
            resultats.append({
                "titre": r.get("title", ""),
                "url": r.get("link", ""),
                "snippet": r.get("snippet", ""),
            })
        return resultats
    except Exception as e:
        print(f"  ✗ SerpAPI: {e}")
        return None


# ═══════════════════════════════════════════════════════════════════
# 4. Fallback — Google direct (peut être bloqué)
# ═══════════════════════════════════════════════════════════════════

def recherche_google_direct(query, nb_resultats=20, timeout=15, filtre_temps=None):
    tbs = ""
    if filtre_temps == "jour":
        tbs = "&tbs=qdr:d"
    elif filtre_temps == "semaine":
        tbs = "&tbs=qdr:w"
    elif filtre_temps == "mois":
        tbs = "&tbs=qdr:m"

    url = f"https://www.google.com/search?q={quote_plus(query)}&num={nb_resultats}{tbs}"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        if resp.status_code == 429:
            return None
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        resultats = []
        for g in soup.select("div.g"):
            lien = g.select_one("a[href]")
            titre_el = g.select_one("h3")
            snippet_el = g.select_one("div.VwiC3b, span.aCOpRe")
            if not lien or not titre_el:
                continue
            href = lien["href"]
            if not href.startswith("http"):
                continue
            resultats.append({
                "titre": titre_el.get_text(strip=True),
                "url": href,
                "snippet": snippet_el.get_text(strip=True) if snippet_el else "",
            })
        return resultats
    except Exception as e:
        print(f"  ✗ Google direct: {e}")
        return None


def recherche_google(query, filtre_temps=None, nb_resultats=20, timeout=15):
    """Recherche Google : SerpAPI d'abord, fallback sur scraping direct."""
    result = recherche_serpapi(query, filtre_temps, nb_resultats, timeout)
    if result is not None:
        return result
    result = recherche_google_direct(query, nb_resultats, timeout, filtre_temps)
    if result is not None:
        return result
    return []


def extraire_offre_depuis_resultat(resultat, query_nom):
    url = resultat["url"]
    titre_brut = resultat["titre"]
    entreprise = _deviner_entreprise(url, titre_brut)
    titre = _nettoyer_titre(titre_brut)
    return {
        "titre": titre,
        "url": url,
        "entreprise": entreprise,
        "localisation": "",
        "date_publication": "",
        "source": f"google:{query_nom}",
        "description": resultat.get("snippet", ""),
    }


# ═══════════════════════════════════════════════════════════════════
# Utilitaires
# ═══════════════════════════════════════════════════════════════════

def _extraire_texte_html(html):
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    return soup.get_text(separator=" ", strip=True)[:2000]


def _deviner_entreprise(url, titre):
    if "linkedin.com" in url:
        match = re.search(r" (?:chez|at|@|–|-) (.+?)(?:\s*\||\s*$)", titre)
        if match:
            return match.group(1).strip()
    if "indeed" in url:
        match = re.search(r" - (.+?)(?:\s*\||\s*$)", titre)
        if match:
            return match.group(1).strip()
    if "welcometothejungle" in url:
        match = re.search(r"/companies/([^/]+)/", url)
        if match:
            return match.group(1).replace("-", " ").title()
    if "apec.fr" in url:
        match = re.search(r" - (.+?)(?:\s*\||\s*$)", titre)
        if match:
            return match.group(1).strip()
    return "Inconnu"


def _nettoyer_titre(titre):
    titre = re.sub(r"\s*\|.*$", "", titre)
    titre = re.sub(r"\s*-\s*(?:Indeed|LinkedIn|Apec|Cadremploi).*$", "", titre, flags=re.I)
    titre = re.sub(r"\s*·.*$", "", titre)
    return titre.strip()


# ═══════════════════════════════════════════════════════════════════
# Orchestrateur principal
# ═══════════════════════════════════════════════════════════════════

def scanner(config, filtre_temps=None):
    """Lance le scan complet selon la config."""
    sources = config.get("sources", {})
    params = config.get("parametres", {})
    timeout = params.get("timeout_seconds", 15)
    delai = params.get("delai_entre_requetes", 2)

    # Charger clé SerpAPI depuis config si pas dans env
    serpapi_key = params.get("serpapi_key", "")
    if serpapi_key and not os.environ.get("SERPAPI_KEY"):
        os.environ["SERPAPI_KEY"] = serpapi_key

    # Charger clés Adzuna
    adzuna_id = params.get("adzuna_app_id", "")
    adzuna_key = params.get("adzuna_api_key", "")
    if adzuna_id and not os.environ.get("ADZUNA_APP_ID"):
        os.environ["ADZUNA_APP_ID"] = adzuna_id
    if adzuna_key and not os.environ.get("ADZUNA_API_KEY"):
        os.environ["ADZUNA_API_KEY"] = adzuna_key

    # Charger clés France Travail
    ft_id = params.get("france_travail_client_id", "")
    ft_secret = params.get("france_travail_client_secret", "")
    if ft_id and not os.environ.get("FRANCE_TRAVAIL_CLIENT_ID"):
        os.environ["FRANCE_TRAVAIL_CLIENT_ID"] = ft_id
    if ft_secret and not os.environ.get("FRANCE_TRAVAIL_CLIENT_SECRET"):
        os.environ["FRANCE_TRAVAIL_CLIENT_SECRET"] = ft_secret

    toutes_offres = []
    deja_vues = charger_historique()

    label_temps = {
        "jour": "aujourd'hui",
        "semaine": "cette semaine",
        "mois": "ce mois",
    }.get(filtre_temps, "sans filtre temporel")

    has_serpapi = bool(os.environ.get("SERPAPI_KEY"))
    has_adzuna = bool(os.environ.get("ADZUNA_APP_ID"))
    has_ft = bool(os.environ.get("FRANCE_TRAVAIL_CLIENT_ID"))

    print(f"\n{'━' * 55}")
    print(f"  Scan d'offres — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  Filtre temporel : {label_temps}")
    print(f"  SerpAPI        : {'✓' if has_serpapi else '✗'}")
    print(f"  Adzuna         : {'✓' if has_adzuna else '✗'}")
    print(f"  France Travail : {'✓' if has_ft else '✗'}")
    print(f"{'━' * 55}\n")

    def _ajouter_nouvelles(offres, label):
        nouvelles = [o for o in offres if o.get("url") and o["url"] not in deja_vues]
        for o in nouvelles:
            deja_vues.add(o["url"])
            o["date_scan"] = datetime.now().strftime("%Y-%m-%d")
        toutes_offres.extend(nouvelles)
        print(f"  ✓ {label}: {len(offres)} offres, {len(nouvelles)} nouvelles")
        return nouvelles

    # ── 1. APIs Job Boards ──────────────────────────────────────────
    apis = sources.get("apis", [])
    apis_actives = [a for a in apis if a.get("enabled", True)]
    if apis_actives:
        print(f"[1/4 APIs Job Boards] {len(apis_actives)} sources...")
        for api in apis_actives:
            parser = PARSERS_API.get(api["type"])
            if not parser:
                print(f"  ✗ Type inconnu: {api['type']}")
                continue
            offres = parser(api["url"], api["nom"], timeout)
            _ajouter_nouvelles(offres, api["nom"])

    # ── 2. Sites d'emploi directs ───────────────────────────────────
    titres_cibles = config.get("titres_cibles", [])
    queries_emploi = titres_cibles[:6]
    locs_prio = config.get("localisations", {}).get("prioritaires", ["Paris"])
    loc_principale = locs_prio[0] if locs_prio else "Paris"

    sites_directs = sources.get("sites_directs", {})

    # WTTJ
    if sites_directs.get("wttj", {}).get("enabled", True):
        print(f"\n[2/4 WTTJ] {len(queries_emploi)} recherches...")
        for q in queries_emploi:
            offres = scraper_wttj(q, loc_principale, timeout)
            _ajouter_nouvelles(offres, f"WTTJ '{q}'")
            time.sleep(delai)

    # France Travail
    if sites_directs.get("france_travail", {}).get("enabled", True):
        print(f"\n[2/4 France Travail] {len(queries_emploi)} recherches...")
        dept = sites_directs.get("france_travail", {}).get("departement", "75")
        for q in queries_emploi:
            offres = scraper_france_travail(q, dept, timeout)
            _ajouter_nouvelles(offres, f"France Travail '{q}'")
            time.sleep(delai)

    # Indeed FR
    if sites_directs.get("indeed_fr", {}).get("enabled", True):
        print(f"\n[2/4 Indeed FR] {len(queries_emploi)} recherches...")
        for q in queries_emploi:
            offres = scraper_indeed_fr(q, loc_principale, timeout)
            _ajouter_nouvelles(offres, f"Indeed FR '{q}'")
            time.sleep(delai)

    # Apec
    if sites_directs.get("apec", {}).get("enabled", True):
        print(f"\n[2/4 Apec] {len(queries_emploi)} recherches...")
        for q in queries_emploi:
            offres = scraper_apec(q, timeout=timeout)
            _ajouter_nouvelles(offres, f"Apec '{q}'")
            time.sleep(delai)

    # Adzuna
    if sites_directs.get("adzuna", {}).get("enabled", True):
        print(f"\n[2/4 Adzuna] {len(queries_emploi)} recherches...")
        for q in queries_emploi:
            offres = scraper_adzuna(q, loc_principale.lower(), "fr", timeout)
            _ajouter_nouvelles(offres, f"Adzuna '{q}'")
            time.sleep(delai)

    # ── 3. Recherches Google (SerpAPI ou fallback) ──────────────────
    recherches = sources.get("recherches", [])
    recherches_actives = [r for r in recherches if r.get("enabled", True)]
    if recherches_actives:
        mode = "SerpAPI" if has_serpapi else "Google direct"
        print(f"\n[3/4 Recherches {mode}] {len(recherches_actives)} requêtes...")
        for rech in recherches_actives:
            resultats = recherche_google(
                rech["query"],
                filtre_temps=filtre_temps,
                nb_resultats=params.get("max_resultats", 20),
                timeout=timeout,
            )
            nouvelles = []
            for r in resultats:
                if r["url"] not in deja_vues:
                    offre = extraire_offre_depuis_resultat(r, rech["nom"])
                    offre["date_scan"] = datetime.now().strftime("%Y-%m-%d")
                    deja_vues.add(r["url"])
                    nouvelles.append(offre)
            toutes_offres.extend(nouvelles)
            print(f"  ✓ {rech['nom']}: {len(resultats)} résultats, {len(nouvelles)} nouvelles")
            time.sleep(delai)

    # ── 4. Résumé ───────────────────────────────────────────────────
    print(f"\n{'━' * 55}")
    print(f"  Total : {len(toutes_offres)} nouvelles offres trouvées")
    print(f"{'━' * 55}\n")

    if toutes_offres:
        sauver_historique(toutes_offres)

    return toutes_offres
