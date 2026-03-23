#!/usr/bin/env python
"""CamLaw AI Assistant — Utilitaire de gestion Django"""
import os
import sys


def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
    # Désactiver les backends TF/JAX pour éviter le conflit Keras 3 / transformers
    os.environ.setdefault('USE_TF', '0')
    os.environ.setdefault('USE_JAX', '0')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Django introuvable. Activez votre environnement virtuel : "
            "venv\\Scripts\\activate (Windows) ou source venv/bin/activate (Linux/Mac)"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
