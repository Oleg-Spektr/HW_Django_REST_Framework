import re
from rest_framework.serializers import ValidationError


class YoutubeUrlValidator:
    def __init__(self, field):
        self.field = field

    def __call__(self, value):
        field_value = dict(value).get(self.field)
        if not field_value:
            return

        # Находим все URL-ссылки в тексте поля
        urls = re.findall(r'https?://[^\s,;"\'<>]+', str(field_value))
        for url in urls:
            if 'youtube.com' not in url and 'youtu.be' not in url:
                raise ValidationError(
                    f'Поле "{self.field}" может содержать ссылки только на youtube.com.'
                )
