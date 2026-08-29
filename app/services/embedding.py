import ollama
from app.workers.config import EMBEDDING_MODEL 
def get_text_embedding(text : str) -> list[float]:
    """ Görsel captionlarını ve blog içeriklerini vektöre döndüştürür"""
    response = ollama.embed(
        model = EMBEDDING_MODEL,
        input = text
    )
    return response.embeddings[0]
