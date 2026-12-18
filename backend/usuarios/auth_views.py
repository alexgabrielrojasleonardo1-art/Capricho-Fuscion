from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


class CurrentUserView(APIView):
    """Perfil mínimo del usuario autenticado para adaptar la navegación del cliente."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        responses=inline_serializer(
            name="CurrentUser",
            fields={
                "id": serializers.IntegerField(),
                "username": serializers.CharField(),
                "first_name": serializers.CharField(),
                "last_name": serializers.CharField(),
                "is_superuser": serializers.BooleanField(),
                "roles": serializers.ListField(child=inline_serializer(
                    name="CurrentUserRole",
                    fields={"codigo": serializers.CharField(), "nombre": serializers.CharField()},
                )),
            },
        )
    )

    def get(self, request):
        roles = request.user.roles_asignados.filter(activo=True).select_related("rol")
        return Response({
            "id": request.user.pk,
            "username": request.user.get_username(),
            "first_name": request.user.first_name,
            "last_name": request.user.last_name,
            "is_superuser": request.user.is_superuser,
            "roles": [
                {"codigo": assignment.rol.codigo, "nombre": assignment.rol.get_codigo_display()}
                for assignment in roles
            ],
        })
