import json
import os
import sys



#proje kök dizinini ekleyelim
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.services.matching import find_matching_images
from app.schemas.matching import ImageMatchRequest

POST_PATH = os.path.join(BASE_DIR, "data", "posts", "sample_posts.json")

def run_evaluation():
    if not os.path.exists(POST_PATH):
        print(f"Error: {POST_PATH} file not found.")
        return 0.0, []

    with open(POST_PATH, "r", encoding="utf-8") as f:
        posts = json.load(f)
    
    total_queries = len(posts)
    correct_predictions = 0
    results = []

    print("\n" + "=" * 70)
    print(" 🎯 TOP-1 PRECISION EVALUATION BENCHMARK")
    print("=" * 70)

    for post in posts:
        post_id = str(post.get("post_id") or post.get("id") or "unknown") #hem id hem post_id anahtarlarını kontrol edelim
        
        #post başlığı ve içeriğini güvenli şekilde birleştirelim
        post_title = post.get("title", "") or ""
        post_content = post.get("content", "") or ""
        post_text = f"{post_title}. {post_content}".strip()

        #post_id'den hedef hayvan adını dinamik olarak ayıklayalım
        first_token = post_id.split("_")[0].lower()

        #ozel-istisna guard testleri: guardın reddetmesi lazım
        is_rejection_expected = post_id in [
            "wolf_trap", 
            "mismatch_test_trap", 
            "leopard_no_match",
        ]

        #normal testler icin expected_subject belirleme
        #eger test verisi sistem tarafından reddedilmesi gereken tuzak bir durum degilse hedef hayvan adını (first_token) olarak kabul eder
        #uzak testiyse sistemin hicbir hayvan adı bulamamasını none olarak kabul eder
        expected_subject = (first_token if not is_rejection_expected else None) 
        
        #imagematchrequest için tüm olası alanları hazırlayalım
        request_kwargs = {
            "post_id": post_id,
            "post_text": post_text,
            "top_n": 1
        }

        #pydantic semasında var olan baslık alanlarını dinamkik ekleyelim
        schema_fields = ImageMatchRequest.model_fields if hasattr(ImageMatchRequest, "model_fields") else ImageMatchRequest.__fields__

        for title_key in ["title", "post_title"]:
            if title_key in schema_fields:
                request_kwargs[title_key] = post_title
        for content_key in ["content", "post_content"]:
            if content_key in schema_fields:
                request_kwargs[content_key] = post_content
        request = ImageMatchRequest(**request_kwargs)

        response = find_matching_images(request)
        is_correct = False
        status = ""
        

        #guard tetiklenmesi beklenen postlar
        if is_rejection_expected:
            if response.guard_triggered or not response.matched_images:
                is_correct = True
                reason = response.guard_reason or "No matching image"
                status = f"🛡️ SUCCESS (Correctly Rejected: {reason})"

            else:
                matched_path = response.matched_images[0].file_path
                file_name = os.path.basename(matched_path)
                status = f"🚫 FAILED (Should be rejected, but matched: {os.path.basename(file_name)})"
        

        #normal eşleşme senaryoları easy, medium olanlar
        else:
            if response.guard_triggered:
                status = f"🚫 FAILED (Guard False Trigger: {response.guard_reason})"
            elif response.matched_images:
                matched_img = response.matched_images[0]
                file_name = os.path.basename(matched_img.file_path)
                if matched_img.subject: #eger eşlesen resmin bir konusu varsa none değilse
                   matched_subject = str(matched_img.subject).strip().lower()
                else: #eşleşen resmin konusu yoksa yani none ise
                    #degiskeni bos string olarak dondurur
                    matched_subject = ""
                
                #hayvan türü dogrulaması (hem subject hem dosya yolu uzerinden)
                if(expected_subject in matched_subject or expected_subject in file_name.lower()):
                    is_correct = True
                    status = f"✅ MATCHED ({file_name})"
                else:
                    status = f"🚫 FAILED (Expected: {expected_subject}, Got: {file_name})"
            else:
                status = f"🚫 FAILED (No image found, expected: {expected_subject})"
        if is_correct:
            correct_predictions += 1

        print(f"Post ID: {post_id:<22} | Result: {status}")
        results.append({"post_id": post_id, "is_correct": is_correct, "guard_triggered": response.guard_triggered})
    
    #precision oranı 0.0-1.0 aralıgı yerine dogrudan yuzde olarak hesaplayalım
    precision = (correct_predictions / total_queries) if total_queries > 0 else 0.0
    print("=" * 70)
    print(f"📊 SUMMARY: {correct_predictions}/{total_queries} Correct")
    print(f"🎯 ACCURACY / PRECISION SCORE: SCORE: {precision * 100:.2f}% (Ratio: {precision:.4f})")
    print("="*70 + "\n")

    return precision, results

if __name__ == "__main__":
    run_evaluation()