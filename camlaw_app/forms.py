"""
CamLaw AI Assistant — Formulaires
"""
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import CustomUser, DocumentJuridique

# Classe CSS commune pour tous les champs (compilée dans tailwind.css via .input-field)
_INPUT_CSS = 'input-field'


class InscriptionForm(UserCreationForm):
    email        = forms.EmailField(required=True, label="Adresse email")
    first_name   = forms.CharField(max_length=100, required=True, label="Prénom")
    last_name    = forms.CharField(max_length=100, required=True, label="Nom")
    profession   = forms.ChoiceField(choices=CustomUser.PROFESSION_CHOICES, label="Profession")
    organisation = forms.CharField(max_length=200, required=False, label="Organisation (optionnel)")
    telephone    = forms.CharField(max_length=20, required=False, label="Téléphone (optionnel)")

    class Meta:
        model  = CustomUser
        fields = ('username', 'first_name', 'last_name', 'email', 'profession',
                  'organisation', 'telephone', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': _INPUT_CSS})

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.role  = 'UTILISATEUR'
        if commit:
            user.save()
        return user


class ConnexionForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': _INPUT_CSS})


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model  = DocumentJuridique
        fields = ('titre', 'type_doc', 'domaine', 'fichier_pdf',
                  'date_document', 'reference_off', 'description')
        widgets = {
            'titre':         forms.TextInput(attrs={'placeholder': 'Ex: Décret N° 94/199 du 07/10/1994'}),
            'reference_off': forms.TextInput(attrs={'placeholder': 'Ex: N° 94/199'}),
            'description':   forms.Textarea(attrs={'rows': 3}),
            'date_document': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if hasattr(field.widget, 'attrs'):
                existing = field.widget.attrs.get('class', '')
                field.widget.attrs['class'] = (f'{existing} {_INPUT_CSS}').strip()


class ProfilForm(forms.ModelForm):
    class Meta:
        model  = CustomUser
        fields = ('first_name', 'last_name', 'email', 'profession',
                  'organisation', 'telephone', 'bio', 'avatar')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if hasattr(field.widget, 'attrs'):
                field.widget.attrs.update({'class': _INPUT_CSS})
