import json
import os
from app.workers.database import init_db, seed_posts

"""
sample_posts.json'daki postlari 'posts' tablosuna yukler. Idempotent:
tekrar calistirmak hata vermez, mevcut kayitlari gunceller.
"""

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POSTS_PATH = os.path.join(BASE_DIR, "data", "posts", "sample_posts.json")

def run_seed():
    init_db()
    with open(POSTS_PATH, "r", encoding="utf-8") as f:
        posts = json.load(f)
    count = seed_posts(posts)
    print(f"✅ Seeded {count} posts into the database.") #adet gönderi veritabanına eklendi diyor

if __name__ == "__main__":
    run_seed()
