import pytest
from app.services.guard import GuardServices

def test_mismatch_guard_rejection():
    # Mismatch trap post testi (Wolf/Fox çelişkisi)
    post_text = "The behavior of red foxes. Red foxes are fascinating mammals."
    metadata = {
        "subject": "wolf",
        "category": "animal",
        "confidence": 0.95,
        "file_path": "/data/images/wolf/wolf_1.jpg",
        "attributes": ["gray fur", "wild"]
    }
    
    approved, reason = GuardServices.evaluate_match(post_text, metadata, similarity_score=0.75)
    assert approved is False
    assert "Animal category mismatch" in reason or "Title/content mismatch" in reason

def test_valid_match_approval():
    # Doğru eşleşme testi
    post_text = "The behavior of red foxes. Foxes live in woods."
    metadata = {
        "subject": "fox",
        "category": "animal",
        "confidence": 0.90,
        "file_path": "/data/images/fox/fox_1.jpg",
        "attributes": ["orange fur", "wild"]
    }
    
    approved, reason = GuardServices.evaluate_match(post_text, metadata, similarity_score=0.80)
    assert approved is True