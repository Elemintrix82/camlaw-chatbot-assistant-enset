"""
Migration initiale CamLaw AI Assistant
"""
import django.contrib.auth.models
import django.contrib.auth.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.CreateModel(
            name='CustomUser',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('password', models.CharField(max_length=128, verbose_name='password')),
                ('last_login', models.DateTimeField(blank=True, null=True, verbose_name='last login')),
                ('is_superuser', models.BooleanField(default=False, verbose_name='superuser status')),
                ('username', models.CharField(error_messages={'unique': 'A user with that username already exists.'}, max_length=150, unique=True, validators=[django.contrib.auth.validators.UnicodeUsernameValidator()], verbose_name='username')),
                ('first_name', models.CharField(blank=True, max_length=150, verbose_name='first name')),
                ('last_name', models.CharField(blank=True, max_length=150, verbose_name='last name')),
                ('email', models.EmailField(blank=True, max_length=254, verbose_name='email address')),
                ('is_staff', models.BooleanField(default=False, verbose_name='staff status')),
                ('is_active', models.BooleanField(default=True, verbose_name='active')),
                ('date_joined', models.DateTimeField(default=django.utils.timezone.now, verbose_name='date joined')),
                ('role', models.CharField(choices=[('ADMIN', 'Administrateur'), ('JURISTE', 'Juriste'), ('UTILISATEUR', 'Utilisateur')], default='UTILISATEUR', max_length=20)),
                ('profession', models.CharField(blank=True, choices=[('avocat', 'Avocat'), ('juge', 'Juge'), ('notaire', 'Notaire'), ('etudiant', 'Étudiant en droit'), ('entreprise', 'Entreprise'), ('citoyen', 'Citoyen'), ('autre', 'Autre')], default='citoyen', max_length=20)),
                ('organisation', models.CharField(blank=True, max_length=200, null=True)),
                ('telephone', models.CharField(blank=True, max_length=20, null=True)),
                ('est_verifie', models.BooleanField(default=False)),
                ('avatar', models.ImageField(blank=True, null=True, upload_to='avatars/')),
                ('bio', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('groups', models.ManyToManyField(blank=True, related_name='user_set', related_query_name='user', to='auth.group', verbose_name='groups')),
                ('user_permissions', models.ManyToManyField(blank=True, related_name='user_set', related_query_name='user', to='auth.permission', verbose_name='user permissions')),
            ],
            options={'verbose_name': 'Utilisateur', 'verbose_name_plural': 'Utilisateurs'},
            managers=[('objects', django.contrib.auth.models.UserManager())],
        ),
        migrations.CreateModel(
            name='DocumentJuridique',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('titre', models.CharField(max_length=500)),
                ('type_doc', models.CharField(choices=[('DECRET', 'Décret'), ('LOI', 'Loi'), ('CODE', 'Code'), ('ARRETE', 'Arrêté'), ('CONSTITUTION', 'Constitution'), ('JURISPRUDENCE', 'Jurisprudence'), ('AUTRE', 'Autre')], default='AUTRE', max_length=20)),
                ('domaine', models.CharField(choices=[('CIVIL', 'Droit Civil'), ('PENAL', 'Droit Pénal'), ('COMMERCIAL', 'Droit Commercial'), ('FISCAL', 'Droit Fiscal'), ('ADMINISTRATIF', 'Droit Administratif'), ('FONCIER', 'Droit Foncier'), ('TRAVAIL', 'Droit du Travail'), ('FONCTION_PUBLIQUE', 'Fonction Publique'), ('AUTRE', 'Autre')], default='AUTRE', max_length=20)),
                ('fichier_pdf', models.FileField(blank=True, null=True, upload_to='documents/')),
                ('texte_extrait', models.TextField(blank=True)),
                ('nb_chunks', models.IntegerField(default=0)),
                ('est_indexe', models.BooleanField(default=False)),
                ('date_document', models.DateField(blank=True, null=True)),
                ('reference_off', models.CharField(blank=True, max_length=200)),
                ('description', models.TextField(blank=True)),
                ('date_upload', models.DateTimeField(auto_now_add=True)),
                ('date_indexation', models.DateTimeField(blank=True, null=True)),
                ('uploade_par', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='documents_uploades', to=settings.AUTH_USER_MODEL)),
            ],
            options={'verbose_name': 'Document Juridique', 'verbose_name_plural': 'Documents Juridiques', 'ordering': ['-date_upload']},
        ),
        migrations.CreateModel(
            name='Conversation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('titre', models.CharField(default='Nouvelle conversation', max_length=300)),
                ('domaine', models.CharField(blank=True, max_length=50)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('nb_messages', models.IntegerField(default=0)),
                ('est_archivee', models.BooleanField(default=False)),
                ('session_key', models.CharField(blank=True, max_length=40)),
                ('utilisateur', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='conversations', to=settings.AUTH_USER_MODEL)),
            ],
            options={'verbose_name': 'Conversation', 'verbose_name_plural': 'Conversations', 'ordering': ['-updated_at']},
        ),
        migrations.CreateModel(
            name='Message',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role', models.CharField(choices=[('USER', 'Utilisateur'), ('ASSISTANT', 'Assistant'), ('SYSTEM', 'Système')], max_length=10)),
                ('contenu', models.TextField()),
                ('references', models.JSONField(blank=True, default=list)),
                ('sources', models.JSONField(blank=True, default=list)),
                ('confiance', models.FloatField(blank=True, null=True)),
                ('tokens', models.IntegerField(blank=True, null=True)),
                ('temps_ms', models.IntegerField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('feedback', models.CharField(blank=True, choices=[('UTILE', 'Utile'), ('PAS_UTILE', 'Pas utile')], max_length=10, null=True)),
                ('conversation', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='messages', to='camlaw_app.conversation')),
            ],
            options={'verbose_name': 'Message', 'verbose_name_plural': 'Messages', 'ordering': ['created_at']},
        ),
        migrations.CreateModel(
            name='FeedbackMessage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('note', models.IntegerField(default=3)),
                ('commentaire', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('message', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='feedbacks', to='camlaw_app.message')),
                ('utilisateur', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={'verbose_name': 'Feedback', 'verbose_name_plural': 'Feedbacks'},
        ),
        migrations.CreateModel(
            name='ModelInfo',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('version', models.CharField(max_length=50)),
                ('date_train', models.DateTimeField(default=django.utils.timezone.now)),
                ('nb_documents', models.IntegerField(default=0)),
                ('nb_tokens', models.IntegerField(default=0)),
                ('accuracy', models.FloatField(blank=True, null=True)),
                ('est_actif', models.BooleanField(default=True)),
                ('parametres', models.JSONField(default=dict)),
                ('notes', models.TextField(blank=True)),
            ],
            options={'verbose_name': 'Information Modèle', 'verbose_name_plural': 'Informations Modèle', 'ordering': ['-date_train']},
        ),
    ]
