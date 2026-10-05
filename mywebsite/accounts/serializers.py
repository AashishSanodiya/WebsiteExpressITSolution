from rest_framework import serializers
from django.contrib.auth import authenticate
from .models import CustomUser

class UserSerializer(serializers.ModelSerializer):
    """User data return करने के लिए"""
    full_name = serializers.SerializerMethodField()
    
    class Meta:
        model = CustomUser
        fields = ('id', 'email', 'first_name', 'last_name', 'full_name', 'phone', 'username')
        read_only_fields = ('id',)
    
    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip()


class LoginSerializer(serializers.Serializer):
    """Login के लिए"""
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    
    def validate(self, data):
        email = data.get('email')
        password = data.get('password')
        
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError("❌ Invalid email or password")
        
        if not user.check_password(password):
            raise serializers.ValidationError("❌ Invalid email or password")
        
        if not user.is_active:
            raise serializers.ValidationError("❌ Account is inactive")
        
        data['user'] = user
        return data


class SignupSerializer(serializers.ModelSerializer):
    """Signup के लिए"""
    password = serializers.CharField(write_only=True, min_length=6)
    firstName = serializers.CharField(source='first_name', required=True)
    lastName = serializers.CharField(source='last_name', required=True)
    
    class Meta:
        model = CustomUser
        fields = ('firstName', 'lastName', 'email', 'phone', 'password')
    
    def validate_email(self, value):
        """Email already exist करता है या नहीं check करो"""
        if CustomUser.objects.filter(email=value).exists():
            raise serializers.ValidationError("यह email पहले से registered है")
        return value
    
    def validate_password(self, value):
        """Password strength check करो"""
        if len(value) < 6:
            raise serializers.ValidationError("Password कम से कम 6 characters का होना चाहिए")
        return value
    
    def create(self, validated_data):
        """नया user बनाओ"""
        email = validated_data.get('email')
        first_name = validated_data.get('first_name')
        last_name = validated_data.get('last_name')
        phone = validated_data.get('phone', '')
        password = validated_data.get('password')
        
        # Username को email से बनाओ
        username = email.split('@')[0]
        
        # Check करो अगर username already exist करता है
        counter = 1
        original_username = username
        while CustomUser.objects.filter(username=username).exists():
            username = f"{original_username}{counter}"
            counter += 1
        
        user = CustomUser.objects.create_user(
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            password=password,
            username=username
        )
        
        return user