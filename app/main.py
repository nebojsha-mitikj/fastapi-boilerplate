from app.core.config import get_settings
from app.core.factory import create_app
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings)

app = create_app(settings)
