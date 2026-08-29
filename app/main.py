from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query
from app.schemas.matching import ImageMatchRequest, ImageMatchResponse
from app.schemas.review import ReviewActionRequest, SuggestionOut
from app.services.matching import find_matching_images
from app.workers.database import (init_db, get_post, create_suggestion, get_suggestion, update_suggestion_status, list_suggestions)

"""
GET  /posts/{post_id}/images   -> post icin en iyi gorselleri bulur,sonucu 'suggestion-öneri' olarak kaydeder
POST /review/approve           -> bir suggestion'i onaylar (idempotent)
POST /review/reject            -> bir suggestion'i reddeder (idempotent)
GET  /review                   -> review kuyrugunu listeler (status filtreli)
GET  /review/{suggestion_id}   -> tek bir suggestion'in detayini + red sebebini gosterir ("inspect why")
"""

app = FastAPI(title="FlyRank Image Relevance Engine API", description = "AI image understanding & content matching engine with a mismatch guard.", version = "1.0.0" )

@app.on_event("startup")
#tablolar yoksa oluştur - sistem ayakta kalsın
def on_startup():
    init_db()

@app.get("/posts/{post_id}/images", response_model= ImageMatchResponse)
def get_post_images(post_id: str, top_n:int = Query(default=3, ge=1, le=10)):
    #post icin en iyi eşleşen gorselleri dondurur ve sonucu bir suggestion olarak veritabanına kaydeder. review workflowun girdisi budur.
    post = get_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail=f"Post '{post_id}' not found")

    request = ImageMatchRequest(post_id = post_id, post_text = f"{post['title']}. {post['content']}", top_n = top_n)
    response = find_matching_images(request)
    if response.matched_images:
        top = response.matched_images[0]
        create_suggestion(
            post_id = post_id,
            file_path = top.file_path,
            subject = top.subject,
            similarity_score = top.similarity_score,
            guard_triggered = False,
            guard_reason = None
        )
    else:
        create_suggestion(
            post_id = post_id,
            file_path = None,
            subject = None,
            similarity_score = None,
            guard_triggered = True,
            guard_reason = response.guard_reason
        )
    return response

@app.post("/review/approve", response_model=SuggestionOut)
def approve_suggestion(body: ReviewActionRequest):
    suggestion = get_suggestion(body.suggestion_id)
    if not suggestion:
        raise HTTPException(status_code=404, detail=f"Suggestion '{body.suggestion_id}' not found")
    if suggestion["status"] == "no_match":
        raise HTTPException(status_code=400, detail="This suggestion has no matched image (guard rejected it) - nothing to approve.")

    updated = update_suggestion_status(body.suggestion_id, new_status="approved", reviewer=body.reviewer, note=body.note)
    return updated

@app.post("/review/reject", response_model=SuggestionOut)
def reject_suggestion(body: ReviewActionRequest):
    suggestion = get_suggestion(body.suggestion_id)
    if not suggestion:
        raise HTTPException(status_code=404, detail=f"Suggestion {body.suggestion_id} not found")
    updated = update_suggestion_status(body.suggestion_id, new_status="rejected", reviewer=body.reviewer, note=body.note)
    return updated

@app.get("/review", response_model=List[SuggestionOut])
def review_queue(status: Optional[str] = Query(default=None,pattern="^(pending|approved|rejected|no_match)$")):
    #review kuyrugunu listeler. ?status=pending ile filtrelenebilir
    
    return list_suggestions(status_filter=status)

@app.get("/review/{suggestion_id}", response_model=SuggestionOut)
def review_detail(suggestion_id: int):
    #Tek bir onerinin detayını gösterir. neden önerildi-reddedildiği görülebilir
    suggestion = get_suggestion(suggestion_id)
    if not suggestion:
        raise HTTPException(status_code=404, detail=f"Suggestion {suggestion_id} not found")
    return suggestion

if __name__ == "__main__":
    import uvicorn
    from app.workers.config import API_HOST, API_PORT
    uvicorn.run("app.main:app", host=API_HOST, port=API_PORT, reload=True)
