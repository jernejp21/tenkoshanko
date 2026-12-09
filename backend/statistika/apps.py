from django.apps import AppConfig


class StatistikaConfig(AppConfig):
    name = 'statistika'

    def ready(self):
        from django.utils.autoreload import file_changed

        from .translations import clear_on_change

        file_changed.connect(clear_on_change, dispatch_uid='statistika_translations_changed')
