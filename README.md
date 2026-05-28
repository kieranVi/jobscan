# Job Hunter

Outil de recherche d'emploi automatisee : scraping multi-sources, scoring intelligent et generation de lettres de motivation personnalisees en `.docx`.

> **Credit** : ce projet s'inspire de [career-ops](https://github.com/santifer/career-ops) par [Santiago Ferreira](https://github.com/santifer) (MIT License), notamment pour l'approche de scan automatise des APIs job boards (Greenhouse, Ashby, Lever), le scoring des offres, la deduplication par historique et l'integration comme skill Claude Code.

## Fonctionnalites

- **Scraping multi-sources** : APIs job boards (Greenhouse, Ashby, Lever), sites d'emploi (WTTJ, France Travail, Indeed, Apec, Adzuna), recherche Google (SerpAPI ou fallback direct)
- **Scoring automatique** : chaque offre recoit un score /100 base sur la correspondance titre, competences, localisation et exclusions
- **Lettres de motivation** : generation de lettres `.docx` adaptees a chaque offre
- **Deduplication** : historique des offres deja vues pour ne pas les rescanner
- **Mode interactif** : interface terminal avec questions guidees
- **Skill Claude Code** : interface conversationnelle via `/job` dans Claude Code

## Installation

```bash
# Cloner le projet
git clone <url-du-repo>
cd job-hunter

# Installer les dependances
pip install -r requirements.txt
```

### Dependances

- `requests` : requetes HTTP
- `beautifulsoup4` : parsing HTML
- `python-docx` : generation de fichiers Word
- `pyyaml` : lecture de la configuration

## Configuration

Toute la configuration se fait dans **`config.yml`**. Le fichier fourni contient des exemples a adapter.

### 1. Profil (utilise dans les lettres de motivation)

```yaml
profil:
  nom: "Ton Nom"
  email: "ton.email@example.com"
  telephone: "+33 6 XX XX XX XX"
  linkedin: "linkedin.com/in/ton-profil"
  localisation: "Paris, 75000"
```

Ces infos apparaissent dans l'en-tete de chaque lettre de motivation generee.

### 2. Titres de postes recherches

```yaml
titres_cibles:
  - "Chef de projet"
  - "Project Manager"
  - "Business Analyst"
  # Ajoute les titres qui te correspondent
```

### 3. Competences (pour le scoring)

Les offres sont scorees selon les mots-cles trouves dans leur description :

```yaml
competences:
  fortes:    # +3 points par match
    - "gestion de projet"
    - "pilotage"
  moyennes:  # +2 points par match
    - "agile"
    - "scrum"
  bonus:     # +1 point par match
    - "anglais"
```

### 4. Localisations

```yaml
localisations:
  prioritaires:  # +20 points (localisation ideale)
    - "Paris"
  acceptees:     # +12 points
    - "Lyon"
    - "Remote"
  tolerees:      # +5 points
    - "France"
```

### 5. Exclusions

Les offres contenant ces mots dans le titre sont ignorees (score = 0) :

```yaml
exclusions:
  - "Director"
  - "VP"
  - "Senior Staff"
  - "10+ ans"
```

### 6. Sources de scraping

#### APIs Job Boards (recommande)

Ajoute les entreprises qui t'interessent. Les APIs sont gratuites et fiables :

```yaml
sources:
  apis:
    # Greenhouse — trouver le slug sur https://boards.greenhouse.io/<slug>
    - nom: "NomEntreprise"
      type: "greenhouse"
      url: "https://boards-api.greenhouse.io/v1/boards/<slug>/jobs"
      enabled: true

    # Ashby — trouver le slug sur https://jobs.ashbyhq.com/<slug>
    - nom: "NomEntreprise"
      type: "ashby"
      url: "https://api.ashbyhq.com/posting-api/job-board/<slug>"
      enabled: true

    # Lever — trouver le slug sur https://jobs.lever.co/<slug>
    - nom: "NomEntreprise"
      type: "lever"
      url: "https://api.lever.co/v0/postings/<slug>"
      enabled: true
```

#### Recherches Google

```yaml
  recherches:
    - nom: "LinkedIn - Mon poste Paris"
      query: 'site:linkedin.com/jobs "chef de projet" Paris'
      enabled: true
```

#### Sites d'emploi directs

Active/desactive les sites :

```yaml
  sites_directs:
    wttj:
      enabled: true
    france_travail:
      enabled: true
      departement: "75"   # 75=Paris, 06=Nice, 69=Lyon...
    indeed_fr:
      enabled: true
    apec:
      enabled: true
    adzuna:
      enabled: true
```

### 7. Cles API (optionnelles mais recommandees)

Les cles API sont **gratuites** et ameliorent significativement les resultats. Sans elles, l'outil fonctionne quand meme mais avec moins de sources.

Toutes les cles se mettent dans **`config.yml`** a la racine du projet, dans la section `parametres` tout en bas du fichier.

---

#### SerpAPI (recherche Google fiable)

**A quoi ca sert :** permet de faire des recherches Google (LinkedIn, Indeed, WTTJ...) de maniere fiable sans se faire bloquer. Sans cette cle, l'outil tente un scraping Google direct qui peut echouer.

**Quota gratuit :** 100 recherches/mois

**Comment obtenir la cle :**
1. Va sur [serpapi.com](https://serpapi.com)
2. Clique "Register" et cree un compte (email + mot de passe)
3. Une fois connecte, va sur [serpapi.com/manage-api-key](https://serpapi.com/manage-api-key)
4. Copie ta "API Key"

**Ou la mettre dans `config.yml` :**
```yaml
parametres:
  serpapi_key: "colle-ta-cle-ici"
```

---

#### Adzuna (offres d'emploi internationales)

**A quoi ca sert :** acces a des milliers d'offres en France et a l'international via une API propre. Sans la cle, l'outil fait du scraping HTML qui est moins fiable.

**Quota gratuit :** 250 requetes/mois

**Comment obtenir les cles :**
1. Va sur [developer.adzuna.com](https://developer.adzuna.com)
2. Clique "Sign up" et cree un compte
3. Une fois connecte, va dans "Dashboard" > "API Access Details"
4. Tu trouveras deux valeurs : **Application ID** et **Application Key**

**Ou les mettre dans `config.yml` :**
```yaml
parametres:
  adzuna_app_id: "colle-ton-application-id-ici"
  adzuna_api_key: "colle-ton-application-key-ici"
```

---

#### France Travail (ex-Pole Emploi)

**A quoi ca sert :** acces a toutes les offres de France Travail via leur API officielle. Tres utile pour les offres en France.

**Quota gratuit :** illimite

**Comment obtenir les cles :**
1. Va sur [francetravail.io/data/api](https://francetravail.io/data/api)
2. Clique "Se connecter" en haut a droite, puis "Creer un compte" si tu n'en as pas
3. Une fois connecte, va dans "Mes applications" > "Creer une application"
4. Donne un nom (ex: "job-hunter"), selectionne l'API **"Offres d'emploi v2"** et valide
5. Tu obtiens un **Client ID** et un **Client Secret**

**Ou les mettre dans `config.yml` :**
```yaml
parametres:
  france_travail_client_id: "colle-ton-client-id-ici"
  france_travail_client_secret: "colle-ton-client-secret-ici"
```

---

#### Recapitulatif

Tout va dans **`config.yml`** > section `parametres` (en bas du fichier) :

```yaml
parametres:
  score_minimum: 5
  max_resultats: 30
  timeout_seconds: 15
  delai_entre_requetes: 2

  # Cles API — colle tes cles entre les guillemets
  serpapi_key: ""
  adzuna_app_id: ""
  adzuna_api_key: ""
  france_travail_client_id: ""
  france_travail_client_secret: ""
```

> **Alternative** : tu peux aussi definir les cles en variables d'environnement au lieu de les mettre dans le fichier (utile si tu partages ta config) :
> `export SERPAPI_KEY="ta-cle"`, `export ADZUNA_APP_ID="..."`, etc.

## Utilisation

### Ligne de commande

```bash
# Scanner les offres (tout)
python main.py scan

# Offres de la semaine uniquement
python main.py scan --semaine

# Offres du jour
python main.py scan --jour

# Generer des lettres de motivation pour les 5 meilleures offres
python main.py generer --top 5

# Generer pour une offre specifique (#3 du rapport)
python main.py generer --offre 3

# Tout-en-un : scan + scoring + generation de lettres top 10
python main.py tout --semaine --top 10
```

### Mode interactif

```bash
python interactif.py
```

Le mode interactif te guide avec des questions :
1. Ou cherches-tu ? (Paris, Nice, Lyon, Remote...)
2. Quel type de poste ? (Chef de projet, PMO, BA...)
3. Quelle periode ? (Jour, Semaine, Mois)
4. Confirmation puis scan automatique
5. Proposition de generer des lettres de motivation

### Avec Claude Code (skill `/job`)

Si tu utilises [Claude Code](https://claude.ai/code), le skill `/job` offre une interface conversationnelle :

```
/job scan semaine
/job cherche a Nice des postes de PM
/job genere lettres pour le top 3
/job ajoute Capgemini en source
```

## Structure du projet

```
job-hunter/
├── config.yml              # Configuration (profil, postes, sources, cles API)
├── main.py                 # Point d'entree CLI
├── scraper.py              # Scraping multi-sources
├── matcher.py              # Scoring et filtrage des offres
├── generator.py            # Generation de lettres de motivation .docx
├── interactif.py           # Mode interactif terminal
├── requirements.txt        # Dependances Python
├── job                     # Raccourci shell pour Claude Code
├── resultats/
│   ├── offres/             # Rapports de scan (.txt)
│   └── lettres/            # Lettres de motivation (.docx)
├── data/
│   └── historique.tsv      # Offres deja vues (deduplication)
└── .claude/
    └── skills/job/SKILL.md # Skill Claude Code
```

## Comment ca marche

### 1. Scan (`scraper.py`)

Le scraper interroge 4 types de sources en parallele :

1. **APIs Job Boards** : Greenhouse, Ashby, Lever — JSON direct, zero scraping, tres fiable
2. **Sites d'emploi** : WTTJ, France Travail (OAuth2), Indeed FR, Apec, Adzuna — APIs publiques ou scraping HTML
3. **SerpAPI / Google** : recherches `site:linkedin.com/jobs "titre" ville` — SerpAPI si cle dispo, sinon scraping Google direct
4. **Deduplication** : les URLs deja vues dans `data/historique.tsv` sont ignorees

### 2. Scoring (`matcher.py`)

Chaque offre recoit un score /100 :

| Critere | Points max |
|---------|-----------|
| Correspondance titre vs `titres_cibles` | 30 |
| Competences fortes dans la description | 25 |
| Competences moyennes | 15 |
| Competences bonus | 10 |
| Localisation | 20 |

Les offres contenant un mot de la liste `exclusions` dans le titre recoivent un score de 0. Seules les offres avec un score >= `score_minimum` (defaut: 5) apparaissent dans les resultats.

### 3. Generation de lettres (`generator.py`)

Pour chaque offre selectionnee, genere une lettre de motivation `.docx` structuree :
- En-tete avec tes coordonnees (depuis `config.yml` > `profil`)
- Destinataire (entreprise + localisation de l'offre)
- Date et objet
- 4 paragraphes adaptes au contenu de l'offre (accroche, experience, competences, motivation)
- Formule de politesse et signature

Les lettres sont sauvegardees dans `resultats/lettres/`.

## Ajouter une entreprise en source

Pour ajouter une entreprise, trouve son job board :

1. **Greenhouse** : va sur `https://boards.greenhouse.io/<slug>` — le slug est souvent le nom de l'entreprise en minuscule
2. **Ashby** : va sur `https://jobs.ashbyhq.com/<slug>`
3. **Lever** : va sur `https://jobs.lever.co/<slug>`

Puis ajoute dans `config.yml` > `sources` > `apis`.

## Conseils

- Lance `python main.py scan --semaine` regulierement pour ne pas rater d'offres
- Commence avec peu de sources puis ajoute au fur et a mesure
- Les cles API (surtout SerpAPI) ameliorent beaucoup la couverture
- Le score est un indicateur, pas une verite absolue — ajuste les poids dans `config.yml` selon tes priorites
