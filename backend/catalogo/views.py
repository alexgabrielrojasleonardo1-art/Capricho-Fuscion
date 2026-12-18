from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from usuarios.permissions import RoleModelPermissions

from .models import Categoria, EstacionPreparacion, Producto
from .serializers import CategoriaSerializer, EstacionPreparacionSerializer, ProductoSerializer


class EstacionPreparacionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = EstacionPreparacion.objects.filter(activa=True)
    serializer_class = EstacionPreparacionSerializer
    permission_classes = (IsAuthenticated, RoleModelPermissions)


class CategoriaViewSet(viewsets.ModelViewSet):
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer

    def perform_destroy(self, instance):
        # DELETE conserva historial y referencias, marcando la categoría como inactiva.
        instance.activa = False
        instance.save(update_fields=("activa", "actualizada_en"))


class ProductoViewSet(viewsets.ModelViewSet):
    queryset = Producto.objects.select_related("categoria").all()
    serializer_class = ProductoSerializer

    def perform_destroy(self, instance):
        # DELETE conserva historial y referencias, marcando el producto como no disponible.
        instance.disponible = False
        instance.save(update_fields=("disponible", "actualizado_en"))
