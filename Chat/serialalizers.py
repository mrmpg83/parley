from rest_framework import serializers
from django.urls import reverse
from .models import message


class messageSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source='author.username', read_only=True)
    attachment_url = serializers.SerializerMethodField()
    is_image = serializers.SerializerMethodField()

    class Meta:
        model = message
        fields = ['author', 'content', 'timestamp', 'attachment_url', 'attachment_name', 'attachment_type', 'is_image']

    def get_attachment_url(self, obj):
        if not obj.attachment:
            return None
        return reverse('download_attachment', kwargs={'message_id': obj.pk})

    def get_is_image(self, obj):
        return obj.attachment_type.startswith('image/')