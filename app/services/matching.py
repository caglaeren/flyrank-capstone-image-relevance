import json
import time
import sqlite3
import numpy as np
import os
from typing import List
from app.services.embedding import get_text_embedding
from app.services.guard import GuardServices
from app.schemas.matching import MatchResult, ImageMatchRequest, ImageMatchResponse
from app.workers.config import DATABASE_PATH 

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DB_PATH = DATABASE_PATH

# HATA AYIKLAMA KONTROLÜ
if not os.path.exists(DB_PATH):
    # Eğer varsayılan konumda yoksa mevcut çalışma dizinine bak
    alt_path = os.path.join(os.getcwd(), "image_matching.db")
    if os.path.exists(alt_path):
        DB_PATH = alt_path
    else:
        raise FileNotFoundError(f"❌ Database file not found! Paths searched:\n1: {DB_PATH}\n2: {alt_path}")

print(f"🔍 Database Path Used: {DB_PATH}")

def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    return float(np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2)))

def find_matching_images(request: ImageMatchRequest) -> ImageMatchResponse:
    start_time = time.time()

    #guardrail kontrolü (metin uzunlugu / yasaklı kelimeler)
    is_valid, reason = GuardServices.validate_post_text(request.post_text)
    if not is_valid:
        latency = (time.time() - start_time) * 1000 # gecikme suresi
        return ImageMatchResponse(post_id = request.post_id, matched_images = [], latency_ms = round(latency, 2), guard_triggered = True, guard_reason = reason)

    #post metninin embedding vektörünü alalım
    post_vector = get_text_embedding(request.post_text)
            
    #veritabanındaki gorselleri cek ve kosinus benzerligi hesapla
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT file_path, subject, category, caption, confidence, is_uncertain, embedding, attributes FROM image_metadata")
    rows = cursor.fetchall()
    conn.close()

    results = []
    last_guard_reason = None

    for row in rows:
        file_path, subject, category, caption, confidence, is_uncertain, embedding_str, attributes_json = row
        if not embedding_str: #embedding yoksa
            continue
        
        #json stringi dogrudan float listesine cevirelim
        img_vector = json.loads(embedding_str) if isinstance(embedding_str, str) else json.loads(embedding_str.decode("utf-8"))
        
        #attributes json verisini parse edelim
        attributes = json.loads(attributes_json) if attributes_json else []

        #kosinüs benzerligi
        score = cosine_similarity(post_vector, img_vector)

        #gorsel metadata nesnesini olusturalım
        image_meta = {"file_path": file_path, "subject": subject, "category": category, "confidence": confidence, "attributes": attributes}
        #ai mismatch guard kontrolü 
        is_approved, guard_reason = GuardServices.evaluate_match(request.post_text, image_meta, score)

        if is_approved:
            results.append(MatchResult(
                file_path = file_path,
                subject = subject,
                category = category,
                caption = caption,
                similarity_score = round(score, 4),
                confidence = confidence,
                is_uncertain = bool(is_uncertain)
            ))
        else:
            last_guard_reason = guard_reason
    
    #skora gore büyükten kücüge sıralayıp top_n kadar alalım
    def get_similarity_score(x):
        return x.similarity_score
    results.sort(key=get_similarity_score, reverse=True)
    top_matched = results[:request.top_n]

    #eşik degerini gecen hicbir gorsel yoksa ve guarda takılmayan gorsel yoksa guardı tetiklesin
    guard_triggered = False
    guard_reason_final = None
    if not top_matched:
        guard_triggered = True
        guard_reason_final = last_guard_reason or "No images matched the required confidence/similarity threshold."
    
    latency = (time.time() - start_time) * 1000 # gecikme suresi
    return ImageMatchResponse(post_id = request.post_id, matched_images = top_matched, latency_ms = round(latency, 2), guard_triggered = guard_triggered, guard_reason = guard_reason_final)


