"""Endpoints administrativos para usuarios y roles."""

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from auditoria.services import registrar_evento

from .models import CodigoRol, Rol, UsuarioRol
from .permissions import RoleModelPermissions
from .serializers import (
    AsignarRolInputSerializer,
    ResetPasswordInputSerializer,
    RolSerializer,
    UsuarioCreateSerializer,
    UsuarioListSerializer,
    UsuarioUpdateSerializer,
)

Usuario = get_user_model()


class RolViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Rol.objects.filter(codigo__in=CodigoRol.values).order_by("codigo")
    serializer_class = RolSerializer
    permission_classes = (IsAuthenticated, RoleModelPermissions)


class UsuarioViewSet(viewsets.ModelViewSet):
    queryset = Usuario.objects.prefetch_related("roles_asignados__rol").all().order_by("username")
    permission_classes = (IsAuthenticated, RoleModelPermissions)
    http_method_names = ("get", "post", "patch", "head", "options")
    role_action_permissions = {
        "asignar_rol": "usuarios.assign_user_roles",
        "revocar_rol": "usuarios.assign_user_roles",
        "restablecer_password": "usuarios.change_usuario",
    }

    def get_serializer_class(self):
        if self.action == "create":
            return UsuarioCreateSerializer
        if self.action in {"partial_update", "update"}:
            return UsuarioUpdateSerializer
        return UsuarioListSerializer

    def perform_create(self, serializer):
        usuario = serializer.save()
        registrar_evento(
            actor=self.request.user,
            entidad="usuarios.Usuario",
            objeto_id=usuario.pk,
            accion="crear",
            despues={"username": usuario.username, "is_active": usuario.is_active},
        )

    def perform_update(self, serializer):
        usuario = self.get_object()
        antes = {
            "first_name": usuario.first_name,
            "last_name": usuario.last_name,
            "email": usuario.email,
            "is_active": usuario.is_active,
        }
        actualizado = serializer.save()
        registrar_evento(
            actor=self.request.user,
            entidad="usuarios.Usuario",
            objeto_id=actualizado.pk,
            accion="actualizar",
            antes=antes,
            despues={
                "first_name": actualizado.first_name,
                "last_name": actualizado.last_name,
                "email": actualizado.email,
                "is_active": actualizado.is_active,
            },
        )

    @action(detail=True, methods=("post",), url_path="asignar-rol")
    def asignar_rol(self, request, pk=None):
        usuario = self.get_object()
        serializer = AsignarRolInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rol = get_object_or_404(Rol, pk=serializer.validated_data["rol_id"])
        try:
            UsuarioRol.asignar(actor=request.user, usuario=usuario, rol=rol)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        registrar_evento(
            actor=request.user,
            entidad="usuarios.UsuarioRol",
            objeto_id=f"{usuario.pk}:{rol.pk}",
            accion="asignar_rol",
            despues={"usuario": usuario.username, "rol": rol.codigo},
        )
        usuario.refresh_from_db()
        return Response(UsuarioListSerializer(usuario).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=("post",), url_path="restablecer-password")
    def restablecer_password(self, request, pk=None):
        usuario = self.get_object()
        serializer = ResetPasswordInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario.set_password(serializer.validated_data["password"])
        usuario.save(update_fields=("password",))
        registrar_evento(
            actor=request.user,
            entidad="usuarios.Usuario",
            objeto_id=usuario.pk,
            accion="restablecer_password",
            despues={"username": usuario.username},
        )
        return Response({"detail": "Contraseña actualizada."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=("post",), url_path="revocar-rol")
    def revocar_rol(self, request, pk=None):
        usuario = self.get_object()
        serializer = AsignarRolInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rol = get_object_or_404(Rol, pk=serializer.validated_data["rol_id"])
        try:
            UsuarioRol.revocar(actor=request.user, usuario=usuario, rol=rol)
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except UsuarioRol.DoesNotExist:
            return Response({"detail": "El usuario no tiene ese rol asignado."}, status=status.HTTP_404_NOT_FOUND)
        registrar_evento(
            actor=request.user,
            entidad="usuarios.UsuarioRol",
            objeto_id=f"{usuario.pk}:{rol.pk}",
            accion="revocar_rol",
            despues={"usuario": usuario.username, "rol": rol.codigo},
        )
        usuario.refresh_from_db()
        return Response(UsuarioListSerializer(usuario).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=("post",), url_path="restablecer-password")
    def restablecer_password(self, request, pk=None):
        usuario = self.get_object()
        serializer = ResetPasswordInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario.set_password(serializer.validated_data["password"])
        usuario.save(update_fields=("password",))
        registrar_evento(
            actor=request.user,
            entidad="usuarios.Usuario",
            objeto_id=usuario.pk,
            accion="restablecer_password",
            despues={"username": usuario.username},
        )
        return Response({"detail": "Contraseña actualizada."}, status=status.HTTP_200_OK)
