# ============================================
# 3. contact/views.py
# ============================================

from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from .models import ContactInquiry
from .serializers import ContactInquirySerializer

class ContactInquiryViewSet(viewsets.ModelViewSet):
    queryset = ContactInquiry.objects.all()
    serializer_class = ContactInquirySerializer
    permission_classes = [AllowAny]


@api_view(['POST'])
@permission_classes([AllowAny])
def submit_contact(request):
    """
    POST: http://127.0.0.1:8000/api/contact/
    """
    if request.method == 'POST':
        serializer = ContactInquirySerializer(data=request.data)
        
        if serializer.is_valid():
            serializer.save()
            return Response({
                'ok': True,
                'message': '✅ Thank you! Your inquiry has been submitted successfully. We will contact you within 24 hours.',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        else:
            return Response({
                'ok': False,
                'error': 'Validation failed',
                'details': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)