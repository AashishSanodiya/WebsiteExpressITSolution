import os
import re

# Folder path
folder_path = r"C:\Users\jayas\mywebsite\templates\pages"

# Link mappings - HTML file names se Django URL names
link_mappings = {
    'index.html': ('index', ''),
    'auth.html': ('auth', 'auth/'),
    'contact.html': ('contact', 'contact/'),
    'portfolio_detail.html': ('portfolio_detail', 'portfolio-detail/'),
    'preloader.html': ('preloader', 'preloader/'),
    'service_detail_businessdevelopment.html': ('business_development', 'service/business-development/'),
    'service_detail_cloudhosting.html': ('cloud_hosting', 'service/cloud-hosting/'),
    'service_detail_customsoftwaredevelopment.html': ('custom_software', 'service/custom-software/'),
    'service_detail_DigitalMarketing.html': ('digital_marketing', 'service/digital-marketing/'),
    'service_detail_ecommerce.html': ('ecommerce', 'service/ecommerce/'),
    'service_detail_mobileapp.html': ('mobile_app', 'service/mobile-app/'),
    'service_detail_seo_digitalmarketing.html': ('seo', 'service/seo/'),
    'service_detail_uiuxdesign.html': ('ui_ux', 'service/ui-ux/'),
    'service_detail_webdevelopment.html': ('web_development', 'service/web-development/'),
    'services.html': ('services', 'services/'),
    'terminalaai.html': ('terminal', 'terminal/'),
}

# Get all HTML files
html_files = [f for f in os.listdir(folder_path) if f.endswith('.html')]

print(f"Found {len(html_files)} HTML files")
print("=" * 60)

for html_file in html_files:
    file_path = os.path.join(folder_path, html_file)
    
    try:
        # Read file
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        original_content = content
        
        # 1. Add {% load static %} at the beginning if not present
        if '{% load static %}' not in content:
            # Find the first tag (<!DOCTYPE or <html>)
            if '<!DOCTYPE' in content:
                insert_pos = content.find('<!DOCTYPE')
            elif '<html' in content:
                insert_pos = content.find('<html')
            else:
                insert_pos = 0
            
            if insert_pos > 0:
                content = content[:insert_pos] + '{% load static %}\n' + content[insert_pos:]
            else:
                content = '{% load static %}\n' + content
        
        # 2. Fix CSS links
        content = re.sub(
            r'href=["\']([^"\']*\.css)["\']',
            r'href="{% static \'\1\' %}"',
            content
        )
        
        # 3. Fix JavaScript links
        content = re.sub(
            r'src=["\']([^"\']*\.js)["\']',
            r'src="{% static \'\1\' %}"',
            content
        )
        
        # 4. Fix Image links
        content = re.sub(
            r'src=["\']([^"\']*\.(png|jpg|jpeg|gif|svg|webp))["\']',
            r'src="{% static \'\1\' %}"',
            content
        )
        
        # 5. Fix internal HTML links
        for html_name, (url_name, url_path) in link_mappings.items():
            # Replace .html files with {% url %}
            patterns = [
                (rf'href=["\']{re.escape(html_name)}["\']', f'href="{{% url \'{url_name}\' %}}'),
                (rf'href=["\']\./{re.escape(html_name)}["\']', f'href="{{% url \'{url_name}\' %}}'),
                (rf'href=["\']{re.escape(html_name).replace(".html", "")}\.html["\']', f'href="{{% url \'{url_name}\' %}}'),
            ]
            
            for pattern, replacement in patterns:
                content = re.sub(pattern, replacement, content, flags=re.IGNORECASE)
        
        # Write file if content changed
        if content != original_content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✅ Fixed: {html_file}")
        else:
            print(f"⚠️  No changes: {html_file}")
    
    except Exception as e:
        print(f"❌ Error in {html_file}: {str(e)}")

print("=" * 60)
print("✅ All files processed!")