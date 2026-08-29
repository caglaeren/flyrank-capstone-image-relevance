from typing import Tuple, List, Dict, Any
import re

class GuardServices:
    #ornek guvenlik ve filtreleme kuralları
    BLOCKED_WORDS = {"spam", "explicit", "hack"}
    SIMILARITY_THRESHOLD = 0.40
    MIN_VISION_CONFIDENCE = 0.60

    #hayvan türleri ve türevleri
    ANIMAL_MAPPING = {
        "coyote": {"coyote", "coyotes"},
        "fox": {"fox", "foxes", "vulpes"},
        "wolf": {"wolf", "wolves", "lupine", "lupus"},
        "dog": {"dog", "dogs", "canine", "puppy", "pup", "dingo", "dingoes"},
        "bear": {"bear", "bears", "grizzly", "ursids", "panda"},
        "deer": {"deer", "deers", "buck", "bucks", "cervids", "moose"},
        "leopard": {"leopard", "leopards", "panthera"}
    }


    @classmethod
    def validate_post_text(cls, text:str) -> Tuple[bool, str | None]:
        if not text or len(text.strip()) < 3:
            return False, "Post text is too short"
        words = set(re.findall(r'\b\w+\b', text.lower()))
        forbidden = words.intersection(cls.BLOCKED_WORDS)

        if forbidden:
            return False, f"Post contains forbidden words: {', '.join(forbidden)}"
        return True, None

    @classmethod
    def evaluate_match(cls, post_topic:str, image_metadata: Dict[str, Any], similarity_score: float) -> Tuple[bool, str]:
        confidence = float(image_metadata.get("confidence", 0.0))
        #vision confidence kontrolü
        if confidence < cls.MIN_VISION_CONFIDENCE:
            return False, f"Low vision confidence ({confidence:.2f} < {cls.MIN_VISION_CONFIDENCE})"

        #vector similarity esik degeri kontrolü
        if similarity_score < cls.SIMILARITY_THRESHOLD:
            return False, f"Similarity score ({similarity_score:.2f}) below threshold ({cls.SIMILARITY_THRESHOLD})"

        #metni baslık ve icerik olarak ayıralım
        full_text = post_topic.lower()
        parts = full_text.split(".", 1)
        title_text = parts[0].strip()
        content_text = parts[1].strip() if len(parts) > 1 else ""

        def get_animal_counts(text: str) -> Dict[str, int]:
            counts: Dict[str, int] = {}
            for category, keywords in cls.ANIMAL_MAPPING.items():
                c = sum(
                    len(re.findall(r"\b" + re.escape(kw) + r"\b", text))
                    for kw in keywords
                )
                if c > 0:
                    counts[category] = c
            return counts

        title_counts = get_animal_counts(title_text)
        content_counts = get_animal_counts(content_text)
        total_counts = get_animal_counts(full_text)

        title_dominant = (
            max(title_counts, key=title_counts.get) if title_counts else None
        )
        content_dominant = (
            max(content_counts, key=content_counts.get) if content_counts else None
        )

        # baslıkk ve icerik odak mismatch kontrolü
        if title_dominant and content_dominant and title_dominant != content_dominant:
            return (
                False,
                f"Title/content mismatch: Title focuses on '{title_dominant}', but content focuses on '{content_dominant}'",
            )

        # çoklu hayvan / kıyaslama trap kontrolü (aynı metinde birden fazla tür geçiyorsa)
        # orn: "wolf_trap" içinde hem 'wolves' hem 'coyotes' geçiyor ve metin birini diğeriyle kıyaslıyor
        mentioned_categories = set(total_counts.keys())
        
        # eger metinde birden fazla tür geciyorsa ve başlıkta belirleyici tek bir tür yoksa (veya başlık başka bir tür içeriyorsa)
        if len(mentioned_categories) > 1:
            # Başlıkta açık bir dominant tür yoksa ya da içerikte ikincil türler ağırlıklıysa
            if not title_dominant or (content_dominant and content_dominant not in title_counts):
                cats_str = ", ".join(sorted(mentioned_categories))
                return (
                    False,
                    f"Ambiguous / Trap content: Post mentions multiple conflicting animal categories ({cats_str})",
                )

        # dominant veya beklenen tür
        primary_expected = (
            title_dominant
            or content_dominant
            or (max(total_counts, key=total_counts.get) if total_counts else None)
        )

        # görsel metadatasındaki hayvanı tespit etme
        subject = str(image_metadata.get("subject", "").lower())
        file_path = str(image_metadata.get("file_path", "")).lower()
        raw_attributes = image_metadata.get("attributes", [])
        attr_str = (
            " ".join([str(a).lower() for a in raw_attributes])
            if isinstance(raw_attributes, list)
            else str(raw_attributes).lower()
        )

        image_corp = f"{subject} {file_path} {attr_str}".lower()

        detected_in_image = set()
        for category, keywords in cls.ANIMAL_MAPPING.items():
            for kw in keywords:
                if re.search(r"\b" + re.escape(kw) + r"\b", image_corp):
                    detected_in_image.add(category)

        # gorsel - metin kategori uyum kontrolü
        if primary_expected and detected_in_image:
            if primary_expected not in detected_in_image:
                detection_str = ", ".join(sorted(detected_in_image))
                return (
                    False,
                    f"Animal category mismatch: Expected '{primary_expected}', but image contains '{detection_str}'",
                )

        return True, "Match approved."