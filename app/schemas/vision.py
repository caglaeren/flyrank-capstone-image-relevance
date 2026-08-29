from pydantic import BaseModel, Field

class ImageAnalysisSchema(BaseModel):
    subject: str = Field(description="Main subject of the image (e.g., 'red fox', 'gray wolf', 'grizzly bear')")
    category: str = Field (description="Broad category (e.g., 'animal', 'landscape', 'vehicle')")
    attributes: list[str] = Field(description="Key visual features (e.g., ['orange fur', 'forest', 'snow'])")
    caption: str = Field(description="A concise descriptive caption of the scene")
    confidence: float = Field(ge=0.0, le=1.0, description="Model's confidence score between 0.0 and 1.0")

    @property
    def is_uncertain(self) -> bool: 
        #0.81'in altındaki güven skorları süpheli kabul edilecek
        return self.confidence < 0.81