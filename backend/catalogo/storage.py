"""Almacenamiento persistente de imágenes de productos en Supabase Storage."""

import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from rest_framework.exceptions import ValidationError

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def validate_product_image(uploaded_file):
    """Valida formato (JPG/JPEG/PNG/WEBP) y tamaño máximo (5 MB)."""
    if uploaded_file.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError({"imagen": "La imagen no puede superar los 5 MB."})
    ext = Path(uploaded_file.name or "").suffix.lower()
    content_type = (getattr(uploaded_file, "content_type", "") or "").lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError({"imagen": "Formato no permitido. Usa JPG, JPEG, PNG o WEBP."})
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise ValidationError({"imagen": "Tipo de archivo no permitido. Usa JPG, JPEG, PNG o WEBP."})
    return ext, content_type or "application/octet-stream"


def _supabase_config():
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "productos").strip() or "productos"
    return url, key, bucket


def upload_product_image(uploaded_file) -> str:
    """Sube la imagen validada a Supabase Storage y devuelve su URL pública."""
    ext, content_type = validate_product_image(uploaded_file)
    supabase_url, service_key, bucket = _supabase_config()
    if not supabase_url or not service_key:
        raise ValidationError({
            "imagen": "El almacenamiento de imágenes en Supabase no está configurado (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY)."
        })

    object_path = f"productos/{uuid.uuid4().hex}{ext}"
    endpoint = f"{supabase_url}/storage/v1/object/{urllib.parse.quote(bucket)}/{object_path}"
    data = uploaded_file.read()
    req = urllib.request.Request(
        endpoint,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {service_key}",
            "apikey": service_key,
            "Content-Type": content_type,
            "x-upsert": "false",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status not in (200, 201):
                raise ValidationError({"imagen": "No se pudo guardar la imagen en Supabase Storage."})
    except urllib.error.URLError as exc:
        raise ValidationError({"imagen": "Error de conexión al subir la imagen a Supabase Storage."}) from exc

    return f"{supabase_url}/storage/v1/object/public/{urllib.parse.quote(bucket)}/{object_path}"


def delete_product_image(imagen_url: str) -> None:
    """Elimina una imagen previa de Supabase Storage si pertenece al bucket configurado."""
    if not imagen_url:
        return
    supabase_url, service_key, bucket = _supabase_config()
    if not supabase_url or not service_key:
        return
    prefix = f"{supabase_url}/storage/v1/object/public/{urllib.parse.quote(bucket)}/"
    if not imagen_url.startswith(prefix):
        return
    object_path = imagen_url[len(prefix):]
    endpoint = f"{supabase_url}/storage/v1/object/{urllib.parse.quote(bucket)}/{object_path}"
    req = urllib.request.Request(
        endpoint,
        method="DELETE",
        headers={
            "Authorization": f"Bearer {service_key}",
            "apikey": service_key,
        },
    )
    try:
        urllib.request.urlopen(req, timeout=10).close()
    except urllib.error.URLError:
        # No bloquea la actualización del producto si el objeto ya no existe en Storage.
        pass
