from app.services.vision import analyze_image

#ilk resmi test etmek icin yolu verelim:
image_path = "data/images/coyote/coyote_3.jpg"

print(f"Analysing image: {image_path}")

try:
    result = analyze_image(image_path)
    print("\n--- Vision Analysis Result ---")
    print(f"Subject    : {result.subject}")
    print(f"Category   : {result.category}")
    print(f"Attributes : {result.attributes}")
    print(f"Caption    : {result.caption}")
    print(f"Confidence : {result.confidence}")
    print(f"Uncertain? : {result.is_uncertain}")
except Exception as e:
    print(f"Error during vision processing: {e}")