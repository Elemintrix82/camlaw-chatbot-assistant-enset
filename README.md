# CamLaw AI Assistant
## L'Intelligence Juridique Camerounaise

Assistant juridique intelligent spécialisé en droit camerounais.
Basé sur un LLM GPT-2 fine-tuné et un pipeline RAG (Retrieval-Augmented Generation) avec FAISS.

---

## Stack Technique

| Composant        | Technologie                                          |
|------------------|------------------------------------------------------|
| Backend          | Django 5.2, Python 3.10                              |
| Frontend         | Tailwind CSS v3 (local), HTML5, JavaScript           |
| Base de données  | SQLite                                               |
| LLM              | GPT-2 (`asi/gpt-fr-cased-small`) fine-tuné           |
| Embeddings       | `paraphrase-multilingual-MiniLM-L12-v2`              |
| RAG              | FAISS IndexFlatIP + sentence-transformers            |
| PDF              | PyMuPDF (fitz) + pdfplumber                          |
| Déploiement      | Gunicorn (prod) / runserver (dev)                    |

---

## Installation

### 1. Cloner le projet

```bash
git clone <url-du-repo>
cd camlaw_assistant
```

### 2. Environnement virtuel Python

```bash
python -m venv venv

# Windows :
venv\Scripts\activate

# Linux/Mac :
source venv/bin/activate
```

### 3. Dépendances Python

```bash
pip install -r requirements.txt
```

### 4. Dépendances CSS (Tailwind local)

```bash
npm install
npm run build:css
```

### 5. Base de données

```bash
python manage.py makemigrations
python manage.py migrate
```

### 6. Données de démonstration

```bash
python manage.py setup_demo_data
```

Cette commande crée les comptes de démonstration et indexe le corpus juridique initial.

### 7. Indexation du corpus juridique

```bash
python manage.py index_corpus --rebuild
```

Indexe tous les fichiers `.txt` du dossier `corpus_juridique/` dans FAISS (240 chunks).

### 8. [OPTIONNEL] Fine-tuning LLM (~30min sur CPU, ~5min sur GPU)

```bash
# CPU
python manage.py train_model --epochs 3

# GPU
python manage.py train_model --epochs 5 --gpu
```

> **Note :** Le dossier `camlaw_model/` (488 MB) n'est pas inclus dans git.
> Si le modèle est absent, l'IA fonctionne quand même en mode RAG seul (fallback automatique).

### 9. Lancer le serveur

```bash
python manage.py runserver
```

Accéder à : **http://localhost:8000**

---

## Comptes de démonstration

| Role     | Email                   | Mot de passe |
|----------|-------------------------|--------------|
| Admin    | admin@camlaw.cm         | Admin@2024   |
| Juriste  | maitre.biya@camlaw.cm   | Juriste@2024 |
| Citoyen  | citoyen@camlaw.cm       | User@2024    |

---

## Commandes de gestion

```bash
# Ré-indexer tout le corpus (après ajout de fichiers)
python manage.py index_corpus --rebuild

# Indexer/ré-indexer un document uploadé spécifique
python manage.py index_documents --doc-id 1

# Lancer le fine-tuning LLM
python manage.py train_model --epochs 5 --batch-size 4

# Collecter les fichiers statiques (production)
python manage.py collectstatic

# Recompiler le CSS Tailwind
npm run build:css

# Mode watch CSS (développement)
npm run watch:css
```

---

## Structure du projet

```
camlaw_assistant/
├── core/                    <- Configuration Django (settings, urls, wsgi)
├── camlaw_app/              <- Application principale Django
│   ├── models.py            <- Modèles BDD (Users, Documents, Conversations...)
│   ├── views.py             <- Vues + API REST + SSE Streaming
│   ├── urls.py              <- Routes URL
│   └── management/
│       └── commands/
│           ├── index_corpus.py     <- Indexation corpus .txt dans FAISS
│           ├── index_documents.py  <- Indexation documents uploadés
│           ├── setup_demo_data.py  <- Données de démo
│           └── train_model.py      <- Fine-tuning LLM
├── camlaw_engine/           <- Moteur IA central
│   ├── rag_pipeline.py      <- Pipeline RAG FAISS (singleton)
│   ├── llm_handler.py       <- LLM GPT-2 fine-tuné
│   ├── embeddings_manager.py   <- Embeddings multilingues
│   └── document_processor.py   <- Extraction PDF/TXT/DOCX
├── camlaw_model/            <- Modèle LLM fine-tuné (NON versionné — 488 MB)
├── camlaw_index/            <- Index FAISS (NON versionné — généré)
├── corpus_juridique/        <- Corpus juridique .txt
│   ├── lois/                <- Textes de lois (Constitution, Code Pénal...)
│   ├── decrets/             <- Décrets (Décret N°94/199...)
│   ├── codes/               <- Codes (Travail, OHADA...)
│   └── jurisprudence/       <- Fichiers Q&A
├── templates/               <- Templates HTML Django
├── static/                  <- CSS, JS, Images
│   ├── css/
│   ├── js/
│   └── images/
├── requirements.txt
├── package.json
└── manage.py
```

---

## API Endpoints

| Methode | URL                          | Description                  |
|---------|------------------------------|------------------------------|
| GET     | /api/chat/stream/            | Chat + Streaming SSE         |
| GET     | /api/chat/conversations/     | Liste conversations          |
| DELETE  | /api/chat/conv/\<id\>/       | Supprimer conversation       |
| POST    | /api/chat/feedback/          | Feedback message             |
| GET     | /api/documents/              | Liste documents indexés      |
| POST    | /api/documents/\<id\>/reindex/ | Re-indexer document (admin)|
| GET     | /api/model/info/             | Infos LLM actif              |
| GET     | /api/model/status/           | Statut chargement modèle     |
| GET     | /api/stats/                  | Statistiques globales        |
| POST    | /api/admin/train/            | Lancer fine-tuning (admin)   |
| GET     | /api/admin/train/progress/   | SSE progression training     |

---

## Domaines juridiques couverts

| Domaine                  | Source                                             |
|--------------------------|----------------------------------------------------|
| Droit Constitutionnel    | Constitution 1996 (révisée 2008) — 67 articles     |
| Fonction Publique        | Décret N°94/199 du 07/01/1994                      |
| Droit Penal              | Code Penal camerounais                             |
| Droit du Travail         | Code du Travail camerounais                        |
| Droit Commercial         | Actes OHADA                                        |
| Droit Civil              | Code Civil                                         |
| Droit Foncier            | Ordonnance fonciere                                |

---

## Fonctionnalites cles

- **Chat juridique** avec streaming SSE (texte mot par mot)
- **RAG Pipeline** : recherche vectorielle FAISS dans 240 chunks de textes officiels
- **3 niveaux de reponse** : Q&A exact → synthese d'articles → LLM fallback
- **Citations legales** automatiques avec references precises (article, loi, decret)
- **Indicateur de confiance** par reponse (score RAG)
- **Detection meta-commentaires** (excuses si l'IA ne connait pas la reponse)
- **Dark/Light mode** avec persistance localStorage
- **Bibliotheque juridique** consultable et filtrable
- **Panel Admin** : gestion documents, utilisateurs, suivi conversations
- **Fine-tuning LLM** sur corpus juridique camerounais

---

## Deploiement en production

```bash
# 1. Variables d'environnement (modifier core/settings.py ou .env)
SECRET_KEY=votre-cle-secrete-tres-longue
DEBUG=False
ALLOWED_HOSTS=votre-domaine.cm

# 2. Collecter les statiques
python manage.py collectstatic --noinput

# 3. Lancer avec Gunicorn
gunicorn core.wsgi:application --workers 4 --bind 0.0.0.0:8000
```

---

*Developpe pour ENSET de Douala — Specialise en droit camerounais*
