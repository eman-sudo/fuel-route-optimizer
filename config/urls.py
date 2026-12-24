from django.urls import path
from routing import views

urlpatterns = [
    path("api/v1/route/optimize/", views.OptimizeView.as_view()),
    path("api/v1/route/map/<str:plan_id>/", views.map_view, name="map"),
]
