from django.apps import AppConfig


class CatalogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "catalog"
    verbose_name = "Каталог фильмов"

    def ready(self):
        from django.db.backends.signals import connection_created

        connection_created.connect(install_casefold)


def install_casefold(sender, connection, **kwargs):
    # Стандартный LIKE в SQLite не меняет регистр кириллицы.
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "CASEFOLD", 1, lambda s: s.casefold() if s else s, deterministic=True
        )
