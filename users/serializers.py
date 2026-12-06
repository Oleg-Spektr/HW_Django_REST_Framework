from rest_framework import serializers
from users.models import User, Payment


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'


class UserRegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ('id', 'email', 'password', 'first_name', 'last_name', 'phone', 'city', 'avatar')

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User.objects.create_user(password=password, **validated_data)
        return user


class UserSerializer(serializers.ModelSerializer):
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = User
        fields = ('id', 'email', 'first_name', 'last_name', 'phone', 'city', 'avatar', 'payments')


class UserPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'first_name', 'phone', 'city', 'avatar')


class PaymentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ('id', 'paid_course', 'amount', 'session_id', 'payment_link', 'payment_status', 'payment_date')
        read_only_fields = ('id', 'session_id', 'payment_link', 'payment_status', 'payment_date')

    def validate(self, attrs):
        if not attrs.get('paid_course'):
            raise serializers.ValidationError({'paid_course': 'Укажите ID оплачиваемого курса.'})
        if not attrs.get('amount') or attrs.get('amount') <= 0:
            raise serializers.ValidationError({'amount': 'Сумма оплаты должна быть больше нуля.'})
        return attrs
