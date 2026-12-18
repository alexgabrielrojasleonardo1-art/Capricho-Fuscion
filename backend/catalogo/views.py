from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from usuarios.permissions import RoleModelPermissions

from .models import Categoria, EstacionPreparacion, OpcionPersonalizacion, Producto
from .serializers import (
    CategoriaSerializer,
    EstacionPreparacionSerializer,
    OpcionPersonalizacionSerializer,
    ProductoSerializer,
)
from .storage import delete_product_image, upload_product_image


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
    queryset = Producto.objects.select_related("categoria").prefetch_related("opciones").all()
    serializer_class = ProductoSerializer
    role_action_permissions = {
        "imagen": "catalogo.change_producto",
        "opciones": "catalogo.change_producto",
        "eliminar_opcion": "catalogo.change_producto",
    }

    def perform_destroy(self, instance):
        # DELETE conserva historial y referencias, marcando el producto como no disponible.
        instance.disponible = False
        instance.save(update_fields=("disponible", "actualizado_en"))

    @action(detail=True, methods=("post", "delete"), url_path="imagen", parser_classes=[MultiPartParser])
    def imagen(self, request, pk=None):
        producto = self.get_object()
        if request.method == "DELETE":
            if producto.imagen_url:
                delete_product_image(producto.imagen_url)
                producto.imagen_url = ""
                producto.save(update_fields=("imagen_url", "actualizado_en"))
            return Response(self.get_serializer(producto).data, status=status.HTTP_200_OK)

        uploaded = request.FILES.get("imagen")
        if uploaded is None:
            return Response({"imagen": "Selecciona una imagen para subir."}, status=status.HTTP_400_BAD_REQUEST)
        nueva_url = upload_product_image(uploaded)
        anterior_url = producto.imagen_url
        producto.imagen_url = nueva_url
        producto.save(update_fields=("imagen_url", "actualizado_en"))
        if anterior_url and anterior_url != nueva_url:
            delete_product_image(anterior_url)
        return Response(self.get_serializer(producto).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=("post",), url_path="opciones")
    def opciones(self, request, pk=None):
        producto = self.get_object()
        serializer = OpcionPersonalizacionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        opcion = OpcionPersonalizacion.objects.create(producto=producto, **serializer.validated_data)
        return Response(OpcionPersonalizacionSerializer(opcion).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=("delete",), url_path=r"opciones/(?P<opcion_id>\d+)")
    def eliminar_opcion(self, request, pk=None, opcion_id=None):
        producto = self.get_object()
        opcion = producto.opciones.filter(pk=opcion_id).first()
        if opcion is None:
            return Response({"detail": "Opción no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        opcion.activa = False
        opcion.save(update_fields=("activa",))
        return Response(status=status.HTTP_204_NO_CONTENT)
