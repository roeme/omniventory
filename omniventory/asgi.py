"""ASGI entry point:  uvicorn omniventory.asgi:app"""

from . import create_app

app = create_app()
