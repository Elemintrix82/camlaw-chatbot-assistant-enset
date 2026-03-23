"""
CamLaw AI Assistant — Modèles de données
"""
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('ADMIN', 'Administrateur'),
        ('JURISTE', 'Juriste'),
        ('UTILISATEUR', 'Utilisateur'),
    ]
    PROFESSION_CHOICES = [
        ('avocat', 'Avocat'),
        ('juge', 'Juge'),
        ('notaire', 'Notaire'),
        ('etudiant', 'Étudiant en droit'),
        ('entreprise', 'Entreprise'),
        ('citoyen', 'Citoyen'),
        ('autre', 'Autre'),
    ]

    role        = models.CharField(max_length=20, choices=ROLE_CHOICES, default='UTILISATEUR')
    profession  = models.CharField(max_length=20, choices=PROFESSION_CHOICES, default='citoyen', blank=True)
    organisation= models.CharField(max_length=200, blank=True, null=True)
    telephone   = models.CharField(max_length=20, blank=True, null=True)
    est_verifie = models.BooleanField(default=False)
    avatar      = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio         = models.TextField(blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def is_admin(self):
        return self.role == 'ADMIN'

    @property
    def is_juriste(self):
        return self.role == 'JURISTE'


class DocumentJuridique(models.Model):
    TYPE_CHOICES = [
        ('DECRET', 'Décret'),
        ('LOI', 'Loi'),
        ('CODE', 'Code'),
        ('ARRETE', 'Arrêté'),
        ('CONSTITUTION', 'Constitution'),
        ('JURISPRUDENCE', 'Jurisprudence'),
        ('AUTRE', 'Autre'),
    ]
    DOMAINE_CHOICES = [
        ('CIVIL', 'Droit Civil'),
        ('PENAL', 'Droit Pénal'),
        ('COMMERCIAL', 'Droit Commercial'),
        ('FISCAL', 'Droit Fiscal'),
        ('ADMINISTRATIF', 'Droit Administratif'),
        ('FONCIER', 'Droit Foncier'),
        ('TRAVAIL', 'Droit du Travail'),
        ('FONCTION_PUBLIQUE', 'Fonction Publique'),
        ('AUTRE', 'Autre'),
    ]

    titre          = models.CharField(max_length=500)
    type_doc       = models.CharField(max_length=20, choices=TYPE_CHOICES, default='AUTRE')
    domaine        = models.CharField(max_length=20, choices=DOMAINE_CHOICES, default='AUTRE')
    fichier_pdf    = models.FileField(upload_to='documents/', blank=True, null=True)
    texte_extrait  = models.TextField(blank=True)
    nb_chunks      = models.IntegerField(default=0)
    est_indexe     = models.BooleanField(default=False)
    date_document  = models.DateField(blank=True, null=True)
    reference_off  = models.CharField(max_length=200, blank=True)
    description    = models.TextField(blank=True)
    uploade_par    = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True,
        related_name='documents_uploades'
    )
    date_upload    = models.DateTimeField(auto_now_add=True)
    date_indexation= models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = 'Document Juridique'
        verbose_name_plural = 'Documents Juridiques'
        ordering = ['-date_upload']

    def __str__(self):
        return f"{self.titre} ({self.get_type_doc_display()})"

    @property
    def badge_couleur(self):
        couleurs = {
            'CIVIL': '#007A5E',
            'PENAL': '#CE1126',
            'COMMERCIAL': '#1E3A5F',
            'FISCAL': '#B8860B',
            'ADMINISTRATIF': '#6B46C1',
            'FONCIER': '#92400E',
            'TRAVAIL': '#D97706',
            'FONCTION_PUBLIQUE': '#374151',
            'AUTRE': '#6B7280',
        }
        return couleurs.get(self.domaine, '#6B7280')


class Conversation(models.Model):
    utilisateur = models.ForeignKey(
        CustomUser, on_delete=models.CASCADE, null=True, blank=True,
        related_name='conversations'
    )
    titre       = models.CharField(max_length=300, default='Nouvelle conversation')
    domaine     = models.CharField(max_length=50, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)
    nb_messages = models.IntegerField(default=0)
    est_archivee= models.BooleanField(default=False)
    session_key = models.CharField(max_length=40, blank=True)  # Pour utilisateurs anonymes

    class Meta:
        verbose_name = 'Conversation'
        verbose_name_plural = 'Conversations'
        ordering = ['-updated_at']

    def __str__(self):
        user = self.utilisateur.username if self.utilisateur else 'Anonyme'
        return f"Conv. {self.id} — {user}: {self.titre[:50]}"


class Message(models.Model):
    ROLE_CHOICES = [
        ('USER', 'Utilisateur'),
        ('ASSISTANT', 'Assistant'),
        ('SYSTEM', 'Système'),
    ]
    FEEDBACK_CHOICES = [
        ('UTILE', 'Utile'),
        ('PAS_UTILE', 'Pas utile'),
    ]

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    role         = models.CharField(max_length=10, choices=ROLE_CHOICES)
    contenu      = models.TextField()
    references   = models.JSONField(default=list, blank=True)
    sources      = models.JSONField(default=list, blank=True)
    confiance    = models.FloatField(null=True, blank=True)
    tokens       = models.IntegerField(null=True, blank=True)
    temps_ms     = models.IntegerField(null=True, blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)
    feedback     = models.CharField(
        max_length=10, choices=FEEDBACK_CHOICES, blank=True, null=True
    )

    class Meta:
        verbose_name = 'Message'
        verbose_name_plural = 'Messages'
        ordering = ['created_at']

    def __str__(self):
        return f"[{self.get_role_display()}] Conv.{self.conversation_id}: {self.contenu[:60]}"


class FeedbackMessage(models.Model):
    message      = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='feedbacks')
    utilisateur  = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True
    )
    note         = models.IntegerField(default=3)  # 1-5
    commentaire  = models.TextField(blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Feedback'
        verbose_name_plural = 'Feedbacks'

    def __str__(self):
        return f"Feedback {self.note}/5 — Message {self.message_id}"


class ModelInfo(models.Model):
    version      = models.CharField(max_length=50)
    date_train   = models.DateTimeField(default=timezone.now)
    nb_documents = models.IntegerField(default=0)
    nb_tokens    = models.IntegerField(default=0)
    accuracy     = models.FloatField(null=True, blank=True)
    est_actif    = models.BooleanField(default=True)
    parametres   = models.JSONField(default=dict)
    notes        = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Information Modèle'
        verbose_name_plural = 'Informations Modèle'
        ordering = ['-date_train']

    def __str__(self):
        return f"CamLaw {self.version} — {self.date_train.strftime('%d/%m/%Y')}"

    def save(self, *args, **kwargs):
        if self.est_actif:
            ModelInfo.objects.filter(est_actif=True).update(est_actif=False)
        super().save(*args, **kwargs)
