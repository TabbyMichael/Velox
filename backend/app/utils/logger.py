import logging
from app.core.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Add file logging in production
if not settings.DEBUG:
    file_handler = logging.FileHandler("app.log")
    file_handler.setLevel(logging.INFO)
    logger.addHandler(file_handler)
