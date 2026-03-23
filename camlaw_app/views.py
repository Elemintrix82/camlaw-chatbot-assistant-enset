"""
CamLaw AI Assistant — Vues Django (pages + API + SSE streaming)
"""
import json
import time
import logging
import threading
from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, StreamingHttpResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Count, Avg, Q
from django.core.paginator import Paginator

from .models import (
    CustomUser, DocumentJuridique, Conversation, Message,
    FeedbackMessage, ModelInfo
)
from .forms import InscriptionForm, ConnexionForm, DocumentUploadForm, ProfilForm
from .decorators import admin_requis, connexion_requise_api, juriste_ou_admin

logger = logging.getLogger('camlaw')


# ─────────────────────────────────────────────────────────────────────────────
# PAGES PUBLIQUES
# ─────────────────────────────────────────────────────────────────────────────

def landing(request):
    """Page d'accueil publique."""
    if request.user.is_authenticated:
        return redirect('chat_interface')

    nb_docs     = DocumentJuridique.objects.filter(est_indexe=True).count()
    nb_convs    = Conversation.objects.count()
    nb_articles = DocumentJuridique.objects.filter(est_indexe=True).aggregate(
        total=Count('nb_chunks')
    )['total'] or 0

    demo_questions = [
        "Quelle est la limite d'âge de retraite d'un fonctionnaire camerounais ?",
        "Quelles sont les sanctions disciplinaires dans la fonction publique ?",
        "Comment se déroule le recrutement dans la fonction publique camerounaise ?",
        "Quels sont les droits fondamentaux d'un fonctionnaire au Cameroun ?",
        "Comment se passe un détachement dans la fonction publique ?",
    ]

    domaines = [
        {'nom': 'Droit Civil', 'icone': 'fa-balance-scale', 'couleur': '#007A5E', 'desc': 'Famille, contrats, successions'},
        {'nom': 'Droit Pénal', 'icone': 'fa-gavel', 'couleur': '#CE1126', 'desc': 'Infractions et sanctions'},
        {'nom': 'Droit Commercial', 'icone': 'fa-briefcase', 'couleur': '#1E3A5F', 'desc': 'Sociétés, commerce OHADA'},
        {'nom': 'Droit du Travail', 'icone': 'fa-hard-hat', 'couleur': '#D97706', 'desc': 'Emploi, licenciement, CNPS'},
        {'nom': 'Fonction Publique', 'icone': 'fa-building-columns', 'couleur': '#374151', 'desc': 'Statut, carrière, retraite'},
        {'nom': 'Droit Foncier', 'icone': 'fa-map', 'couleur': '#92400E', 'desc': 'Terres, propriété, titres'},
    ]

    return render(request, 'landing.html', {
        'nb_docs': nb_docs,
        'nb_convs': nb_convs,
        'nb_articles': nb_articles,
        'demo_questions': demo_questions,
        'domaines': domaines,
    })


def inscription(request):
    """Inscription d'un nouvel utilisateur."""
    if request.user.is_authenticated:
        return redirect('chat_interface')

    if request.method == 'POST':
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Bienvenue {user.first_name} ! Votre compte CamLaw est créé.")
            return redirect('chat_interface')
        else:
            messages.error(request, "Veuillez corriger les erreurs ci-dessous.")
    else:
        form = InscriptionForm()

    return render(request, 'inscription.html', {'form': form})


def connexion(request):
    """Connexion utilisateur."""
    if request.user.is_authenticated:
        return redirect('chat_interface')

    if request.method == 'POST':
        form = ConnexionForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            next_url = request.GET.get('next', 'chat_interface')
            messages.success(request, f"Bonjour {user.first_name or user.username} !")
            return redirect(next_url)
        else:
            messages.error(request, "Identifiants invalides. Vérifiez votre email et mot de passe.")
    else:
        form = ConnexionForm(request)

    return render(request, 'connexion.html', {'form': form})


def deconnexion(request):
    """Déconnexion."""
    logout(request)
    messages.info(request, "Vous avez été déconnecté.")
    return redirect('landing')


# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD UTILISATEUR
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def dashboard(request):
    """Tableau de bord utilisateur."""
    conversations_recentes = Conversation.objects.filter(
        utilisateur=request.user, est_archivee=False
    ).order_by('-updated_at')[:5]

    # Domaines les plus consultés
    domaines_stats = Message.objects.filter(
        conversation__utilisateur=request.user,
        role='ASSISTANT'
    ).values('conversation__domaine').annotate(nb=Count('id')).order_by('-nb')[:5]

    nb_questions = Message.objects.filter(
        conversation__utilisateur=request.user, role='USER'
    ).count()

    return render(request, 'dashboard.html', {
        'conversations_recentes': conversations_recentes,
        'domaines_stats': domaines_stats,
        'nb_questions': nb_questions,
    })


# ─────────────────────────────────────────────────────────────────────────────
# INTERFACE CHAT
# ─────────────────────────────────────────────────────────────────────────────

def chat_interface(request):
    """Interface principale du chat."""
    conv_id = request.GET.get('conv_id')
    conversation = None
    messages_list = []

    if request.user.is_authenticated:
        conversations = Conversation.objects.filter(
            utilisateur=request.user, est_archivee=False
        ).order_by('-updated_at')[:20]
    else:
        conversations = []

    if conv_id:
        try:
            if request.user.is_authenticated:
                conversation = Conversation.objects.get(id=conv_id, utilisateur=request.user)
            else:
                conversation = Conversation.objects.get(id=conv_id, session_key=request.session.session_key)
            messages_list = Message.objects.filter(conversation=conversation).order_by('created_at')
        except Conversation.DoesNotExist:
            pass

    suggestions = [
        "Quelle est la limite d'âge de retraite d'un fonctionnaire ?",
        "Quelles sont les sanctions disciplinaires possibles ?",
        "Comment se déroule un recrutement dans la fonction publique ?",
        "Quels sont les droits d'un fonctionnaire camerounais ?",
        "Comment se passe un détachement de fonctionnaire ?",
    ]

    return render(request, 'chat/interface.html', {
        'conversations': conversations,
        'conversation_active': conversation,
        'messages_list': messages_list,
        'suggestions': suggestions,
    })


def historique_conversations(request):
    """Historique de toutes les conversations."""
    if not request.user.is_authenticated:
        return redirect('connexion')

    convs = Conversation.objects.filter(
        utilisateur=request.user
    ).order_by('-updated_at')

    paginator = Paginator(convs, 15)
    page = request.GET.get('page', 1)
    page_obj = paginator.get_page(page)

    return render(request, 'chat/historique.html', {'page_obj': page_obj})


# ─────────────────────────────────────────────────────────────────────────────
# BIBLIOTHÈQUE JURIDIQUE
# ─────────────────────────────────────────────────────────────────────────────

def bibliotheque(request):
    """Bibliothèque des documents juridiques indexés."""
    qs = DocumentJuridique.objects.filter(est_indexe=True)

    domaine = request.GET.get('domaine', '')
    type_doc = request.GET.get('type', '')
    q = request.GET.get('q', '')

    if domaine:
        qs = qs.filter(domaine=domaine)
    if type_doc:
        qs = qs.filter(type_doc=type_doc)
    if q:
        qs = qs.filter(Q(titre__icontains=q) | Q(reference_off__icontains=q))

    paginator = Paginator(qs, 12)
    page = request.GET.get('page', 1)
    page_obj = paginator.get_page(page)

    return render(request, 'documents/bibliotheque.html', {
        'page_obj': page_obj,
        'domaine_actif': domaine,
        'type_actif': type_doc,
        'query': q,
        'domaine_choices': DocumentJuridique.DOMAINE_CHOICES,
        'type_choices': DocumentJuridique.TYPE_CHOICES,
    })


def detail_document(request, doc_id):
    """Détail d'un document juridique."""
    doc = get_object_or_404(DocumentJuridique, id=doc_id, est_indexe=True)
    return render(request, 'documents/detail.html', {'doc': doc})


# ─────────────────────────────────────────────────────────────────────────────
# PANNEAU ADMIN
# ─────────────────────────────────────────────────────────────────────────────

@admin_requis
def admin_dashboard(request):
    """Dashboard administrateur."""
    now = timezone.now()
    debut_jour = now.replace(hour=0, minute=0, second=0)

    stats = {
        'nb_users': CustomUser.objects.filter(is_active=True).count(),
        'nb_docs': DocumentJuridique.objects.count(),
        'nb_docs_indexes': DocumentJuridique.objects.filter(est_indexe=True).count(),
        'nb_conversations': Conversation.objects.count(),
        'nb_messages': Message.objects.count(),
        'nb_messages_jour': Message.objects.filter(created_at__gte=debut_jour).count(),
        'nb_convs_jour': Conversation.objects.filter(created_at__gte=debut_jour).count(),
    }

    # Modèle actif
    model_actif = ModelInfo.objects.filter(est_actif=True).first()

    # Derniers utilisateurs
    derniers_users = CustomUser.objects.order_by('-date_joined')[:5]

    # Dernières conversations
    dernieres_convs = Conversation.objects.order_by('-created_at')[:5]

    return render(request, 'admin_panel/dashboard.html', {
        'stats': stats,
        'model_actif': model_actif,
        'derniers_users': derniers_users,
        'dernieres_convs': dernieres_convs,
    })


@admin_requis
def admin_documents(request):
    """Gestion des documents par l'admin."""
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.uploade_par = request.user
            doc.save()
            # Indexation en arrière-plan
            _indexer_document_async(doc.id)
            messages.success(request, f"Document '{doc.titre}' uploadé. Indexation en cours...")
            return redirect('admin_documents')
        else:
            messages.error(request, "Erreur dans le formulaire d'upload.")
    else:
        form = DocumentUploadForm()

    docs = DocumentJuridique.objects.all().order_by('-date_upload')
    return render(request, 'admin_panel/documents.html', {'docs': docs, 'form': form})


def _indexer_document_async(doc_id):
    """Indexe un document dans FAISS en arrière-plan."""
    def _run():
        try:
            from camlaw_engine.rag_pipeline import RAGPipeline
            doc = DocumentJuridique.objects.get(id=doc_id)
            pipeline = RAGPipeline.get_instance()
            if doc.fichier_pdf:
                nb_chunks = pipeline.add_document(doc.fichier_pdf.path, {
                    'titre': doc.titre,
                    'type_doc': doc.type_doc,
                    'domaine': doc.domaine,
                    'reference': doc.reference_off,
                    'doc_id': str(doc.id),
                })
                doc.nb_chunks = nb_chunks
                doc.est_indexe = True
                doc.date_indexation = timezone.now()
                doc.save()
                logger.info(f"Document {doc.titre} indexé: {nb_chunks} chunks.")
        except Exception as e:
            logger.error(f"Erreur indexation document {doc_id}: {e}")
    t = threading.Thread(target=_run, daemon=True)
    t.start()


@admin_requis
def admin_utilisateurs(request):
    """Gestion des utilisateurs."""
    users = CustomUser.objects.all().order_by('-date_joined')
    paginator = Paginator(users, 20)
    page_obj = paginator.get_page(request.GET.get('page', 1))
    return render(request, 'admin_panel/utilisateurs.html', {'page_obj': page_obj})


@admin_requis
def admin_conversations(request):
    """Historique de toutes les conversations."""
    convs = Conversation.objects.all().select_related('utilisateur').order_by('-created_at')
    paginator = Paginator(convs, 20)
    page_obj = paginator.get_page(request.GET.get('page', 1))
    return render(request, 'admin_panel/conversations.html', {'page_obj': page_obj})


@admin_requis
def admin_entrainement(request):
    """Page de suivi et lancement du fine-tuning LLM."""
    historique_modeles = ModelInfo.objects.all().order_by('-date_train')[:10]
    model_actif = ModelInfo.objects.filter(est_actif=True).first()
    return render(request, 'admin_panel/entrainement.html', {
        'historique_modeles': historique_modeles,
        'model_actif': model_actif,
    })


# ─────────────────────────────────────────────────────────────────────────────
# API CHAT
# ─────────────────────────────────────────────────────────────────────────────

@require_http_methods(['POST'])
def api_chat_message(request):
    """Endpoint POST pour envoyer un message et obtenir une réponse."""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'erreur': 'JSON invalide.'}, status=400)

    query   = data.get('query', '').strip()
    conv_id = data.get('conv_id')

    if not query:
        return JsonResponse({'erreur': 'La question est vide.'}, status=400)

    # Obtenir ou créer la conversation
    conversation = _get_or_create_conversation(request, conv_id, query)

    # Sauvegarder le message utilisateur
    msg_user = Message.objects.create(
        conversation=conversation,
        role='USER',
        contenu=query
    )

    # Générer la réponse IA
    try:
        from camlaw_engine.rag_pipeline import RAGPipeline
        pipeline = RAGPipeline.get_instance()
        result = pipeline.generate_answer(query)
    except Exception as e:
        logger.error(f"Erreur génération réponse: {e}")
        result = {
            'reponse': (
                "Je suis désolé, une erreur technique s'est produite. "
                "Veuillez réessayer dans quelques instants."
            ),
            'references': [],
            'confiance': 0.0,
            'sources': [],
            'tokens_utilises': 0,
            'temps_ms': 0,
        }

    # Sauvegarder la réponse
    msg_bot = Message.objects.create(
        conversation=conversation,
        role='ASSISTANT',
        contenu=result['reponse'],
        references=result.get('references', []),
        sources=result.get('sources', []),
        confiance=result.get('confiance'),
        tokens=result.get('tokens_utilises'),
        temps_ms=result.get('temps_ms'),
    )

    # Mettre à jour la conversation
    conversation.nb_messages = Message.objects.filter(conversation=conversation).count()
    conversation.updated_at = timezone.now()
    if conversation.titre == 'Nouvelle conversation':
        conversation.titre = query[:100]
    conversation.save()

    return JsonResponse({
        'conv_id': conversation.id,
        'msg_id': msg_bot.id,
        'reponse': result['reponse'],
        'references': result.get('references', []),
        'sources': result.get('sources', []),
        'confiance': result.get('confiance', 0),
        'tokens': result.get('tokens_utilises', 0),
        'temps_ms': result.get('temps_ms', 0),
    })


def api_chat_stream(request):
    """Endpoint SSE pour le streaming de réponse mot par mot."""
    query   = request.GET.get('query', '').strip()
    conv_id = request.GET.get('conv_id', '')

    if not query:
        def _empty():
            yield 'data: {"erreur": "Question vide."}\n\n'
        return StreamingHttpResponse(_empty(), content_type='text/event-stream')

    conversation = _get_or_create_conversation(request, conv_id, query)

    # Message utilisateur
    Message.objects.create(conversation=conversation, role='USER', contenu=query)

    def event_stream():
        try:
            from camlaw_engine.rag_pipeline import RAGPipeline
            pipeline = RAGPipeline.get_instance()

            # Auto-initialisation si le pipeline n'est pas encore prêt
            if not pipeline.is_ready():
                yield f'data: {json.dumps({"token": "Initialisation du modèle IA en cours... ", "done": False})}\n\n'
                try:
                    pipeline.initialize()
                except Exception as init_err:
                    logger.error(f"Init pipeline: {init_err}")

            result   = pipeline.generate_answer(query)
            reponse  = result.get('reponse', '')

            # Simuler streaming mot par mot
            mots = reponse.split(' ')
            for i, mot in enumerate(mots):
                texte = mot + (' ' if i < len(mots) - 1 else '')
                payload = json.dumps({'token': texte, 'done': False})
                yield f'data: {payload}\n\n'
                time.sleep(0.03)

            # Sauvegarder réponse complète
            msg_bot = Message.objects.create(
                conversation=conversation,
                role='ASSISTANT',
                contenu=reponse,
                references=result.get('references', []),
                sources=result.get('sources', []),
                confiance=result.get('confiance'),
                tokens=result.get('tokens_utilises'),
                temps_ms=result.get('temps_ms'),
            )
            conversation.nb_messages = Message.objects.filter(conversation=conversation).count()
            if conversation.titre == 'Nouvelle conversation':
                conversation.titre = query[:100]
            conversation.save()

            fin = json.dumps({
                'done': True,
                'msg_id': msg_bot.id,
                'conv_id': conversation.id,
                'references': result.get('references', []),
                'sources': result.get('sources', []),
                'confiance': result.get('confiance', 0),
                'tokens': result.get('tokens_utilises', 0),
                'temps_ms': result.get('temps_ms', 0),
            })
            yield f'data: {fin}\n\n'

        except Exception as e:
            logger.error(f"Erreur SSE: {e}")
            erreur_msg = "Je suis désolé, une erreur est survenue. Veuillez réessayer."
            for mot in erreur_msg.split(' '):
                yield f'data: {json.dumps({"token": mot + " ", "done": False})}\n\n'
                time.sleep(0.05)
            yield f'data: {json.dumps({"done": True, "conv_id": conversation.id, "references": [], "sources": [], "confiance": 0})}\n\n'

    response = StreamingHttpResponse(event_stream(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


def _get_or_create_conversation(request, conv_id, query):
    """Obtient une conversation existante ou en crée une nouvelle."""
    if conv_id:
        try:
            if request.user.is_authenticated:
                return Conversation.objects.get(id=conv_id, utilisateur=request.user)
            else:
                if not request.session.session_key:
                    request.session.create()
                return Conversation.objects.get(id=conv_id, session_key=request.session.session_key)
        except Conversation.DoesNotExist:
            pass

    if request.user.is_authenticated:
        return Conversation.objects.create(
            utilisateur=request.user,
            titre=query[:100],
        )
    else:
        if not request.session.session_key:
            request.session.create()
        return Conversation.objects.create(
            session_key=request.session.session_key,
            titre=query[:100],
        )


def api_conversations(request):
    """Liste des conversations de l'utilisateur."""
    if not request.user.is_authenticated:
        return JsonResponse({'conversations': []})

    convs = Conversation.objects.filter(
        utilisateur=request.user, est_archivee=False
    ).order_by('-updated_at')[:20]

    data = [
        {
            'id': c.id,
            'titre': c.titre,
            'domaine': c.domaine,
            'nb_messages': c.nb_messages,
            'updated_at': c.updated_at.isoformat(),
        }
        for c in convs
    ]
    return JsonResponse({'conversations': data})


@require_http_methods(['DELETE'])
@connexion_requise_api
def api_supprimer_conversation(request, conv_id):
    """Supprime une conversation."""
    try:
        conv = Conversation.objects.get(id=conv_id, utilisateur=request.user)
        conv.delete()
        return JsonResponse({'succes': True})
    except Conversation.DoesNotExist:
        return JsonResponse({'erreur': 'Conversation non trouvée.'}, status=404)


@require_http_methods(['POST'])
def api_feedback(request):
    """Enregistre un feedback sur un message."""
    try:
        data   = json.loads(request.body)
        msg_id = data.get('msg_id')
        valeur = data.get('valeur')  # 'UTILE' | 'PAS_UTILE'

        if not msg_id:
            return JsonResponse({'erreur': 'msg_id requis.'}, status=400)
        if valeur not in ('UTILE', 'PAS_UTILE'):
            return JsonResponse({'erreur': "valeur doit être 'UTILE' ou 'PAS_UTILE'."}, status=400)

        # Vérifier que le message appartient à cet utilisateur (ou cette session)
        msg = Message.objects.select_related('conversation').get(id=msg_id)
        conv = msg.conversation
        if request.user.is_authenticated:
            if conv.utilisateur and conv.utilisateur != request.user:
                return JsonResponse({'erreur': 'Accès interdit.'}, status=403)
        else:
            session_key = request.session.session_key or ''
            if conv.session_key and conv.session_key != session_key:
                return JsonResponse({'erreur': 'Accès interdit.'}, status=403)

        msg.feedback = valeur
        msg.save()
        return JsonResponse({'succes': True})
    except Message.DoesNotExist:
        return JsonResponse({'erreur': 'Message introuvable.'}, status=404)
    except Exception as e:
        return JsonResponse({'erreur': str(e)}, status=400)


# ─────────────────────────────────────────────────────────────────────────────
# API DOCUMENTS
# ─────────────────────────────────────────────────────────────────────────────

def api_documents(request):
    """Liste des documents indexés."""
    docs = DocumentJuridique.objects.filter(est_indexe=True).values(
        'id', 'titre', 'type_doc', 'domaine', 'nb_chunks', 'reference_off', 'date_upload'
    )
    return JsonResponse({'documents': list(docs)})


@admin_requis
def api_reindexer_document(request, doc_id):
    """Ré-indexe un document."""
    if request.method != 'POST':
        return JsonResponse({'erreur': 'Méthode non autorisée.'}, status=405)
    doc = get_object_or_404(DocumentJuridique, id=doc_id)
    doc.est_indexe = False
    doc.save()
    _indexer_document_async(doc.id)
    return JsonResponse({'succes': True, 'message': f'Ré-indexation de "{doc.titre}" lancée.'})


# ─────────────────────────────────────────────────────────────────────────────
# API MODÈLE LLM
# ─────────────────────────────────────────────────────────────────────────────

def api_model_info(request):
    """Informations sur le modèle LLM actif."""
    try:
        from camlaw_engine.rag_pipeline import RAGPipeline
        pipeline = RAGPipeline.get_instance()
        llm_info = pipeline.llm.get_model_info() if pipeline.llm else {}
    except Exception:
        llm_info = {}

    model_db = ModelInfo.objects.filter(est_actif=True).first()
    return JsonResponse({
        'llm': llm_info,
        'db': {
            'version':      model_db.version if model_db else 'N/A',
            'date_train':   model_db.date_train.isoformat() if model_db else None,
            'nb_documents': model_db.nb_documents if model_db else 0,
            'nb_tokens':    model_db.nb_tokens if model_db else 0,
        } if model_db else {},
    })


def api_model_status(request):
    """Statut du chargement du modèle IA."""
    try:
        from camlaw_engine.rag_pipeline import RAGPipeline
        pipeline = RAGPipeline.get_instance()
        return JsonResponse({
            'llm_charge': pipeline.llm.is_loaded() if pipeline.llm else False,
            'rag_charge': pipeline.index_charge,
            'pret':       pipeline.is_ready(),
        })
    except Exception as e:
        return JsonResponse({'llm_charge': False, 'rag_charge': False, 'pret': False, 'erreur': str(e)})


def api_stats(request):
    """Statistiques globales."""
    return JsonResponse({
        'nb_documents':   DocumentJuridique.objects.filter(est_indexe=True).count(),
        'nb_conversations': Conversation.objects.count(),
        'nb_messages':    Message.objects.count(),
        'nb_utilisateurs': CustomUser.objects.filter(is_active=True).count(),
    })


# ─────────────────────────────────────────────────────────────────────────────
# API ADMIN — ENTRAÎNEMENT LLM
# ─────────────────────────────────────────────────────────────────────────────

_training_progress = {'en_cours': False, 'progression': 0, 'log': [], 'erreur': None}


@admin_requis
def api_lancer_entrainement(request):
    """Lance le fine-tuning du LLM."""
    if request.method != 'POST':
        return JsonResponse({'erreur': 'POST requis.'}, status=405)

    if _training_progress['en_cours']:
        return JsonResponse({'erreur': 'Entraînement déjà en cours.'}, status=409)

    data   = json.loads(request.body) if request.body else {}
    epochs = int(data.get('epochs', 3))
    batch  = int(data.get('batch_size', 4))

    def _run_training():
        global _training_progress
        _training_progress.update({'en_cours': True, 'progression': 0, 'log': [], 'erreur': None})
        try:
            import subprocess, sys
            cmd = [sys.executable, 'manage.py', 'train_model', f'--epochs={epochs}', f'--batch-size={batch}']
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                _training_progress['log'].append(line.strip())
                if 'Epoch' in line and '/' in line:
                    parts = line.split('/')
                    try:
                        current = int(parts[0].split()[-1])
                        total   = int(parts[1].split()[0])
                        _training_progress['progression'] = int(current / total * 100)
                    except Exception:
                        pass
            proc.wait()
        except Exception as e:
            _training_progress['erreur'] = str(e)
        finally:
            _training_progress['en_cours'] = False
            _training_progress['progression'] = 100

    t = threading.Thread(target=_run_training, daemon=True)
    t.start()
    return JsonResponse({'succes': True, 'message': "Entraînement lancé en arrière-plan."})


def api_progression_entrainement(request):
    """SSE : progression du fine-tuning."""
    def _stream():
        dernier_idx = 0
        while True:
            nouveaux_logs = _training_progress['log'][dernier_idx:]
            for log in nouveaux_logs:
                yield f"data: {json.dumps({'log': log, 'progression': _training_progress['progression'], 'en_cours': _training_progress['en_cours']})}\n\n"
            dernier_idx = len(_training_progress['log'])

            if not _training_progress['en_cours']:
                yield f"data: {json.dumps({'done': True, 'progression': 100, 'en_cours': False})}\n\n"
                break
            time.sleep(1)

    response = StreamingHttpResponse(_stream(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    return response


# ─────────────────────────────────────────────────────────────────────────────
# ERREURS
# ─────────────────────────────────────────────────────────────────────────────

def error_404(request, exception=None):
    return render(request, 'errors/404.html', status=404)


def error_500(request):
    return render(request, 'errors/500.html', status=500)
