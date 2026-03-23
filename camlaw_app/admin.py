"""
CamLaw AI Assistant — Administration Django
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, DocumentJuridique, Conversation, Message, FeedbackMessage, ModelInfo


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display  = ('username', 'email', 'first_name', 'last_name', 'role', 'profession', 'est_verifie')
    list_filter   = ('role', 'profession', 'est_verifie', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    fieldsets     = UserAdmin.fieldsets + (
        ('Profil CamLaw', {'fields': ('role', 'profession', 'organisation', 'telephone', 'est_verifie', 'bio', 'avatar')}),
    )


@admin.register(DocumentJuridique)
class DocumentJuridiqueAdmin(admin.ModelAdmin):
    list_display  = ('titre', 'type_doc', 'domaine', 'est_indexe', 'nb_chunks', 'date_upload')
    list_filter   = ('type_doc', 'domaine', 'est_indexe')
    search_fields = ('titre', 'reference_off')
    readonly_fields = ('date_upload', 'date_indexation', 'nb_chunks')


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display  = ('id', 'utilisateur', 'titre', 'domaine', 'nb_messages', 'created_at')
    list_filter   = ('domaine', 'est_archivee')
    search_fields = ('titre', 'utilisateur__username')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display  = ('id', 'conversation', 'role', 'contenu_court', 'confiance', 'created_at')
    list_filter   = ('role', 'feedback')
    search_fields = ('contenu',)
    readonly_fields = ('created_at',)

    def contenu_court(self, obj):
        return obj.contenu[:80]
    contenu_court.short_description = 'Contenu'


@admin.register(FeedbackMessage)
class FeedbackMessageAdmin(admin.ModelAdmin):
    list_display = ('message', 'utilisateur', 'note', 'created_at')
    list_filter  = ('note',)


@admin.register(ModelInfo)
class ModelInfoAdmin(admin.ModelAdmin):
    list_display  = ('version', 'date_train', 'nb_documents', 'nb_tokens', 'accuracy', 'est_actif')
    list_filter   = ('est_actif',)
    readonly_fields = ('date_train',)
