from rest_framework import serializers
from materials.models import Course, Lesson, Subscription
from materials.validators import YoutubeUrlValidator


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = '__all__'
        validators = [
            YoutubeUrlValidator(field='video_url'),
            YoutubeUrlValidator(field='description'),
        ]


class CourseSerializer(serializers.ModelSerializer):
    lessons_count = serializers.SerializerMethodField()
    lessons = LessonSerializer(many=True, read_only=True)
    is_subscribed = serializers.SerializerMethodField()

    def get_lessons_count(self, obj):
        return obj.lessons.count()

    def get_is_subscribed(self, obj):
        user = self.context.get('request').user
        if user and user.is_authenticated:
            return Subscription.objects.filter(user=user, course=obj).exists()
        return False

    class Meta:
        model = Course
        fields = ('id', 'title', 'preview', 'description', 'owner', 'lessons_count', 'lessons', 'is_subscribed')
        validators = [
            YoutubeUrlValidator(field='description'),
        ]
