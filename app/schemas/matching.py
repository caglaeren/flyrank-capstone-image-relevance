from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class ImageMatchRequest(BaseModel):
    post_id:str #post kimlik numarası 
    post_text:str #gonderinin metin icerigi
    top_n: int = Field(default=3, ge=1, le=10) #dondurulecek en iyi eslesme sayısı varsayılan 3, en az 1 en fazla da 10

class MatchResult(BaseModel):
    file_path: str
    subject: str
    category: str
    caption: str
    similarity_score: float
    confidence: float
    is_uncertain: bool

class ImageMatchResponse(BaseModel):
    post_id: str
    matched_images: List[MatchResult] #eslesen gorsellerin listesi
    latency_ms: float #islem ne kadar surede tamamlandı
    guard_triggered: bool = False #guvenlik filtresinin (guardrail) devreye girip girmedigini gosterir varsayılan tetiklenmedi olan false
    guard_reason: Optional[str] = None #eger guardrail tetiklendiyse bunun nedenini acıklayan metindir tetiklenmediyse bos kalır