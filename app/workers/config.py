import os
from dotenv import load_dotenv

# Proje kök dizini (flyrank-image-relevance)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# .env dosyasını yükle
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Görsellerin bulunduğu doğru klasör yolu
IMAGES_DIR = os.path.join(BASE_DIR, "data", "images")

#Model saglayıcısı: "ollama" locak ve ücretsiz ya da gemini
MODEL_PROVIDER = os.getenv("MODEL_PROVIDER", "ollama")

# Modeller - .env'de tanimliysa oradan, degilse varsayilan degerden okunur
VISION_MODEL = os.getenv("OLLAMA_VISION_MODEL", "moondream")
EMBEDDING_MODEL = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")

DATABASE_PATH = os.getenv("DATABASE_PATH") or os.path.join(BASE_DIR, "image_matching.db")
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))