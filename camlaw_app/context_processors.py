"""
CamLaw AI Assistant — Processeurs de contexte template
"""
from camlaw_app.models import DocumentJuridique, Conversation, CustomUser


def camlaw_context(request):
    """Injecte des données globales dans tous les templates."""
    ctx = {
        'app_name': 'CamLaw AI Assistant',
        'app_version': '1.0',
        'app_tagline': "L'Intelligence Juridique Camerounaise",
    }

    try:
        ctx['nb_documents_indexes'] = DocumentJuridique.objects.filter(est_indexe=True).count()
        ctx['nb_total_conversations'] = Conversation.objects.count()
        ctx['nb_utilisateurs'] = CustomUser.objects.filter(is_active=True).count()
    except Exception:
        ctx['nb_documents_indexes'] = 0
        ctx['nb_total_conversations'] = 0
        ctx['nb_utilisateurs'] = 0

    if request.user.is_authenticated:
        try:
            ctx['nb_mes_conversations'] = Conversation.objects.filter(
                utilisateur=request.user, est_archivee=False
            ).count()
        except Exception:
            ctx['nb_mes_conversations'] = 0

    return ctx
