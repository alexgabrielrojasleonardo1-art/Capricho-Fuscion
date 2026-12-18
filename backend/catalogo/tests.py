from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db.models.deletion import ProtectedError
from django.test import RequestFactory, SimpleTestCase, TestCase
from rest_framework.test import APIClient

from .models import Categoria, Producto
from usuarios.models import CodigoRol, Rol, UsuarioRol
from usuarios.permissions import RoleModelPermissions


class CatalogoStructureAndPermissionTests(SimpleTestCase):
    def test_modelos_tienen_baja_logica_y_relacion_protegida(self):
        self.assertTrue(Categoria._meta.get_field("activa").default)
        self.assertTrue(Producto._meta.get_field("disponible").default)
        self.assertEqual(Producto._meta.get_field("categoria").remote_field.on_delete.__name__, "PROTECT")
        self.assertEqual(Producto._meta.get_field("precio").max_digits, 10)

    def test_delete_de_catalogo_solicita_permiso_change_y_conserva_fila(self):
        user = type("User", (), {"is_authenticated": True, "pk": None,
                                  "has_perm": lambda self, permission: permission == "catalogo.change_categoria"})()
        request = RequestFactory().delete("/api/catalogo/categorias/1/")
        request.user = user
        view = type("View", (), {"queryset": Categoria.objects.all(), "action": "destroy"})()
        self.assertTrue(RoleModelPermissions().has_permission(request, view))

    def test_delete_de_otros_modulos_sigue_bloqueado(self):
        from usuarios.models import Usuario

        user = type("User", (), {"is_authenticated": True, "pk": None,
                                  "has_perm": lambda self, permission: True})()
        request = RequestFactory().delete("/api/usuarios/1/")
        request.user = user
        view = type("View", (), {"queryset": Usuario.objects.all(), "action": "destroy"})()
        self.assertFalse(RoleModelPermissions().has_permission(request, view))


class CatalogoModelTests(TestCase):
    def test_producto_pertenece_a_categoria_y_precio_es_decimal(self):
        categoria = Categoria.objects.create(nombre="Bebidas")
        producto = Producto.objects.create(categoria=categoria, nombre="Agua", precio=Decimal("3.50"))
        self.assertEqual(producto.precio, Decimal("3.50"))
        self.assertEqual(categoria.productos.get(), producto)

    def test_categoria_no_se_elimina_mientras_tenga_productos(self):
        categoria = Categoria.objects.create(nombre="Postres")
        Producto.objects.create(categoria=categoria, nombre="Torta", precio=Decimal("8.00"))
        with self.assertRaises(ProtectedError):
            categoria.delete()


class CatalogoAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(username="catalogo-test")
        self.admin = get_user_model().objects.create_superuser(username="catalogo-test-admin")

    def grant(self, *codenames):
        self.user.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="catalogo", codename__in=codenames
        ))
        self.client.force_authenticate(self.user)

    def user_for_role(self, code, *codenames):
        role, _ = Rol.objects.get_or_create(codigo=code)
        role.permisos.set(Permission.objects.filter(
            content_type__app_label="catalogo", codename__in=codenames
        ))
        user = get_user_model().objects.create_user(username=f"catalogo-{code}")
        UsuarioRol.asignar(actor=self.admin, usuario=user, rol=role)
        return user

    def test_api_exige_autenticacion_y_permiso_de_django(self):
        self.assertEqual(self.client.get("/api/catalogo/categorias/").status_code, 401)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post("/api/catalogo/categorias/", {"nombre": "Bebidas"}).status_code, 403)

    def test_estaciones_son_consultables_solo_con_permiso_y_sin_escritura(self):
        self.assertEqual(self.client.get("/api/catalogo/estaciones/").status_code, 401)
        self.grant("view_estacionpreparacion")
        response = self.client.get("/api/catalogo/estaciones/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({item["codigo"] for item in response.data}, {"COCINA", "BARRA"})
        self.assertEqual(self.client.post("/api/catalogo/estaciones/", {}, format="json").status_code, 403)

    def test_categoria_crud_y_baja_logica(self):
        self.grant("view_categoria", "add_categoria", "change_categoria")
        response = self.client.post("/api/catalogo/categorias/", {"nombre": "Bebidas"}, format="json")
        self.assertEqual(response.status_code, 201)
        category_id = response.data["id"]
        self.assertEqual(self.client.get("/api/catalogo/categorias/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/catalogo/categorias/{category_id}/").status_code, 200)
        self.assertEqual(self.client.patch(
            f"/api/catalogo/categorias/{category_id}/", {"descripcion": "Frías"}, format="json"
        ).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/catalogo/categorias/{category_id}/").status_code, 204)
        self.assertFalse(Categoria.objects.get(pk=category_id).activa)

    def test_producto_crud_con_permisos_y_baja_logica(self):
        categoria = Categoria.objects.create(nombre="Platos")
        self.grant("view_producto", "add_producto", "change_producto")
        response = self.client.post("/api/catalogo/productos/", {
            "categoria": categoria.pk, "nombre": "Arroz", "precio": "12.50",
            "modalidad_preparacion": "SIN_PREPARACION"
        }, format="json")
        self.assertEqual(response.status_code, 201)
        product_id = response.data["id"]
        self.assertEqual(self.client.get("/api/catalogo/productos/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/catalogo/productos/{product_id}/").data["categoria"], categoria.pk)
        self.assertEqual(self.client.patch(
            f"/api/catalogo/productos/{product_id}/", {"precio": "13.00"}, format="json"
        ).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/catalogo/productos/{product_id}/").status_code, 204)
        self.assertFalse(Producto.objects.get(pk=product_id).disponible)

    def test_rechaza_precio_negativo(self):
        categoria = Categoria.objects.create(nombre="Platos")
        self.grant("add_producto")
        response = self.client.post("/api/catalogo/productos/", {
            "categoria": categoria.pk, "nombre": "Inválido", "precio": "-1.00"
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_supervisor_puede_operar_catalogo_por_rol(self):
        user = self.user_for_role(
            CodigoRol.SUPERVISOR,
            "view_categoria", "add_categoria", "change_categoria",
            "view_producto", "add_producto", "change_producto",
        )
        self.client.force_authenticate(user)
        response = self.client.post("/api/catalogo/categorias/", {"nombre": "Entradas"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get("/api/catalogo/categorias/").status_code, 200)

    def test_cajero_no_puede_escribir_en_catalogo(self):
        user = self.user_for_role(CodigoRol.CAJERO, "view_categoria", "view_producto")
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get("/api/catalogo/categorias/").status_code, 200)
        response = self.client.post(
            "/api/catalogo/categorias/", {"nombre": "cajero-no-escritura"}, format="json"
        )
        self.assertEqual(response.status_code, 403)


class ProductoImagenAPITests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from .models import ModalidadPreparacion

        Usuario = get_user_model()

        call_command("seed_roles")
        call_command("seed_role_permissions")
        self.client = APIClient()
        self.superuser = Usuario.objects.create_superuser("admin_img", "admin_img@capricho.local", "AdminPass123!")
        self.supervisor = Usuario.objects.create_user("sup_img", "sup_img@capricho.local", "SupPass123!")
        UsuarioRol.asignar(actor=self.superuser, usuario=self.supervisor, rol=Rol.objects.get(codigo=CodigoRol.SUPERVISOR))
        self.categoria = Categoria.objects.create(nombre="Bebidas")
        self.producto = Producto.objects.create(
            categoria=self.categoria,
            nombre="Chicha Morada",
            precio="8.00",
            modalidad_preparacion=ModalidadPreparacion.SIN_PREPARACION,
        )

    def test_subir_reemplazar_y_quitar_imagen_producto(self):
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_authenticate(self.supervisor)
        img1 = SimpleUploadedFile("chicha.jpg", b"fake-jpeg-bytes", content_type="image/jpeg")
        with patch("catalogo.views.upload_product_image", return_value="https://example.supabase.co/storage/v1/object/public/productos/a.jpg"):
            res_up = self.client.post(f"/api/catalogo/productos/{self.producto.pk}/imagen/", {"imagen": img1}, format="multipart")
        self.assertEqual(res_up.status_code, 200)
        self.assertEqual(res_up.data["imagen_url"], "https://example.supabase.co/storage/v1/object/public/productos/a.jpg")

        img2 = SimpleUploadedFile("chicha2.webp", b"fake-webp-bytes", content_type="image/webp")
        with patch("catalogo.views.upload_product_image", return_value="https://example.supabase.co/storage/v1/object/public/productos/b.webp"), \
             patch("catalogo.views.delete_product_image") as mock_del:
            res_rep = self.client.post(f"/api/catalogo/productos/{self.producto.pk}/imagen/", {"imagen": img2}, format="multipart")
        self.assertEqual(res_rep.status_code, 200)
        self.assertEqual(res_rep.data["imagen_url"], "https://example.supabase.co/storage/v1/object/public/productos/b.webp")
        mock_del.assert_called_once_with("https://example.supabase.co/storage/v1/object/public/productos/a.jpg")

        with patch("catalogo.views.delete_product_image") as mock_del:
            res_del = self.client.delete(f"/api/catalogo/productos/{self.producto.pk}/imagen/")
        self.assertEqual(res_del.status_code, 200)
        self.assertEqual(res_del.data["imagen_url"], "")
        mock_del.assert_called_once_with("https://example.supabase.co/storage/v1/object/public/productos/b.webp")

    def test_rechaza_formato_invalido_y_supera_5mb(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_authenticate(self.supervisor)
        bad_ext = SimpleUploadedFile("script.txt", b"hello", content_type="text/plain")
        res_ext = self.client.post(f"/api/catalogo/productos/{self.producto.pk}/imagen/", {"imagen": bad_ext}, format="multipart")
        self.assertEqual(res_ext.status_code, 400)

        too_big = SimpleUploadedFile("big.png", b"x" * (5 * 1024 * 1024 + 1), content_type="image/png")
        res_big = self.client.post(f"/api/catalogo/productos/{self.producto.pk}/imagen/", {"imagen": too_big}, format="multipart")
        self.assertEqual(res_big.status_code, 400)
