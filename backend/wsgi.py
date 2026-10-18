"""WSGI entry point (gunicorn on Azure: `gunicorn wsgi:app`)."""
from app import create_app

app = create_app()
