from django.urls import path
from .whatsapp import WhatsAppSimulacaoView
from .views import (
    SensorListCreateView,
    SensorRetrieveUpdateDestroyView,
    SensorGroupListCreateView,
    SensorGroupRetrieveUpdateDestroyView,
    LeituraListCreateView,
    LeituraRetrieveDestroyView,
    PrevisaoPontoRiscoView,
)


urlpatterns = [
    path('simulacao/<int:ponto_id>/whatsapp/', WhatsAppSimulacaoView.as_view(), name='whatsapp-simulacao'),
    path('previsao/ponto-risco/<int:ponto_id>/', PrevisaoPontoRiscoView.as_view(), name='previsao-ponto-risco'),
    path('', SensorListCreateView.as_view(), name='sensor-list-create'),
    path('<int:pk>/', SensorRetrieveUpdateDestroyView.as_view(), name='sensor-detail'),
    path(
        '<int:sensor_id>/leituras/',
        LeituraListCreateView.as_view(),
        name='leitura-list-create',
    ),
    path('leituras/<int:pk>/', LeituraRetrieveDestroyView.as_view(), name='leitura-detail'),

    path('grupos/', SensorGroupListCreateView.as_view(), name='grupo-list-create'),
    path('grupos/<int:pk>/', SensorGroupRetrieveUpdateDestroyView.as_view(), name='grupo-detail'),
]
