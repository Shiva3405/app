from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import base64
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Define Models
class CropAnalysis(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    image_base64: Optional[str] = None
    crop_type: Optional[str] = None
    disease_detected: Optional[str] = None
    disease_description: Optional[str] = None
    pesticide_recommendation: Optional[str] = None
    fertilizer_recommendation: Optional[str] = None
    cultivation_guide: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CropAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str
    crop_type: Optional[str] = None
    disease_detected: Optional[str] = None
    disease_description: Optional[str] = None
    pesticide_recommendation: Optional[str] = None
    fertilizer_recommendation: Optional[str] = None
    cultivation_guide: Optional[str] = None
    timestamp: datetime

@api_router.get("/")
async def root():
    return {"message": "AgroVision AI - Smart Agriculture Assistant"}

@api_router.post("/analyze-crop", response_model=CropAnalysisResponse)
async def analyze_crop(file: UploadFile = File(...)):
    try:
        # Read and encode image
        contents = await file.read()
        image_base64 = base64.b64encode(contents).decode('utf-8')
        
        # Initialize LLM Chat with Emergent LLM Key
        llm_key = os.environ.get('EMERGENT_LLM_KEY', '')
        if not llm_key:
            raise HTTPException(status_code=500, detail="LLM API key not configured")
        
        chat = LlmChat(
            api_key=llm_key,
            session_id=str(uuid.uuid4()),
            system_message="""You are an expert AI Agriculture Assistant with deep knowledge in:
- Crop identification and classification
- Plant disease detection and diagnosis
- Pest identification
- Pesticide recommendations (organic and chemical)
- Fertilizer recommendations
- Crop cultivation best practices

When analyzing crop images, provide detailed, structured information that helps farmers make informed decisions."""
        ).with_model("openai", "gpt-4o")
        
        # Create image content
        image_content = ImageContent(image_base64=image_base64)
        
        # Create analysis prompt
        user_message = UserMessage(
            text="""Analyze this crop/plant image and provide a comprehensive report in the following structure:

1. CROP TYPE: Identify the crop or plant species
2. DISEASE DETECTED: Identify any diseases, pests, or nutrient deficiencies (if none, say "Healthy plant")
3. DISEASE DESCRIPTION: Describe the condition, its causes, and potential impact
4. PESTICIDE RECOMMENDATION: Suggest both chemical and organic pesticide options with dosage and application instructions
5. FERTILIZER RECOMMENDATION: Recommend appropriate fertilizers, dosage, and application timing
6. CULTIVATION GUIDE: Provide key cultivation tips including soil type, pH, irrigation, spacing, climate, and harvesting time

Please structure your response clearly with these exact section headers.""",
            file_contents=[image_content]
        )
        
        # Get AI analysis
        response = await chat.send_message(user_message)
        
        # Log the raw response for debugging
        logger.info(f"Raw AI Response: {response}")
        
        # Parse response into structured data
        analysis_text = response
        
        # Simple parsing logic
        crop_type = extract_section(analysis_text, "CROP TYPE")
        disease_detected = extract_section(analysis_text, "DISEASE DETECTED")
        disease_description = extract_section(analysis_text, "DISEASE DESCRIPTION")
        pesticide_recommendation = extract_section(analysis_text, "PESTICIDE RECOMMENDATION")
        fertilizer_recommendation = extract_section(analysis_text, "FERTILIZER RECOMMENDATION")
        cultivation_guide = extract_section(analysis_text, "CULTIVATION GUIDE")
        
        # Create analysis object
        analysis = CropAnalysis(
            image_base64=image_base64[:500],  # Store truncated version
            crop_type=crop_type,
            disease_detected=disease_detected,
            disease_description=disease_description,
            pesticide_recommendation=pesticide_recommendation,
            fertilizer_recommendation=fertilizer_recommendation,
            cultivation_guide=cultivation_guide
        )
        
        # Save to database
        doc = analysis.model_dump()
        doc['timestamp'] = doc['timestamp'].isoformat()
        await db.crop_analyses.insert_one(doc)
        
        # Return response
        return CropAnalysisResponse(
            id=analysis.id,
            crop_type=analysis.crop_type,
            disease_detected=analysis.disease_detected,
            disease_description=analysis.disease_description,
            pesticide_recommendation=analysis.pesticide_recommendation,
            fertilizer_recommendation=analysis.fertilizer_recommendation,
            cultivation_guide=analysis.cultivation_guide,
            timestamp=analysis.timestamp
        )
        
    except Exception as e:
        logger.error(f"Error analyzing crop: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to analyze crop: {str(e)}")

@api_router.get("/analysis-history", response_model=List[CropAnalysisResponse])
async def get_analysis_history(limit: int = 10):
    try:
        analyses = await db.crop_analyses.find(
            {}, 
            {"_id": 0, "image_base64": 0}
        ).sort("timestamp", -1).limit(limit).to_list(limit)
        
        # Convert ISO string timestamps back to datetime objects
        for analysis in analyses:
            if isinstance(analysis['timestamp'], str):
                analysis['timestamp'] = datetime.fromisoformat(analysis['timestamp'])
        
        return analyses
    except Exception as e:
        logger.error(f"Error fetching analysis history: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch history: {str(e)}")

def extract_section(text: str, section_name: str) -> str:
    """Extract content under a specific section header"""
    try:
        lines = text.split('\n')
        content = []
        capturing = False
        section_headers = ['CROP TYPE', 'DISEASE DETECTED', 'DISEASE DESCRIPTION', 
                          'PESTICIDE RECOMMENDATION', 'FERTILIZER RECOMMENDATION', 'CULTIVATION GUIDE']
        
        for line in lines:
            # Clean line and check if it contains the section header
            clean_line = line.strip().replace('*', '').replace(':', '').upper()
            
            # Check if this line is the target section header
            if section_name.upper() in clean_line and any(char.isdigit() or '**' in line or ':' in line for char in line[:5]):
                capturing = True
                # If the content is on the same line after the header, capture it
                if ':' in line:
                    after_colon = line.split(':', 1)[1].strip()
                    if after_colon:
                        content.append(after_colon)
                continue
            
            # Check if we hit another section header
            elif capturing and any(header in clean_line for header in section_headers if header != section_name.upper()):
                break
            
            # Capture content lines
            elif capturing and line.strip():
                content.append(line.strip())
        
        result = '\n'.join(content).strip()
        # Remove leading dashes or bullets
        result = result.replace('- **', '').replace('**', '').replace('- ', '')
        return result if result else "Information not available"
    except Exception as e:
        logger.error(f"Error extracting section {section_name}: {str(e)}")
        return "Information not available"

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()