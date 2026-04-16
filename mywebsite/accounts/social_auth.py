from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import json
import requests
from .models import CustomUser
from .serializers import UserSerializer
import logging

logger = logging.getLogger(__name__)

# Google OAuth Credentials (अपना credentials add करो)
GOOGLE_CLIENT_ID = "YOUR_GOOGLE_CLIENT_ID"
GOOGLE_CLIENT_SECRET = "YOUR_GOOGLE_CLIENT_SECRET"

# Facebook OAuth Credentials (अपना credentials add करो)
FACEBOOK_APP_ID = "YOUR_FACEBOOK_APP_ID"
FACEBOOK_APP_SECRET = "YOUR_FACEBOOK_APP_SECRET"


@csrf_exempt
@require_http_methods(["POST"])
def google_login_signup(request):
    """Google से login/signup करो"""
    try:
        data = json.loads(request.body)
        google_token = data.get('token')
        
        if not google_token:
            return JsonResponse({
                'ok': False,
                'error': 'Google token required'
            }, status=400)
        
        # Google से user info लो
        google_info_url = f"https://www.googleapis.com/oauth2/v1/userinfo?access_token={google_token}"
        response = requests.get(google_info_url)
        
        if response.status_code != 200:
            return JsonResponse({
                'ok': False,
                'error': 'Invalid Google token'
            }, status=400)
        
        google_user = response.json()
        email = google_user.get('email')
        first_name = google_user.get('given_name', '')
        last_name = google_user.get('family_name', '')
        
        # Check करो user exist करता है या नहीं
        try:
            user = CustomUser.objects.get(email=email)
            logger.info(f"✅ Google login: {email}")
        except CustomUser.DoesNotExist:
            # नया user बनाओ
            user = CustomUser.objects.create_user(
                email=email,
                first_name=first_name,
                last_name=last_name,
                username=email.split('@')[0],
                password=None  # Social login के लिए password नहीं चाहिए
            )
            logger.info(f"✅ New Google user created: {email}")
        
        user_serializer = UserSerializer(user)
        
        return JsonResponse({
            'ok': True,
            'message': '✅ Login with Google successful',
            'user': user_serializer.data,
            'auth_type': 'google'
        }, status=200)
    
    except Exception as e:
        logger.error(f"❌ Google login error: {str(e)}")
        return JsonResponse({
            'ok': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def facebook_login_signup(request):
    """Facebook से login/signup करो"""
    try:
        data = json.loads(request.body)
        facebook_token = data.get('token')
        
        if not facebook_token:
            return JsonResponse({
                'ok': False,
                'error': 'Facebook token required'
            }, status=400)
        
        # Facebook से user info लो
        facebook_info_url = f"https://graph.facebook.com/v12.0/me?fields=id,name,email,first_name,last_name&access_token={facebook_token}"
        response = requests.get(facebook_info_url)
        
        if response.status_code != 200:
            return JsonResponse({
                'ok': False,
                'error': 'Invalid Facebook token'
            }, status=400)
        
        facebook_user = response.json()
        email = facebook_user.get('email')
        first_name = facebook_user.get('first_name', '')
        last_name = facebook_user.get('last_name', '')
        facebook_id = facebook_user.get('id')
        
        if not email:
            return JsonResponse({
                'ok': False,
                'error': 'Email not provided by Facebook'
            }, status=400)
        
        # Check करो user exist करता है या नहीं
        try:
            user = CustomUser.objects.get(email=email)
            logger.info(f"✅ Facebook login: {email}")
        except CustomUser.DoesNotExist:
            # नया user बनाओ
            user = CustomUser.objects.create_user(
                email=email,
                first_name=first_name,
                last_name=last_name,
                username=email.split('@')[0],
                password=None  # Social login के लिए password नहीं चाहिए
            )
            logger.info(f"✅ New Facebook user created: {email}")
        
        user_serializer = UserSerializer(user)
        
        return JsonResponse({
            'ok': True,
            'message': '✅ Login with Facebook successful',
            'user': user_serializer.data,
            'auth_type': 'facebook'
        }, status=200)
    
    except Exception as e:
        logger.error(f"❌ Facebook login error: {str(e)}")
        return JsonResponse({
            'ok': False,
            'error': str(e)
        }, status=500)