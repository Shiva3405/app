from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, Request, Response, Cookie
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import base64
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent
import httpx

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
class User(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    
    id: str = Field(alias="_id")
    email: str
    name: str
    picture: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserSession(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    user_id: str
    session_token: str
    expires_at: datetime
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CropAnalysis(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: Optional[str] = None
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

class SessionRequest(BaseModel):
    session_id: str

class SessionResponse(BaseModel):
    id: str
    email: str
    name: str
    picture: Optional[str]
    session_token: str

# Helper function to get current user
async def get_current_user(request: Request) -> Optional[User]:
    # Check cookie first
    session_token = request.cookies.get("session_token")
    
    # Fallback to Authorization header
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.replace("Bearer ", "")
    
    if not session_token:
        return None
    
    # Find session
    session = await db.user_sessions.find_one({
        "session_token": session_token,
        "expires_at": {"$gt": datetime.now(timezone.utc)}
    })
    
    if not session:
        return None
    
    # Find user
    user_doc = await db.users.find_one({"_id": session["user_id"]})
    if not user_doc:
        return None
    
    # Map _id to id for Pydantic
    user_doc["id"] = user_doc.pop("_id")
    return User(**user_doc)

@api_router.get("/")
async def root():
    return {"message": "AgroVision AI - Smart Agriculture Assistant"}

# Auth endpoints
@api_router.post("/auth/session")
async def create_session(session_req: SessionRequest, response: Response):
    try:
        # Call Emergent auth service to validate session_id
        async with httpx.AsyncClient() as client:
            auth_response = await client.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": session_req.session_id},
                timeout=10.0
            )
            
            if auth_response.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid session ID")
            
            user_data = auth_response.json()
        
        # Check if user exists
        existing_user = await db.users.find_one({"_id": user_data["id"]})
        
        if not existing_user:
            # Create new user
            user_doc = {
                "_id": user_data["id"],
                "email": user_data["email"],
                "name": user_data["name"],
                "picture": user_data.get("picture"),
                "created_at": datetime.now(timezone.utc).isoformat()
            }
            await db.users.insert_one(user_doc)
        
        # Create session
        session_token = user_data["session_token"]
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        
        session_doc = {
            "user_id": user_data["id"],
            "session_token": session_token,
            "expires_at": expires_at.isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.user_sessions.insert_one(session_doc)
        
        # Set httpOnly cookie
        response.set_cookie(
            key="session_token",
            value=session_token,
            httponly=True,
            secure=True,
            samesite="none",
            max_age=7*24*60*60,
            path="/"
        )
        
        return SessionResponse(
            id=user_data["id"],
            email=user_data["email"],
            name=user_data["name"],
            picture=user_data.get("picture"),
            session_token=session_token
        )
        
    except httpx.RequestError as e:
        logger.error(f"Auth service error: {str(e)}")
        raise HTTPException(status_code=500, detail="Authentication service unavailable")
    except Exception as e:
        logger.error(f"Session creation error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/auth/me")
async def get_current_user_info(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    
    if session_token:
        # Delete session from database
        await db.user_sessions.delete_one({"session_token": session_token})
    
    # Clear cookie
    response.delete_cookie(key="session_token", path="/")
    return {"message": "Logged out successfully"}

@api_router.post("/analyze-crop", response_model=CropAnalysisResponse)
async def analyze_crop(request: Request, file: UploadFile = File(...)):
    try:
        # Get current user (optional - allow guest analysis)
        user = await get_current_user(request)
        user_id = user.id if user else None
        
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
            user_id=user_id,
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
async def get_analysis_history(request: Request, limit: int = 10):
    try:
        # Require authentication for history
        user = await get_current_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        analyses = await db.crop_analyses.find(
            {"user_id": user.id}, 
            {"_id": 0, "image_base64": 0}
        ).sort("timestamp", -1).limit(limit).to_list(limit)
        
        # Convert ISO string timestamps back to datetime objects
        for analysis in analyses:
            if isinstance(analysis['timestamp'], str):
                analysis['timestamp'] = datetime.fromisoformat(analysis['timestamp'])
        
        return analyses
    except HTTPException:
        raise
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