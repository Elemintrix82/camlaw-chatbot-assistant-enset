"""
CamLaw AI Assistant — URLs de l'application
"""
from django.urls import path
from . import views

urlpatterns = [
    # Pages publiques
    path('', views.landing, name='landing'),
    path('inscription/', views.inscription, name='inscription'),
    path('connexion/', views.connexion, name='connexion'),
    path('deconnexion/', views.deconnexion, name='deconnexion'),

    # Dashboard utilisateur
    path('dashboard/', views.dashboard, name='dashboard'),

    # Chat
    path('chat/', views.chat_interface, name='chat_interface'),
    path('chat/historique/', views.historique_conversations, name='historique'),

    # Bibliothèque juridique
    path('bibliotheque/', views.bibliotheque, name='bibliotheque'),
    path('bibliotheque/<int:doc_id>/', views.detail_document, name='detail_document'),

    # Panneau Admin CamLaw
    path('admin-camlaw/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-camlaw/documents/', views.admin_documents, name='admin_documents'),
    path('admin-camlaw/utilisateurs/', views.admin_utilisateurs, name='admin_utilisateurs'),
    path('admin-camlaw/conversations/', views.admin_conversations, name='admin_conversations'),
    path('admin-camlaw/entrainement/', views.admin_entrainement, name='admin_entrainement'),

    # API Chat
    path('api/chat/message/', views.api_chat_message, name='api_chat_message'),
    path('api/chat/stream/', views.api_chat_stream, name='api_chat_stream'),
    path('api/chat/conversations/', views.api_conversations, name='api_conversations'),
    path('api/chat/conv/<int:conv_id>/', views.api_supprimer_conversation, name='api_supprimer_conversation'),
    path('api/chat/feedback/', views.api_feedback, name='api_feedback'),

    # API Documents
    path('api/documents/', views.api_documents, name='api_documents'),
    path('api/documents/<int:doc_id>/reindex/', views.api_reindexer_document, name='api_reindexer_document'),

    # API Modèle
    path('api/model/info/', views.api_model_info, name='api_model_info'),
    path('api/model/status/', views.api_model_status, name='api_model_status'),
    path('api/statut/', views.api_model_status, name='api_statut'),  # Alias
    path('api/stats/', views.api_stats, name='api_stats'),

    # API Admin Entraînement
    path('api/admin/train/', views.api_lancer_entrainement, name='api_lancer_entrainement'),
    path('api/admin/train/progress/', views.api_progression_entrainement, name='api_progression_entrainement'),
]
