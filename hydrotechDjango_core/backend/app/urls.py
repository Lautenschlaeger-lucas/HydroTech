from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import TokenRefreshView
from rota_fuga.views import rota_fuga, zonas_risco, status as rota_status
from rota_fuga.bloqueios import BloqueioListCreateView, BloqueioConfirmarView, BloqueioLiberarView
from rota_fuga.seguranca import PontoSegurancaListCreateView, PontoSegurancaDetailView
from usuarios.views import (
    UsuarioCreatedListView,
    UsuarioRetriveUpdateDestroyView,
    AuthLoginView,
    AuthRegisterView,
    UsuarioMeView,
)
from rios.views import (
    RiosListCreateView, 
    RiosRetrieveUpdateDestroyView, 
    PontoRiscoFavoriteView,
    PontoRiscoAlertView,
    PontoRiscoListCreateView,
    PontoRiscoRetrieveUpdateDestroyView,
    RiosPublicoListView,
    PontoRiscoPublicoListView,
    RiosGeminiDescriptionView,
    PublicSummaryView,
    HealthCheckView,
)


urlpatterns = [
    path('rota-fuga', rota_fuga, name='rota-fuga'),
    path('zonas-risco', zonas_risco, name='zonas-risco'),
    path('status', rota_status, name='rota-status'),
    path('bloqueios/', BloqueioListCreateView.as_view(), name='bloqueios'),
    path('bloqueios/<int:pk>/confirmar/', BloqueioConfirmarView.as_view(), name='bloqueio-confirmar'),
    path('bloqueios/<int:pk>/liberar/', BloqueioLiberarView.as_view(), name='bloqueio-liberar'),
    path('pontos-seguranca/', PontoSegurancaListCreateView.as_view(), name='pontos-seguranca'),
    path('pontos-seguranca/<int:pk>/', PontoSegurancaDetailView.as_view(), name='ponto-seguranca-detail'),
    path('admin/', admin.site.urls),
    path('usuarios/', UsuarioCreatedListView.as_view(), name='usuario-list-create'),
    path('usuarios/<int:pk>/', UsuarioRetriveUpdateDestroyView.as_view(), name='usuario-detail-view'),
    path('auth/login/', AuthLoginView.as_view(), name='auth-login'),
    path('auth/register/', AuthRegisterView.as_view(), name='auth-register'),
    path('auth/me/', UsuarioMeView.as_view(), name='auth-me'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='auth-refresh'),

    path('rios/', RiosListCreateView.as_view(), name='rios-list-create'),
    path('rios/<int:pk>/', RiosRetrieveUpdateDestroyView.as_view(), name='rios-detail-view'),
    path('rios/<int:pk>/descricao-gemini/', RiosGeminiDescriptionView.as_view(), name='rios-gemini-description'),
    path('pontos-risco/<int:pk>/favorite/', PontoRiscoFavoriteView.as_view(), name='pontos-risco-favorite'),
    path('pontos-risco/<int:pk>/alert/', PontoRiscoAlertView.as_view(), name='pontos-risco-alert'),
    
    path('rios/<int:rio_id>/pontos-risco/', PontoRiscoListCreateView.as_view(), name='ponto-risco-list-create'),
    path('pontos-risco/<int:pk>/', PontoRiscoRetrieveUpdateDestroyView.as_view(), name='ponto-risco-detail'),

    # Public Endpoints
    path('publico/rios/', RiosPublicoListView.as_view(), name='rios-publico-list'),
    path('publico/rios/<int:rio_id>/pontos-risco/', PontoRiscoPublicoListView.as_view(), name='ponto-risco-publico-list'),
    path('publico/rios/<int:pk>/descricao-gemini/', RiosGeminiDescriptionView.as_view(), name='rios-gemini-description-publico'),
    path('publico/summary/', PublicSummaryView.as_view(), name='public-summary'),
    path('health/', HealthCheckView.as_view(), name='health-check'),

    path('sensores/', include('sensores.urls')),
]

