from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import json
from .serializers import LoginSerializer, SignupSerializer, UserSerializer
from .models import CustomUser
import logging

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["POST"])
def login_view(request):
    """Login API - CSRF exempt"""
    try:
        data = json.loads(request.body)
        serializer = LoginSerializer(data=data)
        
        if serializer.is_valid():
            user = serializer.validated_data['user']
            user_serializer = UserSerializer(user)
            
            return JsonResponse({
                'ok': True,
                'message': '✅ Login successful',
                'user': user_serializer.data,
            }, status=200)
        
        error_msg = list(serializer.errors.values())[0][0] if serializer.errors else "Invalid credentials"
        return JsonResponse({
            'ok': False,
            'error': str(error_msg)
        }, status=400)
    
    except Exception as e:
        logger.error(f"❌ Login error: {str(e)}")
        return JsonResponse({
            'ok': False,
            'error': 'Server error occurred'
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def signup_view(request):
    """Signup API - CSRF exempt"""
    try:
        data = json.loads(request.body)
        serializer = SignupSerializer(data=data)
        
        if serializer.is_valid():
            user = serializer.save()
            user_serializer = UserSerializer(user)
            
            logger.info(f"✅ New user created: {user.email}")
            
            return JsonResponse({
                'ok': True,
                'message': '✅ Account created successfully',
                'user': user_serializer.data,
            }, status=201)
        
        # Collect all errors
        errors = serializer.errors
        error_message = ""
        
        for field, messages in errors.items():
            if isinstance(messages, list):
                error_message += f"{messages[0]} "
            else:
                error_message += f"{messages} "
        
        return JsonResponse({
            'ok': False,
            'error': error_message.strip() or 'Signup failed'
        }, status=400)
    
    except json.JSONDecodeError:
        return JsonResponse({
            'ok': False,
            'error': 'Invalid JSON'
        }, status=400)
    except Exception as e:
        logger.error(f"❌ Signup error: {str(e)}")
        return JsonResponse({
            'ok': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def logout_view(request):
    """Logout API"""
    try:
        return JsonResponse({
            'ok': True,
            'message': '✅ Logout successful'
        }, status=200)
    except Exception as e:
        return JsonResponse({
            'ok': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def user_detail_view(request):
    """Get user details"""
    try:
        user_serializer = UserSerializer(request.user)
        return JsonResponse({
            'ok': True,
            'user': user_serializer.data
        }, status=200)
    except Exception as e:
        return JsonResponse({
            'ok': False,
            'error': str(e)
        }, status=500)
    
    # accounts/views.py के आखिर में add करो:

@csrf_exempt
@require_http_methods(["POST"])
def google_login_signup(request):
    """Google से login/signup करो"""
    try:
        data = json.loads(request.body)
        google_token = data.get('token')
        
        print(f"\n🔵 GOOGLE LOGIN REQUEST")
        print(f"Token: {google_token[:50] if google_token else 'NONE'}...")
        
        if not google_token:
            print("❌ No token received")
            return JsonResponse({
                'ok': False,
                'error': 'Token required'
            }, status=400)
        
        # Google से user info लो
        print("🔵 Fetching Google user info...")
        google_info_url = f"https://www.googleapis.com/oauth2/v1/userinfo?access_token={google_token}"
        
        try:
            response = requests.get(google_info_url, timeout=5)
            print(f"Google response status: {response.status_code}")
            print(f"Google response: {response.text}")
        except Exception as e:
            print(f"❌ Google API error: {str(e)}")
            return JsonResponse({
                'ok': False,
                'error': f'Google API error: {str(e)}'
            }, status=400)
        
        if response.status_code != 200:
            print(f"❌ Google returned {response.status_code}")
            return JsonResponse({
                'ok': False,
                'error': f'Google error: {response.text}'
            }, status=400)
        
        google_user = response.json()
        print(f"✅ Google user: {google_user}")
        
        email = google_user.get('email')
        first_name = google_user.get('given_name', '')
        last_name = google_user.get('family_name', '')
        
        print(f"Email: {email}, Name: {first_name} {last_name}")
        
        if not email:
            print("❌ No email from Google")
            return JsonResponse({
                'ok': False,
                'error': 'Email not provided by Google'
            }, status=400)
        
        # Check करो user exist करता है या नहीं
        from .models import CustomUser
        from .serializers import UserSerializer
        
        try:
            user = CustomUser.objects.get(email=email)
            print(f"✅ Existing user: {email}")
        except CustomUser.DoesNotExist:
            print(f"✅ Creating new user: {email}")
            # नया user बनाओ
            username = email.split('@')[0]
            counter = 1
            original_username = username
            while CustomUser.objects.filter(username=username).exists():
                username = f"{original_username}{counter}"
                counter += 1
            
            user = CustomUser.objects.create_user(
                email=email,
                first_name=first_name,
                last_name=last_name,
                username=username,
                password=None
            )
            print(f"✅ User created: {user.email}")
        
        user_serializer = UserSerializer(user)
        
        print(f"✅ GOOGLE LOGIN SUCCESS: {email}")
        return JsonResponse({
            'ok': True,
            'message': '✅ Login with Google successful',
            'user': user_serializer.data,
        }, status=200)
    
    except json.JSONDecodeError as e:
        print(f"❌ JSON Decode Error: {str(e)}")
        return JsonResponse({
            'ok': False,
            'error': f'JSON error: {str(e)}'
        }, status=400)
    except Exception as e:
        print(f"❌ GOOGLE LOGIN ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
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
            return JsonResponse({'ok': False, 'error': 'Facebook token required'}, status=400)
        
        # Facebook से user info लो
        import requests
        facebook_info_url = f"https://graph.facebook.com/v12.0/me?fields=id,name,email,first_name,last_name&access_token={facebook_token}"
        response = requests.get(facebook_info_url)
        
        if response.status_code != 200:
            return JsonResponse({'ok': False, 'error': 'Invalid Facebook token'}, status=400)
        
        facebook_user = response.json()
        email = facebook_user.get('email')
        first_name = facebook_user.get('first_name', '')
        last_name = facebook_user.get('last_name', '')
        
        if not email:
            return JsonResponse({'ok': False, 'error': 'Email not provided by Facebook'}, status=400)
        
        # Check करो user exist करता है या नहीं
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            user = CustomUser.objects.create_user(
                email=email,
                first_name=first_name,
                last_name=last_name,
                username=email.split('@')[0],
                password=None
            )
        
        user_serializer = UserSerializer(user)
        
        return JsonResponse({
            'ok': True,
            'message': '✅ Login with Facebook successful',
            'user': user_serializer.data,
        }, status=200)
    
    except Exception as e:
        logger.error(f"❌ Facebook login error: {str(e)}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)