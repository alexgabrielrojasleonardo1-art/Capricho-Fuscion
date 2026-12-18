"""Serializadores para gestión administrativa de usuarios y asignación de roles."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Rol, UsuarioRol

Usuario = get_user_model()


class RolSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source="get_codigo_display", read_only=True)

    class Meta:
        model = Rol
        fields = ("id", "codigo", "nombre")
        read_only_fields = fields


class UsuarioRolSerializer(serializers.ModelSerializer):
    rol_codigo = serializers.CharField(source="rol.codigo", read_only=True)
    rol_nombre = serializers.CharField(source="rol.get_codigo_display", read_only=True)
    asignado_por_username = serializers.CharField(source="asignado_por.username", read_only=True)

    class Meta:
        model = UsuarioRol
        fields = ("id", "rol", "rol_codigo", "rol_nombre", "activo", "asignado_en", "asignado_por_username")
        read_only_fields = fields


class UsuarioListSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = (
            "id", "username", "first_name", "last_name", "email",
            "is_active", "is_superuser", "date_joined", "roles",
        )
        read_only_fields = fields

    def get_roles(self, obj):
        asignaciones = obj.roles_asignados.filter(activo=True).select_related("rol")
        return [
            {
                "id": a.rol_id,
                "codigo": a.rol.codigo,
                "nombre": a.rol.get_codigo_display(),
            }
            for a in asignaciones
        ]


class UsuarioCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = Usuario
        fields = ("id", "username", "password", "first_name", "last_name", "email", "is_active")
        read_only_fields = ("id",)

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = Usuario(**validated_data)
        user.set_password(password)
        user.save()
        return user


class UsuarioUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = ("first_name", "last_name", "email", "is_active")


class AsignarRolInputSerializer(serializers.Serializer):
    rol_id = serializers.IntegerField(min_value=1)


class ResetPasswordInputSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_password(self, value):
        validate_password(value)
        return value
