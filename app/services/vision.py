import ollama
from app.schemas.vision import ImageAnalysisSchema
from app.workers.config import VISION_MODEL 
def analyze_image(image_path: str) -> ImageAnalysisSchema:
    prompt_text = (
        "Analyze this image. Identify the primary animal and its surroundings.\n"
        "Allowed values for subject: 'bear', 'coyote', 'deer', 'dog', 'fox', 'wolf'.\n\n"
        "Return a JSON object with:\n"
        "1. subject: exact animal name from the allowed list\n"
        "2. category: always 'animal'\n"
        "3. attributes: list 2 to 4 observable visual traits and environment details (e.g. fur color, standing on grass, forest)\n"
        "4. confidence: float between 0.0 and 1.0\n"
        "5. caption: a clear single-sentence description of the animal's action in the image"
    
    )

    #ollama kutuphanesini kullanıp local yapay zeka modeline resim analizi yaptırıp sonuc dondurecegiz
    response = ollama.chat(
        model = VISION_MODEL, #multimodal yapay zeka modeli, hem metin hem resim anlar
        messages=[{"role": "user","content": prompt_text,"images": [image_path]}], #resmi modele gonderiyor
        format = ImageAnalysisSchema.model_json_schema() #modelin kafasına gore metin uretmesini engellemek icin
    )

    return ImageAnalysisSchema.model_validate_json(response.message.content) #json cevabını alıp pydantice donusturur
