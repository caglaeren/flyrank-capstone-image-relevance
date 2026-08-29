import sqlite3
import json
import os
from typing import List, Dict, Any, Optional
from app.workers.config import DATABASE_PATH

# Proje kök dizinini dinamik olarak bulup veritabanı adını eşliyoruz
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
#DB_PATH = os.path.join(BASE_DIR, "image_matching.db")
DB_PATH = DATABASE_PATH

def get_db_connection():
    #veritabanı baglangıtını acar
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db() -> None:
    #gerekli tabloları ve indeksleri sıfırdan olustur
    with get_db_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS image_metadata (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_path TEXT UNIQUE NOT NULL,
                subject TEXT NOT NULL,
                category TEXT NOT NULL,
                attributes TEXT,        -- JSON string listesi olarak saklanır
                caption TEXT,
                confidence REAL NOT NULL,
                is_uncertain BOOLEAN NOT NULL,
                embedding TEXT,         -- JSON string float listesi olarak saklanır
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        #AI maliyet takip tablosu
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_cost_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_type TEXT NOT NULL,  
                model_name TEXT NOT NULL,      
                cost_usd REAL DEFAULT 0.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        #model_name -> moondream
        #operation_type -> embedding, vision
       

        #indeksler - sorgu performansını arttırmak icin
        #buyuk verisetlerinde hızlı arama yapmak icin gerekli indeks yapısını kurar
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_image_sub ON image_metadata (subject)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_image_unc ON image_metadata (is_uncertain)")
        
        #postlar tablosu - sample_posts.jsondan seed edilir, review api bunun üzerinden calısır
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS posts (
                post_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        #suggestions tablosu - her /posts/{id}/images cagrisinin ureettigi
        #top-1 oneriyi ve review durumunu (approve/reject) tutar
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS suggestions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id TEXT NOT NULL REFERENCES posts(post_id),
                file_path TEXT,
                subject TEXT,
                similarity_score REAL,
                guard_triggered BOOLEAN NOT NULL DEFAULT 0,
                guard_reason TEXT,
                status TEXT NOT NULL DEFAULT 'pending',  -- pending | approved | rejected | no_match
                reviewer TEXT,
                review_note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TIMESTAMP
            )
            """
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_suggestions_post ON suggestions (post_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_suggestions_status ON suggestions (status)")

        conn.commit()

def seed_posts(posts: List[Dict[str, Any]]) -> int:
    """sample_posts.json icerigini posts tablosuna yukler, tekrar calıstırmak hata vermez mevcut kaydı günceller"""
    count = 0
    with get_db_connection() as conn:
        cursor = conn.cursor()
        for p in posts:
            cursor.execute(
                """
                INSERT INTO posts (post_id, title, content) VALUES (?, ?, ?)
                ON CONFLICT(post_id) DO UPDATE SET
                    title = excluded.title,
                    content = excluded.content
                """,
                (p["post_id"], p["title"], p["content"]),
            )
            count += 1
        conn.commit()
    return count

def get_post(post_id : str) -> Optional[Dict[str, Any]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT post_id,  title, content FROM posts WHERE post_id = ?", (post_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def create_suggestion(post_id:str, file_path: Optional[str], subject: Optional[str], similarity_score: Optional[float], guard_triggered: bool, guard_reason: Optional[str]) -> int:
    """bir post_id posts/{id}/images cagrisinin sonucunu suggestion olarak kaydeder.
    guard_triggered=True ise status dogrudan 'no_match' olur (review'a gerek yok,
    zaten hicbir gorsel onerilmedi). Aksi halde 'pending' olarak insan onayini bekler."""
    status = "no_match" if guard_triggered else "pending"
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO suggestions (post_id, file_path, subject, similarity_score,
                guard_triggered, guard_reason, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (post_id, file_path, subject, similarity_score, guard_triggered, guard_reason, status),
        )
        conn.commit()
        return cursor.lastrowid

def get_suggestion(suggestion_id: int) -> Optional[Dict[str, Any]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM suggestions WHERE id = ?", (suggestion_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def update_suggestion_status(suggestion_id: int, new_status: str, reviewer: Optional[str], note: Optional[str])-> Optional[Dict[str, Any]]:
    """approve/reject islemini uygular. suggestion zaten istenen durumdaysa hicbir sey degistirmeden mevcut kaydi dondurur ."""
    current = get_suggestion(suggestion_id)
    if current is None:
        return None
    if current["status"] == new_status:
        return current # bu durumda no-op, idempotent yani islem bir kez ya da birden fazla kez tekrarlanınca aynı sonucu vermesi
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE suggestions
            SET status = ?, reviewer = ?, review_note = ?, reviewed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, reviewer, note, suggestion_id),
        )
        conn.commit()
    return get_suggestion(suggestion_id)

def list_suggestions(status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if status_filter:
            cursor.execute(
                "SELECT * FROM suggestions WHERE status = ? ORDER BY created_at DESC", (status_filter,)
            )
        else:
            cursor.execute("SELECT * FROM suggestions ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]


def save_image_metadata(
    file_path: str, 
    subject:str, 
    category: str, 
    attributes: List[str], 
    caption: str, 
    confidence: float, 
    is_uncertain: bool, 
    embedding: Optional[List[float]] = None
) -> None:
    #Analiz edilen görseli veritabanına kaydeder/günceller
    attribute_json = json.dumps(attributes)
    embedding_json = json.dumps(embedding) if embedding else None

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
           """
           INSERT INTO image_metadata(
           file_path, subject, category, attributes, caption, confidence, is_uncertain, embedding
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(file_path) DO UPDATE SET
           subject = excluded.subject,
           category = excluded.category,
           attributes = excluded.attributes,
           caption = excluded.caption,
           confidence = excluded.confidence,
           is_uncertain = excluded.is_uncertain,
           embedding = excluded.embedding
           """,
           (file_path, subject, category, attribute_json, caption, confidence, is_uncertain, embedding_json),
        )
        conn.commit()

# ON CONFLICT(file_path) DO UPDATE -> aynı resmi tekrar taradıgında hata vermek yerine veriyi tekrar güncellemesini saglar 
 #ai_cost_logs tablosu local modeller kullandıgım icin maliyetin 0 oldugunu gosterecek

def log_ai_cost(operation_type:str, model_name:str,  cost_usd: float = 0.0 ) -> None:
    #yapay zeka cagrısını maliyet tablosuna kaydeder
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO ai_cost_logs (operation_type, model_name, cost_usd) VALUES (?, ?, ?)",
            (operation_type, model_name, cost_usd),
        )
        conn.commit()


if __name__ == "__main__":
    init_db()
    print("Database initialized and tables and indexes have been successfully created.")
