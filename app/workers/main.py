import os
from app.workers.database import init_db, save_image_metadata, log_ai_cost
from app.workers.config import IMAGES_DIR, VISION_MODEL, EMBEDDING_MODEL
from app.services.vision import analyze_image
from app.services.embedding import get_text_embedding
import time


MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2  # her denemede katlanarak artar (2s, 4s, 8s)

def process_one_image(file_path:str):
    #Tek bir gorsel işler. Gecici hatalarda (model yanıt vermedi, json bozuk geldi gibi) MAX_RETRIES kadar katlanarak artan bekleme süresiyle taekrar dener
    #son denemede de başarısız olursa excepion fırlatır cagıran yer de kalıcı hata olarak loglar

    last_error = None
    for attempt in range(1, MAX_RETRIES+1):
        try:
            analysis = analyze_image(file_path)
            log_ai_cost(operation_type="vision", model_name=VISION_MODEL, cost_usd=0.0)
            embed_text = analysis.caption if analysis.caption else f"{analysis.subject} in {analysis.category}"
            vector = get_text_embedding(embed_text)
            log_ai_cost(operation_type="embedding", model_name=EMBEDDING_MODEL, cost_usd=0.0)

            return analysis, vector

        except Exception as e:
            last_error = e
            if attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1))
                print(f"  ⚠️  Attempt {attempt}/{MAX_RETRIES} failed ({e}); retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"  ⚠️  Attempt {attempt}/{MAX_RETRIES} failed ({e}); no attempts left.")
    #max_retries kere denendi, hepsi basarısız oldu
    raise last_error

def run_batch_process():
    #veritabanı ve tabloları hazırlayalım
    init_db()

    total_processed = 0 #toplam islenen
    flagged_count = 0 #isaretlenen sayı
    failed_count = 0 #tum denemelere ragmen basarisiz olan

    print("Workers: Batch processing started...\n")

    #resim klasörlerini tarayalım
    for root, _, files in os.walk(IMAGES_DIR):
        for file in sorted(files):
            if file.lower().endswith((".jpg", ".jpeg", ".png")):
                file_path = os.path.join(root, file)
                try:
                    print(f"Processing ({total_processed+1}): {file_path} ")

                    #vision analizi
                    analysis, vector  = process_one_image(file_path)

                    #veritabanına kaydedelim
                    save_image_metadata(
                        file_path=file_path,
                        subject=analysis.subject,
                        category=analysis.category,
                        attributes=analysis.attributes,
                        caption=analysis.caption,
                        confidence=analysis.confidence,
                        is_uncertain=analysis.is_uncertain,
                        embedding=vector
                    )
                    total_processed += 1
                    if analysis.is_uncertain: #belirsizlik varsa isaretleyelim
                        flagged_count += 1

                except Exception as e:
                    failed_count += 1
                    print(f"❌ Giving up on {file_path} after {MAX_RETRIES} attempts: {e}")

    print(f"\n✅ Workers: Batch processing complete!")
    print(f"Total Processed: {total_processed}")
    print(f"Flagged Low Confidence: {flagged_count}")
    print(f"Failed (after {MAX_RETRIES} retries each): {failed_count}")


if __name__ == "__main__":
    run_batch_process()
    