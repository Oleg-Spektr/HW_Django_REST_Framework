from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics, status
from rest_framework.filters import OrderingFilter
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import User, Payment
from users.permissions import IsUserOwner
from users.serializers import (
    UserSerializer,
    UserPublicSerializer,
    UserRegisterSerializer,
    PaymentSerializer,
    PaymentCreateSerializer,
)
from users.services import (
    create_stripe_product,
    create_stripe_price,
    create_stripe_session,
    retrieve_stripe_session,
)


class UserCreateAPIView(generics.CreateAPIView):
    serializer_class = UserRegisterSerializer
    queryset = User.objects.all()
    permission_classes = (AllowAny,)


class UserListAPIView(generics.ListAPIView):
    serializer_class = UserPublicSerializer
    queryset = User.objects.all()
    permission_classes = (IsAuthenticated,)


class UserRetrieveAPIView(generics.RetrieveAPIView):
    queryset = User.objects.all()
    permission_classes = (IsAuthenticated,)

    def get_serializer_class(self):
        if self.request.user == self.get_object():
            return UserSerializer
        return UserPublicSerializer


class UserUpdateAPIView(generics.UpdateAPIView):
    serializer_class = UserSerializer
    queryset = User.objects.all()
    permission_classes = (IsAuthenticated, IsUserOwner)


class UserDestroyAPIView(generics.DestroyAPIView):
    queryset = User.objects.all()
    permission_classes = (IsAuthenticated, IsUserOwner)


class PaymentListAPIView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    queryset = Payment.objects.all()
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ('paid_course', 'paid_lesson', 'payment_method')
    ordering_fields = ('payment_date',)


class PaymentCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary='Создание платежа и получение ссылки на оплату Stripe',
        request_body=PaymentCreateSerializer,
        responses={
            201: PaymentCreateSerializer,
            400: 'Ошибка валидации или ошибка Stripe API',
        }
    )
    def post(self, request, *args, **kwargs):
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        course = serializer.validated_data['paid_course']
        amount = serializer.validated_data['amount']

        try:
            product_id = create_stripe_product(course)
            price_id = create_stripe_price(amount, product_id)
            session_id, payment_link = create_stripe_session(price_id)
        except Exception as e:
            return Response(
                {'error': f'Ошибка при обращении к Stripe: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment = serializer.save(
            user=request.user,
            payment_method='transfer',
            session_id=session_id,
            payment_link=payment_link,
            payment_status='unpaid',
        )

        return Response(
            PaymentCreateSerializer(payment).data,
            status=status.HTTP_201_CREATED
        )


class PaymentStatusAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        operation_summary='Проверка статуса оплаты в Stripe и синхронизация с БД',
        manual_parameters=[
            openapi.Parameter(
                'session_id',
                openapi.IN_PATH,
                description='ID сессии Stripe (cs_test_...)',
                type=openapi.TYPE_STRING,
                required=True,
            )
        ],
        responses={
            200: openapi.Response(
                description='Текущий статус платежа',
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'session_id': openapi.Schema(type=openapi.TYPE_STRING),
                        'status': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )
            ),
            400: 'Ошибка получения статуса в Stripe',
            404: 'Платеж не найден',
        }
    )
    def get(self, request, session_id, *args, **kwargs):
        payment = get_object_or_404(Payment, session_id=session_id, user=request.user)
        try:
            stripe_status = retrieve_stripe_session(session_id)
        except Exception as e:
            return Response(
                {'error': f'Ошибка при проверке статуса в Stripe: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment.payment_status = stripe_status
        payment.save()

        return Response(
            {
                'session_id': payment.session_id,
                'status': payment.payment_status,
            },
            status=status.HTTP_200_OK
        )
