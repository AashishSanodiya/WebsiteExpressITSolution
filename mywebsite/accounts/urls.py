from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from .views import (
    login_view, signup_view, logout_view, user_detail_view,
    google_login_signup, facebook_login_signup
)

app_name = 'accounts'

urlpatterns = [
    path('api/login/', login_view, name='login'),
    path('api/signup/', signup_view, name='signup'),
    path('api/logout/', logout_view, name='logout'),
    path('api/user/', user_detail_view, name='user_detail'),
    path('api/login/google/', csrf_exempt(google_login_signup), name='google_login'),
    path('api/login/facebook/', csrf_exempt(facebook_login_signup), name='facebook_login'),
]