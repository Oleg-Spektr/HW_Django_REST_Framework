import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_API_KEY


def create_stripe_product(course):
    product = stripe.Product.create(name=course.title)
    return product.id


def create_stripe_price(amount, product_id):
    price = stripe.Price.create(
        currency='rub',
        unit_amount=int(amount * 100),
        product=product_id,
    )
    return price.id


def create_stripe_session(price_id):
    session = stripe.checkout.Session.create(
        success_url='http://127.0.0',
        line_items=[{'price': price_id, 'quantity': 1}],
        mode='payment',
    )
    return session.id, session.url


def retrieve_stripe_session(session_id):
    session = stripe.checkout.Session.retrieve(session_id)
    return session.payment_status
