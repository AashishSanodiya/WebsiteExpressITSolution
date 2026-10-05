#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
import logging

# Suppress verbose DEBUG logs from external libraries BEFORE they're imported
logging.basicConfig(level=logging.INFO)
for logger_name in ['httpx', 'httpcore', 'huggingface_hub', 'sentence_transformers', 
                    'chromadb', 'urllib3', 'urllib3.connectionpool', 'httpcore.http11',
                    'httpcore.connection', 'openai', 'groq', 'google_genai']:
    logging.getLogger(logger_name).setLevel(logging.WARNING)


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mywebsite.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
