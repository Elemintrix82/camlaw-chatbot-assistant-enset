"""
CamLaw AI Assistant — Décorateurs personnalisés
"""
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.http import JsonResponse


def admin_requis(view_func):
    """Exige que l'utilisateur soit admin CamLaw."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('connexion')
        if request.user.role != 'ADMIN':
            messages.error(request, "Accès réservé aux administrateurs.")
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def connexion_requise_api(view_func):
    """Pour les vues API : retourne 401 JSON si non authentifié."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'erreur': 'Authentification requise.'}, status=401)
        return view_func(request, *args, **kwargs)
    return wrapper


def juriste_ou_admin(view_func):
    """Exige juriste ou admin."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('connexion')
        if request.user.role not in ('ADMIN', 'JURISTE'):
            messages.error(request, "Accès réservé aux juristes et administrateurs.")
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper
