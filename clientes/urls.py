from django.urls import path

from . import views

app_name = "clientes"

urlpatterns = [
    path("", views.lista_y_alta, name="lista"),
    path("<int:pk>/editar/", views.editar, name="editar"),
    path("<int:pk>/eliminar/", views.eliminar, name="eliminar"),
]
