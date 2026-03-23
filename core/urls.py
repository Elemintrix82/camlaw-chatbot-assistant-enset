"""
CamLaw AI Assistant — URLs principales
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.urls import re_path
from django.views.static import serve

urlpatterns = [
    path('admin-camlaw-ai/', admin.site.urls),
    path('', include('camlaw_app.urls')),
    
    # Routes pour servir les fichiers statiques et média en mode DEBUG
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
    
    path('__reload__/', include('django_browser_reload.urls')),
]
                                                                                           
# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)


handler404 = 'camlaw_app.views.error_404'
handler500 = 'camlaw_app.views.error_500'
