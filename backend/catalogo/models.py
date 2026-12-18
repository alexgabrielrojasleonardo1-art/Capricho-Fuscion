"""Categorías y productos del catálogo comercial."""

from django.core.validators import MinValueValidator
from django.db import models


class ModalidadPreparacion(models.TextChoices):
    SIN_PREPARACION = "SIN_PREPARACION", "Sin preparación"
    POR_ESTACION = "POR_ESTACION", "Por estación"


class EstacionPreparacion(models.Model):
    class Codigo(models.TextChoices):
        COCINA = "COCINA", "Cocina"
        BARRA = "BARRA", "Barra"

    codigo = models.CharField(max_length=20, choices=Codigo.choices, unique=True)
    nombre = models.CharField(max_length=50)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ("codigo",)
        verbose_name = "estación de preparación"
        verbose_name_plural = "estaciones de preparación"

    def __str__(self):
        return self.nombre


class TipoOpcionPersonalizacion(models.TextChoices):
    MODIFICACION = "MODIFICACION", "Modificación sin costo"
    ADICIONAL = "ADICIONAL", "Adicional con costo"


class OpcionPersonalizacion(models.Model):
    producto = models.ForeignKey("catalogo.Producto", on_delete=models.CASCADE, related_name="opciones")
    nombre = models.CharField(max_length=120)
    tipo = models.CharField(
        max_length=20,
        choices=TipoOpcionPersonalizacion.choices,
        default=TipoOpcionPersonalizacion.MODIFICACION,
    )
    precio_adicional = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    habilitada_qr = models.BooleanField(default=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ("tipo", "nombre", "pk")
        constraints = [
            models.UniqueConstraint(fields=("producto", "nombre"), name="uniq_opcion_producto_nombre"),
        ]
        verbose_name = "opción de personalización"
        verbose_name_plural = "opciones de personalización"

    def __str__(self):
        return f"{self.producto.nombre}: {self.nombre}"


class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True)
    activa = models.BooleanField(default=True)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("nombre",)
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.nombre


class TipoOpcionPersonalizacion(models.TextChoices):
    MODIFICACION = "MODIFICACION", "Modificación sin costo"
    ADICIONAL = "ADICIONAL", "Adicional con costo"


class OpcionPersonalizacion(models.Model):
    producto = models.ForeignKey("catalogo.Producto", on_delete=models.CASCADE, related_name="opciones")
    nombre = models.CharField(max_length=120)
    tipo = models.CharField(
        max_length=20,
        choices=TipoOpcionPersonalizacion.choices,
        default=TipoOpcionPersonalizacion.MODIFICACION,
    )
    precio_adicional = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    habilitada_qr = models.BooleanField(default=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ("tipo", "nombre", "pk")
        constraints = [
            models.UniqueConstraint(fields=("producto", "nombre"), name="uniq_opcion_producto_nombre"),
        ]
        verbose_name = "opción de personalización"
        verbose_name_plural = "opciones de personalización"

    def __str__(self):
        return f"{self.producto.nombre}: {self.nombre}"


class Producto(models.Model):
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="productos")
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    ingredientes = models.TextField(blank=True, default="")
    descripcion_interna = models.TextField(blank=True, default="")
    precio = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    disponible = models.BooleanField(default=True)
    imagen_url = models.URLField(max_length=500, blank=True, default="")
    modalidad_preparacion = models.CharField(
        max_length=20,
        choices=ModalidadPreparacion.choices,
        null=True,
        blank=True,
        help_text="Vacío indica que el producto aún no tiene una ruta de preparación configurada.",
    )
    estaciones = models.ManyToManyField(
        EstacionPreparacion,
        blank=True,
        related_name="productos",
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("categoria__nombre", "nombre")
        constraints = [models.UniqueConstraint(fields=("categoria", "nombre"), name="uniq_producto_categoria_nombre")]
        verbose_name = "producto"
        verbose_name_plural = "productos"

    def __str__(self):
        return self.nombre


class TipoOpcionPersonalizacion(models.TextChoices):
    MODIFICACION = "MODIFICACION", "Modificación sin costo"
    ADICIONAL = "ADICIONAL", "Adicional con costo"


class OpcionPersonalizacion(models.Model):
    producto = models.ForeignKey("catalogo.Producto", on_delete=models.CASCADE, related_name="opciones")
    nombre = models.CharField(max_length=120)
    tipo = models.CharField(
        max_length=20,
        choices=TipoOpcionPersonalizacion.choices,
        default=TipoOpcionPersonalizacion.MODIFICACION,
    )
    precio_adicional = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    habilitada_qr = models.BooleanField(default=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ("tipo", "nombre", "pk")
        constraints = [
            models.UniqueConstraint(fields=("producto", "nombre"), name="uniq_opcion_producto_nombre"),
        ]
        verbose_name = "opción de personalización"
        verbose_name_plural = "opciones de personalización"

    def __str__(self):
        return f"{self.producto.nombre}: {self.nombre}"
