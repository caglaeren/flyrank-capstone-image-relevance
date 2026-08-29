import json
import os
from app.schemas.matching import ImageMatchRequest
from app.services.matching import find_matching_images

# Proje kök dizini ve JSON dosyası yolu
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
POST_PATH = os.path.join(BASE_DIR, "data", "posts", "sample_posts.json")

# Not: Bu bir pytest testi degil, gozle kontrol icin manuel bir script'tir.
# Gercek otomatik dogrulama icin tests/test_guard.py ve tests/test_eval.py'ye bakin.
def run_manual_pipeline_check():
    if not os.path.exists(POST_PATH):
        print(f"Error: {POST_PATH} does not exist.")
        return
    with open(POST_PATH, "r", encoding="utf-8") as f:
        posts = json.load(f)

    print(f"Starting the Matching Test for a total of {len(posts)} posts...\n")
    print("=" * 80)

    for post in posts:
        req = ImageMatchRequest(
            post_id=post["post_id"],
            post_text=f"{post['title']}. {post['content']}",
            top_n=2
        )
        res = find_matching_images(req)

        print(f"POST ID: {res.post_id}")
        print(f"Time: {res.latency_ms} ms")

        if res.guard_triggered:
            print(f"🛡️ Guard Triggered! Reason: {res.guard_reason}")
        else:
            print(f"✅ No Guard Triggered")
            print(f"Matching Images:")
            for idx, img in enumerate(res.matched_images, 1):
                print(f"  {idx}. File: {img.file_path}")
                print(f"    Category: {img.category} | Similarity Score: {img.similarity_score}")

        print("=" * 80)

if __name__ == "__main__":
    run_manual_pipeline_check()