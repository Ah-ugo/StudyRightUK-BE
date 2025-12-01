from fastapi import FastAPI, HTTPException, Depends, Query, UploadFile, File, BackgroundTasks, Form, Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from fastapi.requests import Request

from pydantic import BaseModel, EmailStr, field_validator
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import jwt
import os
from dotenv import load_dotenv
import json
import csv
from io import StringIO
import logging
from motor.motor_asyncio import AsyncIOMotorClient
import bcrypt
from bson import ObjectId
import uuid
import re

import cloudinary
import cloudinary.uploader
import cloudinary.api
from cloudinary.utils import cloudinary_url

load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="StudyRight UK API",
    description="Premium study abroad platform backend",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "studyright")


# Cloudinary configuration
CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "")

# Configure Cloudinary
cloudinary.config(
    cloud_name=CLOUDINARY_CLOUD_NAME,
    api_key=CLOUDINARY_API_KEY,
    api_secret=CLOUDINARY_API_SECRET,
    secure=True
)

# Security
security = HTTPBearer()

# MongoDB connection
client = AsyncIOMotorClient(MONGODB_URL)
db = client[DATABASE_NAME]

# Collections
applications_collection = db.applications
accommodations_collection = db.accommodations
travel_collection = db.travel
contact_collection = db.contact
content_collection = db.content
analytics_collection = db.analytics
users_collection = db.users
documents_collection = db.documents
universities_collection = db.universities
programs_collection = db.programs
blog_posts_collection = db.blog_posts
services_collection = db.services
accommodation_types_collection = db.accommodation_types
start_dates_collection = db.start_dates


# ============= Data Models =============

class ApplicationFormData(BaseModel):
    firstName: str
    lastName: str
    email: EmailStr
    phone: str
    dateOfBirth: str
    nationality: str
    highSchool: str
    gpa: str
    testScores: str
    languageCertificate: str
    university: str
    program: str
    startDate: str

    @field_validator('firstName', 'lastName', 'nationality', 'highSchool')
    @classmethod
    def validate_strings(cls, v):
        if not v or len(v) < 2:
            raise ValueError('Field must be at least 2 characters')
        return v


class AccommodationRequest(BaseModel):
    name: str
    email: EmailStr
    phone: str
    university: str
    checkInDate: str
    checkOutDate: str
    accommodationType: str
    specialRequirements: Optional[str] = None


class TravelRequest(BaseModel):
    name: str
    email: EmailStr
    phone: str
    university: str
    arrivalDate: str
    arrivalLocation: str
    serviceType: str
    specialRequirements: Optional[str] = None


class ContactMessage(BaseModel):
    name: str
    email: EmailStr
    phone: str
    subject: str
    message: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: str = "user"


class ImageUploadResponse(BaseModel):
    public_id: str
    url: str
    secure_url: str
    format: str
    resource_type: str
    width: int
    height: int
    bytes: int

class CloudinaryUploadPreset(BaseModel):
    upload_preset: str
    folder: str


# Admin Management Models
class UniversityCreate(BaseModel):
    name: str
    location: str
    description: str
    ranking: str
    world_ranking: int
    acceptance_rate: str
    tuition_range: str
    accommodation_cost: str
    living_costs: str
    student_population: str
    programs_offered: List[str]
    image_url: Optional[str] = None
    website: Optional[str] = None
    contact_email: Optional[str] = None
    is_featured: bool = False
    is_active: bool = True


class UniversityUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    ranking: Optional[str] = None
    world_ranking: Optional[int] = None
    acceptance_rate: Optional[str] = None
    tuition_range: Optional[str] = None
    accommodation_cost: Optional[str] = None
    living_costs: Optional[str] = None
    student_population: Optional[str] = None
    programs_offered: Optional[List[str]] = None
    image_url: Optional[str] = None
    website: Optional[str] = None
    contact_email: Optional[str] = None
    is_featured: Optional[bool] = None
    is_active: Optional[bool] = None


class ProgramCreate(BaseModel):
    name: str
    category: str
    description: str
    duration: str
    tuition: str
    requirements: List[str]
    career_outcomes: List[str]
    universities: List[str]
    is_featured: bool = False
    is_active: bool = True


class ProgramUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    duration: Optional[str] = None
    tuition: Optional[str] = None
    requirements: Optional[List[str]] = None
    career_outcomes: Optional[List[str]] = None
    universities: Optional[List[str]] = None
    is_featured: Optional[bool] = None
    is_active: Optional[bool] = None


class ServiceCreate(BaseModel):
    name: str
    description: str
    price: str
    duration: str
    features: List[str]
    category: str
    is_active: bool = True


class ServiceUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[str] = None
    duration: Optional[str] = None
    features: Optional[List[str]] = None
    category: Optional[str] = None
    is_active: Optional[bool] = None


class AccommodationTypeCreate(BaseModel):
    name: str
    description: str
    price_range: str
    amenities: List[str]
    university_locations: List[str]
    is_active: bool = True


class AccommodationTypeUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price_range: Optional[str] = None
    amenities: Optional[List[str]] = None
    university_locations: Optional[List[str]] = None
    is_active: Optional[bool] = None


class StartDateCreate(BaseModel):
    semester: str
    year: int
    application_deadline: str
    start_date: str
    is_active: bool = True


class StartDateUpdate(BaseModel):
    semester: Optional[str] = None
    year: Optional[int] = None
    application_deadline: Optional[str] = None
    start_date: Optional[str] = None
    is_active: Optional[bool] = None


class BlogPostCreate(BaseModel):
    title: str
    excerpt: str
    content: str
    author: str
    category: str
    tags: List[str]
    read_time: str
    featured_image: Optional[str] = None
    is_published: bool = False
    is_featured: bool = False


class BlogPostUpdate(BaseModel):
    title: Optional[str] = None
    excerpt: Optional[str] = None
    content: Optional[str] = None
    author: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    read_time: Optional[str] = None
    featured_image: Optional[str] = None
    is_published: Optional[bool] = None
    is_featured: Optional[bool] = None


class ContentUpdate(BaseModel):
    section: str
    key: str
    value: str
    page: Optional[str] = None


class ContentCreate(BaseModel):
    section: str
    key: str
    value: str
    page: Optional[str] = None


# ============= MongoDB Helper Functions =============

def serialize_doc(doc):
    """Convert MongoDB document to JSON serializable format"""
    if doc and '_id' in doc:
        doc['_id'] = str(doc['_id'])
    return doc


def create_slug(text: str) -> str:
    """Create URL-friendly slug from text"""
    slug = text.lower().strip()
    slug = re.sub(r'[^\w\s-]', '', slug)
    slug = re.sub(r'[\s_-]+', '-', slug)
    slug = re.sub(r'^-+|-+$', '', slug)
    return slug


async def require_admin(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Dependency to require admin role"""
    payload = verify_token(credentials)
    user = await users_collection.find_one({"email": payload.get("sub")})
    if not user or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


# ============= JWT Utilities =============

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=JWT_ALGORITHM)
    return encoded_jwt


def verify_token(credentials: HTTPAuthorizationCredentials):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


# ============= Authentication & User Management =============

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))


@app.post("/api/auth/register")
async def register(user: UserCreate):
    existing_user = await users_collection.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")

    user_data = {
        "email": user.email,
        "password_hash": hash_password(user.password),
        "full_name": user.full_name,
        "role": user.role,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    result = await users_collection.insert_one(user_data)
    user_data['_id'] = str(result.inserted_id)

    access_token = create_access_token({"sub": user.email, "role": user.role})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role
        }
    }


@app.post("/api/auth/login")
async def login(user: UserLogin):
    db_user = await users_collection.find_one({"email": user.email})
    if not db_user or not verify_password(user.password, db_user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token({"sub": user.email, "role": db_user["role"]})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "email": db_user["email"],
            "full_name": db_user["full_name"],
            "role": db_user["role"]
        }
    }


@app.get("/api/auth/me")
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    payload = verify_token(credentials)
    user = await users_collection.find_one({"email": payload.get("sub")})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"]
    }


# ============= Health & Root =============

@app.get("/")
async def root():
    return {"message": "StudyRight UK API", "version": "1.0.0", "status": "running"}


@app.get("/api/health")
async def health_check():
    try:
        await db.command("ping")
        db_status = "connected"
    except Exception as e:
        db_status = f"disconnected: {str(e)}"

    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "database": db_status
    }


# ============= University Management =============

@app.get("/api/universities")
async def get_universities(
        featured: Optional[bool] = None,
        active: Optional[bool] = None,
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100)
):
    try:
        query = {}
        if featured is not None:
            query["is_featured"] = featured
        if active is not None:
            query["is_active"] = active

        cursor = universities_collection.find(query).sort("world_ranking", 1).skip(skip).limit(limit)
        universities = await cursor.to_list(length=limit)
        total = await universities_collection.count_documents(query)

        return {
            "total": total,
            "universities": [serialize_doc(uni) for uni in universities]
        }
    except Exception as e:
        logger.error(f"Error fetching universities: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch universities")


@app.get("/api/universities/{university_id}")
async def get_university(university_id: str = Path(..., description="The university ID")):
    try:
        if not ObjectId.is_valid(university_id):
            raise HTTPException(status_code=400, detail="Invalid university ID")

        university = await universities_collection.find_one({"_id": ObjectId(university_id)})
        if not university:
            raise HTTPException(status_code=404, detail="University not found")

        return serialize_doc(university)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching university: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch university")


@app.get("/api/universities/slug/{slug}")
async def get_university_by_slug(slug: str = Path(..., description="The university slug")):
    try:
        university = await universities_collection.find_one({"slug": slug})
        if not university:
            raise HTTPException(status_code=404, detail="University not found")

        return serialize_doc(university)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching university: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch university")


@app.post("/api/admin/universities")
async def create_university(
        university: UniversityCreate,
        admin: dict = Depends(require_admin)
):
    try:
        existing_university = await universities_collection.find_one({"name": university.name})
        if existing_university:
            raise HTTPException(status_code=400, detail="University already exists")

        university_data = {
            **university.dict(),
            "slug": create_slug(university.name),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "created_by": admin["email"]
        }

        result = await universities_collection.insert_one(university_data)
        university_data['_id'] = str(result.inserted_id)

        logger.info(f"University created by {admin['email']}: {university.name}")

        return serialize_doc(university_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating university: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create university")


@app.put("/api/admin/universities/{university_id}")
async def update_university(
        university_id: str = Path(..., description="The university ID"),
        university: UniversityUpdate = None,
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(university_id):
            raise HTTPException(status_code=400, detail="Invalid university ID")

        existing_university = await universities_collection.find_one({"_id": ObjectId(university_id)})
        if not existing_university:
            raise HTTPException(status_code=404, detail="University not found")

        update_data = {k: v for k, v in university.dict().items() if v is not None}

        if 'name' in update_data and update_data['name'] != existing_university['name']:
            duplicate = await universities_collection.find_one({
                "name": update_data['name'],
                "_id": {"$ne": ObjectId(university_id)}
            })
            if duplicate:
                raise HTTPException(status_code=400, detail="University name already exists")
            update_data['slug'] = create_slug(update_data['name'])

        update_data['updated_at'] = datetime.utcnow()
        update_data['updated_by'] = admin["email"]

        result = await universities_collection.update_one(
            {"_id": ObjectId(university_id)},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")

        updated_university = await universities_collection.find_one({"_id": ObjectId(university_id)})

        logger.info(f"University updated by {admin['email']}: {existing_university['name']}")

        return serialize_doc(updated_university)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating university: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update university")


@app.delete("/api/admin/universities/{university_id}")
async def delete_university(
        university_id: str = Path(..., description="The university ID"),
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(university_id):
            raise HTTPException(status_code=400, detail="Invalid university ID")

        university = await universities_collection.find_one({"_id": ObjectId(university_id)})
        if not university:
            raise HTTPException(status_code=404, detail="University not found")

        application_count = await applications_collection.count_documents({
            "data.university": university["name"]
        })
        if application_count > 0:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot delete university with {application_count} associated applications"
            )

        result = await universities_collection.delete_one({"_id": ObjectId(university_id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=400, detail="Failed to delete university")

        logger.info(f"University deleted by {admin['email']}: {university['name']}")

        return {"message": "University deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting university: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete university")


# ============= Program Management =============

@app.get("/api/programs")
async def get_programs(
        category: Optional[str] = None,
        featured: Optional[bool] = None,
        active: Optional[bool] = None,
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100)
):
    try:
        query = {}
        if category:
            query["category"] = category
        if featured is not None:
            query["is_featured"] = featured
        if active is not None:
            query["is_active"] = active

        cursor = programs_collection.find(query).sort("name", 1).skip(skip).limit(limit)
        programs = await cursor.to_list(length=limit)
        total = await programs_collection.count_documents(query)

        return {
            "total": total,
            "programs": [serialize_doc(prog) for prog in programs]
        }
    except Exception as e:
        logger.error(f"Error fetching programs: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch programs")


@app.get("/api/programs/{program_id}")
async def get_program(program_id: str = Path(..., description="The program ID")):
    try:
        if not ObjectId.is_valid(program_id):
            raise HTTPException(status_code=400, detail="Invalid program ID")

        program = await programs_collection.find_one({"_id": ObjectId(program_id)})
        if not program:
            raise HTTPException(status_code=404, detail="Program not found")

        return serialize_doc(program)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching program: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch program")


@app.get("/api/programs/slug/{slug}")
async def get_program_by_slug(slug: str = Path(..., description="The program slug")):
    try:
        program = await programs_collection.find_one({"slug": slug})
        if not program:
            raise HTTPException(status_code=404, detail="Program not found")

        return serialize_doc(program)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching program: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch program")


@app.post("/api/admin/programs")
async def create_program(
        program: ProgramCreate,
        admin: dict = Depends(require_admin)
):
    try:
        existing_program = await programs_collection.find_one({"name": program.name})
        if existing_program:
            raise HTTPException(status_code=400, detail="Program already exists")

        program_data = {
            **program.dict(),
            "slug": create_slug(program.name),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "created_by": admin["email"]
        }

        result = await programs_collection.insert_one(program_data)
        program_data['_id'] = str(result.inserted_id)

        logger.info(f"Program created by {admin['email']}: {program.name}")

        return serialize_doc(program_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating program: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create program")


@app.put("/api/admin/programs/{program_id}")
async def update_program(
        program_id: str = Path(..., description="The program ID"),
        program: ProgramUpdate = None,
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(program_id):
            raise HTTPException(status_code=400, detail="Invalid program ID")

        existing_program = await programs_collection.find_one({"_id": ObjectId(program_id)})
        if not existing_program:
            raise HTTPException(status_code=404, detail="Program not found")

        update_data = {k: v for k, v in program.dict().items() if v is not None}

        if 'name' in update_data and update_data['name'] != existing_program['name']:
            duplicate = await programs_collection.find_one({
                "name": update_data['name'],
                "_id": {"$ne": ObjectId(program_id)}
            })
            if duplicate:
                raise HTTPException(status_code=400, detail="Program name already exists")
            update_data['slug'] = create_slug(update_data['name'])

        update_data['updated_at'] = datetime.utcnow()
        update_data['updated_by'] = admin["email"]

        result = await programs_collection.update_one(
            {"_id": ObjectId(program_id)},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")

        updated_program = await programs_collection.find_one({"_id": ObjectId(program_id)})

        logger.info(f"Program updated by {admin['email']}: {existing_program['name']}")

        return serialize_doc(updated_program)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating program: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update program")


@app.delete("/api/admin/programs/{program_id}")
async def delete_program(
        program_id: str = Path(..., description="The program ID"),
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(program_id):
            raise HTTPException(status_code=400, detail="Invalid program ID")

        program = await programs_collection.find_one({"_id": ObjectId(program_id)})
        if not program:
            raise HTTPException(status_code=404, detail="Program not found")

        application_count = await applications_collection.count_documents({
            "data.program": program["name"]
        })
        if application_count > 0:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot delete program with {application_count} associated applications"
            )

        result = await programs_collection.delete_one({"_id": ObjectId(program_id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=400, detail="Failed to delete program")

        logger.info(f"Program deleted by {admin['email']}: {program['name']}")

        return {"message": "Program deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting program: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete program")


# ============= Blog Management =============

@app.get("/api/blog")
async def get_blog_posts(
        category: Optional[str] = None,
        featured: Optional[bool] = None,
        is_published: bool = True,
        author: Optional[str] = None,
        tag: Optional[str] = None,
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100)
):
    try:
        query = {"is_published": is_published}
        if category:
            query["category"] = category
        if featured is not None:
            query["is_featured"] = featured
        if author:
            query["author"] = author
        if tag:
            query["tags"] = tag

        cursor = blog_posts_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
        posts = await cursor.to_list(length=limit)
        total = await blog_posts_collection.count_documents(query)

        return {
            "total": total,
            "posts": [serialize_doc(post) for post in posts]
        }
    except Exception as e:
        logger.error(f"Error fetching blog posts: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch blog posts")


@app.get("/api/blog/{post_id}")
async def get_blog_post(post_id: str = Path(..., description="The blog post ID")):
    try:
        if not ObjectId.is_valid(post_id):
            raise HTTPException(status_code=400, detail="Invalid blog post ID")

        post = await blog_posts_collection.find_one({"_id": ObjectId(post_id)})
        if not post:
            raise HTTPException(status_code=404, detail="Blog post not found")

        return serialize_doc(post)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching blog post: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch blog post")


@app.get("/api/blog/slug/{slug}")
async def get_blog_post_by_slug(slug: str = Path(..., description="The blog post slug")):
    try:
        post = await blog_posts_collection.find_one({"slug": slug})
        if not post:
            raise HTTPException(status_code=404, detail="Blog post not found")

        return serialize_doc(post)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching blog post: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch blog post")


@app.get("/api/blog/categories")
async def get_blog_categories():
    try:
        categories = await blog_posts_collection.distinct("category", {"is_published": True})
        return {"categories": categories}
    except Exception as e:
        logger.error(f"Error fetching blog categories: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch blog categories")


@app.get("/api/blog/tags")
async def get_blog_tags():
    try:
        tags = await blog_posts_collection.distinct("tags", {"is_published": True})
        return {"tags": tags}
    except Exception as e:
        logger.error(f"Error fetching blog tags: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch blog tags")


@app.post("/api/admin/blog")
async def create_blog_post(
        post: BlogPostCreate,
        admin: dict = Depends(require_admin)
):
    try:
        existing_post = await blog_posts_collection.find_one({"title": post.title})
        if existing_post:
            raise HTTPException(status_code=400, detail="Blog post with this title already exists")

        post_data = {
            **post.dict(),
            "slug": create_slug(post.title),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "created_by": admin["email"]
        }

        result = await blog_posts_collection.insert_one(post_data)
        post_data['_id'] = str(result.inserted_id)

        logger.info(f"Blog post created by {admin['email']}: {post.title}")

        return serialize_doc(post_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating blog post: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create blog post")


@app.put("/api/admin/blog/{post_id}")
async def update_blog_post(
        post_id: str = Path(..., description="The blog post ID"),
        post: BlogPostUpdate = None,
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(post_id):
            raise HTTPException(status_code=400, detail="Invalid blog post ID")

        existing_post = await blog_posts_collection.find_one({"_id": ObjectId(post_id)})
        if not existing_post:
            raise HTTPException(status_code=404, detail="Blog post not found")

        update_data = {k: v for k, v in post.dict().items() if v is not None}

        if 'title' in update_data and update_data['title'] != existing_post['title']:
            duplicate = await blog_posts_collection.find_one({
                "title": update_data['title'],
                "_id": {"$ne": ObjectId(post_id)}
            })
            if duplicate:
                raise HTTPException(status_code=400, detail="Blog post with this title already exists")
            update_data['slug'] = create_slug(update_data['title'])

        update_data['updated_at'] = datetime.utcnow()
        update_data['updated_by'] = admin["email"]

        result = await blog_posts_collection.update_one(
            {"_id": ObjectId(post_id)},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")

        updated_post = await blog_posts_collection.find_one({"_id": ObjectId(post_id)})

        logger.info(f"Blog post updated by {admin['email']}: {existing_post['title']}")

        return serialize_doc(updated_post)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating blog post: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update blog post")


@app.delete("/api/admin/blog/{post_id}")
async def delete_blog_post(
        post_id: str = Path(..., description="The blog post ID"),
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(post_id):
            raise HTTPException(status_code=400, detail="Invalid blog post ID")

        post = await blog_posts_collection.find_one({"_id": ObjectId(post_id)})
        if not post:
            raise HTTPException(status_code=404, detail="Blog post not found")

        result = await blog_posts_collection.delete_one({"_id": ObjectId(post_id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=400, detail="Failed to delete blog post")

        logger.info(f"Blog post deleted by {admin['email']}: {post['title']}")

        return {"message": "Blog post deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting blog post: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete blog post")


# ============= Service Management =============

@app.get("/api/services")
async def get_services(
        category: Optional[str] = None,
        active: Optional[bool] = None,
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100)
):
    try:
        query = {}
        if category:
            query["category"] = category
        if active is not None:
            query["is_active"] = active

        cursor = services_collection.find(query).sort("name", 1).skip(skip).limit(limit)
        services = await cursor.to_list(length=limit)
        total = await services_collection.count_documents(query)

        return {
            "total": total,
            "services": [serialize_doc(service) for service in services]
        }
    except Exception as e:
        logger.error(f"Error fetching services: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch services")


@app.get("/api/services/{service_id}")
async def get_service(service_id: str = Path(..., description="The service ID")):
    try:
        if not ObjectId.is_valid(service_id):
            raise HTTPException(status_code=400, detail="Invalid service ID")

        service = await services_collection.find_one({"_id": ObjectId(service_id)})
        if not service:
            raise HTTPException(status_code=404, detail="Service not found")

        return serialize_doc(service)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching service: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch service")


@app.post("/api/admin/services")
async def create_service(
        service: ServiceCreate,
        admin: dict = Depends(require_admin)
):
    try:
        existing_service = await services_collection.find_one({"name": service.name})
        if existing_service:
            raise HTTPException(status_code=400, detail="Service already exists")

        service_data = {
            **service.dict(),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "created_by": admin["email"]
        }

        result = await services_collection.insert_one(service_data)
        service_data['_id'] = str(result.inserted_id)

        logger.info(f"Service created by {admin['email']}: {service.name}")

        return serialize_doc(service_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating service: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create service")


@app.put("/api/admin/services/{service_id}")
async def update_service(
        service_id: str = Path(..., description="The service ID"),
        service: ServiceUpdate = None,
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(service_id):
            raise HTTPException(status_code=400, detail="Invalid service ID")

        existing_service = await services_collection.find_one({"_id": ObjectId(service_id)})
        if not existing_service:
            raise HTTPException(status_code=404, detail="Service not found")

        update_data = {k: v for k, v in service.dict().items() if v is not None}

        if 'name' in update_data and update_data['name'] != existing_service['name']:
            duplicate = await services_collection.find_one({
                "name": update_data['name'],
                "_id": {"$ne": ObjectId(service_id)}
            })
            if duplicate:
                raise HTTPException(status_code=400, detail="Service name already exists")

        update_data['updated_at'] = datetime.utcnow()
        update_data['updated_by'] = admin["email"]

        result = await services_collection.update_one(
            {"_id": ObjectId(service_id)},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")

        updated_service = await services_collection.find_one({"_id": ObjectId(service_id)})

        logger.info(f"Service updated by {admin['email']}: {existing_service['name']}")

        return serialize_doc(updated_service)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating service: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update service")


@app.delete("/api/admin/services/{service_id}")
async def delete_service(
        service_id: str = Path(..., description="The service ID"),
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(service_id):
            raise HTTPException(status_code=400, detail="Invalid service ID")

        service = await services_collection.find_one({"_id": ObjectId(service_id)})
        if not service:
            raise HTTPException(status_code=404, detail="Service not found")

        result = await services_collection.delete_one({"_id": ObjectId(service_id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=400, detail="Failed to delete service")

        logger.info(f"Service deleted by {admin['email']}: {service['name']}")

        return {"message": "Service deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting service: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete service")


# ============= Accommodation Type Management =============

@app.get("/api/accommodation-types")
async def get_accommodation_types(
        active: Optional[bool] = None,
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100)
):
    try:
        query = {}
        if active is not None:
            query["is_active"] = active

        cursor = accommodation_types_collection.find(query).sort("name", 1).skip(skip).limit(limit)
        accommodation_types = await cursor.to_list(length=limit)
        total = await accommodation_types_collection.count_documents(query)

        return {
            "total": total,
            "accommodation_types": [serialize_doc(at) for at in accommodation_types]
        }
    except Exception as e:
        logger.error(f"Error fetching accommodation types: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch accommodation types")


@app.get("/api/accommodation-types/{type_id}")
async def get_accommodation_type(type_id: str = Path(..., description="The accommodation type ID")):
    try:
        if not ObjectId.is_valid(type_id):
            raise HTTPException(status_code=400, detail="Invalid accommodation type ID")

        accommodation_type = await accommodation_types_collection.find_one({"_id": ObjectId(type_id)})
        if not accommodation_type:
            raise HTTPException(status_code=404, detail="Accommodation type not found")

        return serialize_doc(accommodation_type)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching accommodation type: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch accommodation type")


@app.post("/api/admin/accommodation-types")
async def create_accommodation_type(
        accommodation_type: AccommodationTypeCreate,
        admin: dict = Depends(require_admin)
):
    try:
        existing_type = await accommodation_types_collection.find_one({"name": accommodation_type.name})
        if existing_type:
            raise HTTPException(status_code=400, detail="Accommodation type already exists")

        type_data = {
            **accommodation_type.dict(),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "created_by": admin["email"]
        }

        result = await accommodation_types_collection.insert_one(type_data)
        type_data['_id'] = str(result.inserted_id)

        logger.info(f"Accommodation type created by {admin['email']}: {accommodation_type.name}")

        return serialize_doc(type_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating accommodation type: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create accommodation type")


@app.put("/api/admin/accommodation-types/{type_id}")
async def update_accommodation_type(
        type_id: str = Path(..., description="The accommodation type ID"),
        accommodation_type: AccommodationTypeUpdate = None,
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(type_id):
            raise HTTPException(status_code=400, detail="Invalid accommodation type ID")

        existing_type = await accommodation_types_collection.find_one({"_id": ObjectId(type_id)})
        if not existing_type:
            raise HTTPException(status_code=404, detail="Accommodation type not found")

        update_data = {k: v for k, v in accommodation_type.dict().items() if v is not None}

        if 'name' in update_data and update_data['name'] != existing_type['name']:
            duplicate = await accommodation_types_collection.find_one({
                "name": update_data['name'],
                "_id": {"$ne": ObjectId(type_id)}
            })
            if duplicate:
                raise HTTPException(status_code=400, detail="Accommodation type name already exists")

        update_data['updated_at'] = datetime.utcnow()
        update_data['updated_by'] = admin["email"]

        result = await accommodation_types_collection.update_one(
            {"_id": ObjectId(type_id)},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")

        updated_type = await accommodation_types_collection.find_one({"_id": ObjectId(type_id)})

        logger.info(f"Accommodation type updated by {admin['email']}: {existing_type['name']}")

        return serialize_doc(updated_type)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating accommodation type: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update accommodation type")


@app.delete("/api/admin/accommodation-types/{type_id}")
async def delete_accommodation_type(
        type_id: str = Path(..., description="The accommodation type ID"),
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(type_id):
            raise HTTPException(status_code=400, detail="Invalid accommodation type ID")

        accommodation_type = await accommodation_types_collection.find_one({"_id": ObjectId(type_id)})
        if not accommodation_type:
            raise HTTPException(status_code=404, detail="Accommodation type not found")

        result = await accommodation_types_collection.delete_one({"_id": ObjectId(type_id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=400, detail="Failed to delete accommodation type")

        logger.info(f"Accommodation type deleted by {admin['email']}: {accommodation_type['name']}")

        return {"message": "Accommodation type deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting accommodation type: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete accommodation type")


# ============= Start Date Management =============

@app.get("/api/start-dates")
async def get_start_dates(
        is_active: Optional[bool] = None,
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100)
):
    try:
        query = {}
        if is_active is not None:
            query["is_active"] = is_active

        cursor = start_dates_collection.find(query).sort("year", 1).sort("semester", 1).skip(skip).limit(limit)
        start_dates = await cursor.to_list(length=limit)
        total = await start_dates_collection.count_documents(query)

        return {
            "total": total,
            "start_dates": [serialize_doc(sd) for sd in start_dates]
        }
    except Exception as e:
        logger.error(f"Error fetching start dates: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch start dates")


@app.get("/api/start-dates/{start_date_id}")
async def get_start_date(start_date_id: str = Path(..., description="The start date ID")):
    try:
        if not ObjectId.is_valid(start_date_id):
            raise HTTPException(status_code=400, detail="Invalid start date ID")

        start_date = await start_dates_collection.find_one({"_id": ObjectId(start_date_id)})
        if not start_date:
            raise HTTPException(status_code=404, detail="Start date not found")

        return serialize_doc(start_date)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching start date: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch start date")


@app.post("/api/admin/start-dates")
async def create_start_date(
        start_date: StartDateCreate,
        admin: dict = Depends(require_admin)
):
    try:
        existing_start_date = await start_dates_collection.find_one({
            "semester": start_date.semester,
            "year": start_date.year
        })
        if existing_start_date:
            raise HTTPException(status_code=400, detail="Start date for this semester and year already exists")

        start_date_data = {
            **start_date.dict(),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "created_by": admin["email"]
        }

        result = await start_dates_collection.insert_one(start_date_data)
        start_date_data['_id'] = str(result.inserted_id)

        logger.info(f"Start date created by {admin['email']}: {start_date.semester} {start_date.year}")

        return serialize_doc(start_date_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating start date: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create start date")


@app.put("/api/admin/start-dates/{start_date_id}")
async def update_start_date(
        start_date_id: str = Path(..., description="The start date ID"),
        start_date: StartDateUpdate = None,
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(start_date_id):
            raise HTTPException(status_code=400, detail="Invalid start date ID")

        existing_start_date = await start_dates_collection.find_one({"_id": ObjectId(start_date_id)})
        if not existing_start_date:
            raise HTTPException(status_code=404, detail="Start date not found")

        update_data = {k: v for k, v in start_date.dict().items() if v is not None}

        if ('semester' in update_data or 'year' in update_data):
            semester = update_data.get('semester', existing_start_date['semester'])
            year = update_data.get('year', existing_start_date['year'])

            if semester != existing_start_date['semester'] or year != existing_start_date['year']:
                duplicate = await start_dates_collection.find_one({
                    "semester": semester,
                    "year": year,
                    "_id": {"$ne": ObjectId(start_date_id)}
                })
                if duplicate:
                    raise HTTPException(status_code=400, detail="Start date for this semester and year already exists")

        update_data['updated_at'] = datetime.utcnow()
        update_data['updated_by'] = admin["email"]

        result = await start_dates_collection.update_one(
            {"_id": ObjectId(start_date_id)},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")

        updated_start_date = await start_dates_collection.find_one({"_id": ObjectId(start_date_id)})

        logger.info(
            f"Start date updated by {admin['email']}: {existing_start_date['semester']} {existing_start_date['year']}")

        return serialize_doc(updated_start_date)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating start date: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update start date")


@app.delete("/api/admin/start-dates/{start_date_id}")
async def delete_start_date(
        start_date_id: str = Path(..., description="The start date ID"),
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(start_date_id):
            raise HTTPException(status_code=400, detail="Invalid start date ID")

        start_date = await start_dates_collection.find_one({"_id": ObjectId(start_date_id)})
        if not start_date:
            raise HTTPException(status_code=404, detail="Start date not found")

        application_count = await applications_collection.count_documents({
            "start_date_id": start_date_id
        })
        if application_count > 0:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot delete start date with {application_count} associated applications"
            )

        result = await start_dates_collection.delete_one({"_id": ObjectId(start_date_id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=400, detail="Failed to delete start date")

        logger.info(f"Start date deleted by {admin['email']}: {start_date['semester']} {start_date['year']}")

        return {"message": "Start date deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting start date: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete start date")


# ============= Content Management =============

@app.get("/api/content")
async def get_content(
        section: Optional[str] = None,
        page: Optional[str] = None,
        key: Optional[str] = None
):
    try:
        query = {}
        if section:
            query["section"] = section
        if page:
            query["page"] = page
        if key:
            query["key"] = key

        cursor = content_collection.find(query).sort("section", 1).sort("key", 1)
        content = await cursor.to_list(length=1000)

        return [serialize_doc(item) for item in content]
    except Exception as e:
        logger.error(f"Error fetching content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch content")


@app.get("/api/content/{content_id}")
async def get_content_item(content_id: str = Path(..., description="The content item ID")):
    try:
        if not ObjectId.is_valid(content_id):
            raise HTTPException(status_code=400, detail="Invalid content ID")

        content = await content_collection.find_one({"_id": ObjectId(content_id)})
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")

        return serialize_doc(content)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch content")


@app.post("/api/admin/content")
async def create_content(
        content: ContentCreate,
        admin: dict = Depends(require_admin)
):
    try:
        existing_content = await content_collection.find_one({
            "section": content.section,
            "key": content.key,
            "page": content.page
        })
        if existing_content:
            raise HTTPException(status_code=400, detail="Content with this section and key already exists")

        content_data = {
            **content.dict(),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "created_by": admin["email"]
        }

        result = await content_collection.insert_one(content_data)
        content_data['_id'] = str(result.inserted_id)

        logger.info(f"Content created by {admin['email']}: {content.section}.{content.key}")

        return serialize_doc(content_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create content")


@app.put("/api/admin/content/{content_id}")
async def update_content(
        content_id: str = Path(..., description="The content ID"),
        content: ContentUpdate = None,
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(content_id):
            raise HTTPException(status_code=400, detail="Invalid content ID")

        existing_content = await content_collection.find_one({"_id": ObjectId(content_id)})
        if not existing_content:
            raise HTTPException(status_code=404, detail="Content not found")

        update_data = {k: v for k, v in content.dict().items() if v is not None}

        if ('section' in update_data or 'key' in update_data or 'page' in update_data):
            section = update_data.get('section', existing_content['section'])
            key = update_data.get('key', existing_content['key'])
            page = update_data.get('page', existing_content.get('page'))

            if (section != existing_content['section'] or
                    key != existing_content['key'] or
                    page != existing_content.get('page')):

                duplicate = await content_collection.find_one({
                    "section": section,
                    "key": key,
                    "page": page,
                    "_id": {"$ne": ObjectId(content_id)}
                })
                if duplicate:
                    raise HTTPException(status_code=400, detail="Content with this section and key already exists")

        update_data['updated_at'] = datetime.utcnow()
        update_data['updated_by'] = admin["email"]

        result = await content_collection.update_one(
            {"_id": ObjectId(content_id)},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=400, detail="No changes made")

        updated_content = await content_collection.find_one({"_id": ObjectId(content_id)})

        logger.info(f"Content updated by {admin['email']}: {existing_content['section']}.{existing_content['key']}")

        return serialize_doc(updated_content)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update content")


@app.delete("/api/admin/content/{content_id}")
async def delete_content(
        content_id: str = Path(..., description="The content ID"),
        admin: dict = Depends(require_admin)
):
    try:
        if not ObjectId.is_valid(content_id):
            raise HTTPException(status_code=400, detail="Invalid content ID")

        content = await content_collection.find_one({"_id": ObjectId(content_id)})
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")

        result = await content_collection.delete_one({"_id": ObjectId(content_id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=400, detail="Failed to delete content")

        logger.info(f"Content deleted by {admin['email']}: {content['section']}.{content['key']}")

        return {"message": "Content deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting content: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete content")


# ============= Options Endpoints (For Forms) =============

@app.get("/api/options/universities")
async def get_university_options():
    try:
        cursor = universities_collection.find({"is_active": True}).sort("name", 1)
        universities = await cursor.to_list(length=100)

        options = [
            {"value": str(uni["_id"]), "label": uni["name"]}
            for uni in universities
        ]

        return options
    except Exception as e:
        logger.error(f"Error fetching university options: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch university options")


@app.get("/api/options/programs")
async def get_program_options():
    try:
        cursor = programs_collection.find({"is_active": True}).sort("name", 1)
        programs = await cursor.to_list(length=100)

        options = [
            {"value": str(prog["_id"]), "label": prog["name"]}
            for prog in programs
        ]

        return options
    except Exception as e:
        logger.error(f"Error fetching program options: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch program options")


@app.get("/api/options/start-dates")
async def get_start_date_options():
    try:
        cursor = start_dates_collection.find({"is_active": True}).sort("year", 1).sort("semester", 1)
        start_dates = await cursor.to_list(length=50)

        options = [
            {"value": str(sd["_id"]), "label": f"{sd['semester'].title()} {sd['year']}"}
            for sd in start_dates
        ]

        return options
    except Exception as e:
        logger.error(f"Error fetching start date options: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch start date options")


@app.get("/api/options/services")
async def get_service_options():
    try:
        cursor = services_collection.find({"is_active": True}).sort("name", 1)
        services = await cursor.to_list(length=50)

        options = [
            {"value": str(service["_id"]), "label": service["name"]}
            for service in services
        ]

        return options
    except Exception as e:
        logger.error(f"Error fetching service options: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch service options")


@app.get("/api/options/accommodation-types")
async def get_accommodation_type_options():
    try:
        cursor = accommodation_types_collection.find({"is_active": True}).sort("name", 1)
        types = await cursor.to_list(length=50)

        options = [
            {"value": str(at["_id"]), "label": at["name"]}
            for at in types
        ]

        return options
    except Exception as e:
        logger.error(f"Error fetching accommodation type options: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch accommodation type options")


# ============= Application Submission =============

@app.post("/api/applications")
async def submit_application(data: ApplicationFormData, background_tasks: BackgroundTasks):
    try:
        # Verify that selected university, program, and start date exist
        university = await universities_collection.find_one({"_id": ObjectId(data.university)})
        if not university:
            raise HTTPException(status_code=400, detail="Selected university not found")

        program = await programs_collection.find_one({"_id": ObjectId(data.program)})
        if not program:
            raise HTTPException(status_code=400, detail="Selected program not found")

        start_date = await start_dates_collection.find_one({"_id": ObjectId(data.startDate)})
        if not start_date:
            raise HTTPException(status_code=400, detail="Selected start date not found")

        # Check for duplicate applications
        existing_application = await applications_collection.find_one({
            "data.email": data.email,
            "data.program": program["name"],
            "status": {"$in": ["pending", "approved"]}
        })

        if existing_application:
            raise HTTPException(status_code=400, detail="You already have an active application for this program")

        application_id = str(uuid.uuid4())
        application = {
            "application_id": application_id,
            "data": {
                **data.dict(),
                "university": university["name"],
                "program": program["name"],
                "startDate": f"{start_date['semester']} {start_date['year']}"
            },
            "status": "pending",
            "university_id": data.university,
            "program_id": data.program,
            "start_date_id": data.startDate,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }

        result = await applications_collection.insert_one(application)
        application['_id'] = str(result.inserted_id)

        # Track analytics
        analytics_event = {
            "event_type": "application_submitted",
            "application_id": application_id,
            "program": program["name"],
            "university": university["name"],
            "country": data.nationality,
            "timestamp": datetime.utcnow(),
        }
        await analytics_collection.insert_one(analytics_event)

        logger.info(f"Application submitted: {application_id}")

        return {
            "id": application_id,
            "status": "success",
            "message": "Application submitted successfully",
            "application": serialize_doc(application)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error submitting application: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to submit application")


# ============= Accommodation Requests =============

@app.post("/api/accommodations")
async def submit_accommodation_request(data: AccommodationRequest):
    try:
        request_id = str(uuid.uuid4())
        request_data = {
            "request_id": request_id,
            "data": data.dict(),
            "status": "pending",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }

        result = await accommodations_collection.insert_one(request_data)
        request_data['_id'] = str(result.inserted_id)

        # Track analytics
        analytics_event = {
            "event_type": "accommodation_request",
            "request_id": request_id,
            "university": data.university,
            "accommodation_type": data.accommodationType,
            "timestamp": datetime.utcnow(),
        }
        await analytics_collection.insert_one(analytics_event)

        logger.info(f"Accommodation request submitted: {request_id}")

        return {
            "id": request_id,
            "status": "success",
            "message": "Accommodation request submitted successfully",
            "request": serialize_doc(request_data)
        }
    except Exception as e:
        logger.error(f"Error submitting accommodation request: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to submit accommodation request")


# ============= Travel Requests =============

@app.post("/api/travel")
async def submit_travel_request(data: TravelRequest):
    try:
        request_id = str(uuid.uuid4())
        request_data = {
            "request_id": request_id,
            "data": data.dict(),
            "status": "pending",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }

        result = await travel_collection.insert_one(request_data)
        request_data['_id'] = str(result.inserted_id)

        # Track analytics
        analytics_event = {
            "event_type": "travel_request",
            "request_id": request_id,
            "university": data.university,
            "service_type": data.serviceType,
            "timestamp": datetime.utcnow(),
        }
        await analytics_collection.insert_one(analytics_event)

        logger.info(f"Travel request submitted: {request_id}")

        return {
            "id": request_id,
            "status": "success",
            "message": "Travel request submitted successfully",
            "request": serialize_doc(request_data)
        }
    except Exception as e:
        logger.error(f"Error submitting travel request: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to submit travel request")


# ============= Contact Messages =============

@app.post("/api/contact")
async def submit_contact_message(data: ContactMessage):
    try:
        message_id = str(uuid.uuid4())
        message_data = {
            "message_id": message_id,
            "data": data.dict(),
            "status": "unread",
            "created_at": datetime.utcnow(),
        }

        result = await contact_collection.insert_one(message_data)
        message_data['_id'] = str(result.inserted_id)

        # Track analytics
        analytics_event = {
            "event_type": "contact_submission",
            "message_id": message_id,
            "timestamp": datetime.utcnow(),
        }
        await analytics_collection.insert_one(analytics_event)

        logger.info(f"Contact message submitted: {message_id}")

        return {
            "id": message_id,
            "status": "success",
            "message": "Message received. We'll get back to you shortly.",
        }
    except Exception as e:
        logger.error(f"Error submitting contact message: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to submit contact message")


# ============= Dashboard and Analytics =============

@app.get("/api/admin/dashboard")
async def get_admin_dashboard(admin: dict = Depends(require_admin)):
    try:
        # Application statistics
        total_applications = await applications_collection.count_documents({})
        pending_applications = await applications_collection.count_documents({"status": "pending"})
        approved_applications = await applications_collection.count_documents({"status": "approved"})

        # University statistics
        total_universities = await universities_collection.count_documents({})
        featured_universities = await universities_collection.count_documents({"is_featured": True})

        # Program statistics
        total_programs = await programs_collection.count_documents({})
        featured_programs = await programs_collection.count_documents({"is_featured": True})

        # Blog statistics
        total_blog_posts = await blog_posts_collection.count_documents({})
        published_blog_posts = await blog_posts_collection.count_documents({"is_published": True})

        # Recent activity
        recent_applications = await applications_collection.find().sort("created_at", -1).limit(5).to_list(5)
        recent_blog_posts = await blog_posts_collection.find().sort("created_at", -1).limit(3).to_list(3)

        return {
            "overview": {
                "total_applications": total_applications,
                "pending_applications": pending_applications,
                "approved_applications": approved_applications,
                "total_universities": total_universities,
                "featured_universities": featured_universities,
                "total_programs": total_programs,
                "featured_programs": featured_programs,
                "total_blog_posts": total_blog_posts,
                "published_blog_posts": published_blog_posts,
            },
            "recent_activity": {
                "applications": [serialize_doc(app) for app in recent_applications],
                "blog_posts": [serialize_doc(post) for post in recent_blog_posts],
            }
        }
    except Exception as e:
        logger.error(f"Error fetching dashboard data: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch dashboard data")


# ============= File Upload =============

@app.post("/api/upload-document")
async def upload_document(
        file: UploadFile = File(...),
        document_type: str = Form(...),
        application_id: str = Form(...),
        credentials: HTTPAuthorizationCredentials = Depends(security)
):
    verify_token(credentials)

    try:
        allowed_types = ["application/pdf", "image/jpeg", "image/png"]
        if file.content_type not in allowed_types:
            raise HTTPException(status_code=400,
                                detail="File type not allowed. Only PDF, JPG, and PNG files are accepted.")

        max_size = 10 * 1024 * 1024
        content = await file.read()
        if len(content) > max_size:
            raise HTTPException(status_code=400, detail="File size too large. Maximum size is 10MB.")

        application = await applications_collection.find_one({"application_id": application_id})
        if not application:
            raise HTTPException(status_code=404, detail="Application not found")

        file_extension = file.filename.split('.')[-1]
        unique_filename = f"{application_id}_{document_type}_{datetime.utcnow().timestamp()}.{file_extension}"
        file_location = f"uploads/{unique_filename}"

        os.makedirs("uploads", exist_ok=True)
        with open(file_location, "wb") as buffer:
            buffer.write(content)

        document_data = {
            "filename": unique_filename,
            "original_filename": file.filename,
            "file_path": file_location,
            "document_type": document_type,
            "application_id": application_id,
            "file_size": len(content),
            "content_type": file.content_type,
            "uploaded_at": datetime.utcnow(),
        }

        result = await documents_collection.insert_one(document_data)
        document_data['_id'] = str(result.inserted_id)

        logger.info(f"Document uploaded for application {application_id}: {unique_filename}")

        return serialize_doc(document_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading document: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to upload document")


# ============= Application Management =============

@app.get("/api/applications")
async def get_applications(
        credentials: HTTPAuthorizationCredentials = Depends(security),
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=100),
        status: Optional[str] = None,
        email: Optional[str] = None
):
    verify_token(credentials)

    try:
        query = {}
        if status:
            query["status"] = status
        if email:
            query["data.email"] = email

        cursor = applications_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
        applications = await cursor.to_list(length=limit)
        total = await applications_collection.count_documents(query)

        return {
            "total": total,
            "items": [serialize_doc(app) for app in applications],
            "skip": skip,
            "limit": limit,
        }
    except Exception as e:
        logger.error(f"Error fetching applications: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch applications")


@app.get("/api/applications/{application_id}")
async def get_application(
        application_id: str = Path(..., description="The application ID"),
        credentials: HTTPAuthorizationCredentials = Depends(security),
):
    verify_token(credentials)

    try:
        application = await applications_collection.find_one({"application_id": application_id})
        if not application:
            raise HTTPException(status_code=404, detail="Application not found")

        documents = await documents_collection.find({"application_id": application_id}).to_list(None)

        return {
            "application": serialize_doc(application),
            "documents": [serialize_doc(doc) for doc in documents]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching application: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch application")


@app.patch("/api/applications/{application_id}")
async def update_application(
        application_id: str = Path(..., description="The application ID"),
        status: str = Query(..., description="New application status"),
        credentials: HTTPAuthorizationCredentials = Depends(security),
):
    verify_token(credentials)

    try:
        valid_statuses = ["pending", "under_review", "approved", "rejected", "waiting_list"]
        if status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")

        result = await applications_collection.update_one(
            {"application_id": application_id},
            {
                "$set": {
                    "status": status,
                    "updated_at": datetime.utcnow()
                }
            }
        )

        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Application not found")

        analytics_event = {
            "event_type": "application_status_updated",
            "application_id": application_id,
            "new_status": status,
            "timestamp": datetime.utcnow(),
        }
        await analytics_collection.insert_one(analytics_event)

        logger.info(f"Application {application_id} status updated to {status}")

        updated_application = await applications_collection.find_one({"application_id": application_id})
        return serialize_doc(updated_application)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating application: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update application")


# ============= Form Validation =============

@app.post("/api/validate-application")
async def validate_application_step(data: dict):
    try:
        step = data.get("step")
        form_data = data.get("formData", {})
        errors = {}

        if step == 1:
            required_fields = ["firstName", "lastName", "email", "phone", "dateOfBirth", "nationality"]
            for field in required_fields:
                if not form_data.get(field):
                    errors[field] = "This field is required"

            email = form_data.get("email")
            if email and "@" not in email:
                errors["email"] = "Please enter a valid email address"

            phone = form_data.get("phone")
            if phone and len(phone) < 5:
                errors["phone"] = "Please enter a valid phone number"

        elif step == 2:
            required_fields = ["highSchool", "gpa"]
            for field in required_fields:
                if not form_data.get(field):
                    errors[field] = "This field is required"

            gpa = form_data.get("gpa")
            if gpa:
                try:
                    gpa_value = float(gpa)
                    if gpa_value < 0 or gpa_value > 4.0:
                        errors["gpa"] = "GPA must be between 0.0 and 4.0"
                except ValueError:
                    errors["gpa"] = "Please enter a valid GPA"

        elif step == 3:
            required_fields = ["university", "program", "startDate"]
            for field in required_fields:
                if not form_data.get(field):
                    errors[field] = "This field is required"

        elif step == 4:
            pass

        return {"valid": len(errors) == 0, "errors": errors}
    except Exception as e:
        logger.error(f"Error validating application: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to validate application")


# ============= Cloudinary Image Upload =============

@app.post("/api/upload/image", response_model=ImageUploadResponse)
async def upload_image(
        file: UploadFile = File(...),
        folder: str = Form("studyright"),
        transformation: Optional[str] = Form(None),
        credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Upload an image to Cloudinary
    """
    verify_token(credentials)

    try:
        # Validate file type
        allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif"]
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail="File type not allowed. Only JPEG, PNG, WebP, and GIF images are accepted."
            )

        # Validate file size (max 10MB)
        max_size = 10 * 1024 * 1024
        content = await file.read()
        if len(content) > max_size:
            raise HTTPException(status_code=400, detail="File size too large. Maximum size is 10MB.")

        # Prepare upload options
        upload_options = {
            "folder": folder,
            "resource_type": "image"
        }

        # Add transformations if provided
        if transformation:
            upload_options["transformation"] = transformation

        # Upload to Cloudinary
        upload_result = cloudinary.uploader.upload(
            content,
            **upload_options
        )

        logger.info(f"Image uploaded to Cloudinary: {upload_result['public_id']}")

        return ImageUploadResponse(
            public_id=upload_result['public_id'],
            url=upload_result['url'],
            secure_url=upload_result['secure_url'],
            format=upload_result['format'],
            resource_type=upload_result['resource_type'],
            width=upload_result['width'],
            height=upload_result['height'],
            bytes=upload_result['bytes']
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading image to Cloudinary: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to upload image")


@app.post("/api/upload/image/unsigned", response_model=ImageUploadResponse)
async def upload_image_unsigned(
        file: UploadFile = File(...),
        upload_preset: str = Form(...),
        folder: str = Form("studyright")
):
    """
    Upload an image to Cloudinary without authentication (for client-side uploads)
    Requires unsigned upload preset to be configured in Cloudinary
    """
    try:
        # Validate file type
        allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif"]
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail="File type not allowed. Only JPEG, PNG, WebP, and GIF images are accepted."
            )

        # Validate file size (max 10MB)
        max_size = 10 * 1024 * 1024
        content = await file.read()
        if len(content) > max_size:
            raise HTTPException(status_code=400, detail="File size too large. Maximum size is 10MB.")

        # Upload to Cloudinary with unsigned preset
        upload_result = cloudinary.uploader.unsigned_upload(
            content,
            upload_preset,
            folder=folder
        )

        logger.info(f"Image uploaded to Cloudinary (unsigned): {upload_result['public_id']}")

        return ImageUploadResponse(
            public_id=upload_result['public_id'],
            url=upload_result['url'],
            secure_url=upload_result['secure_url'],
            format=upload_result['format'],
            resource_type=upload_result['resource_type'],
            width=upload_result['width'],
            height=upload_result['height'],
            bytes=upload_result['bytes']
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading image to Cloudinary (unsigned): {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to upload image")


@app.delete("/api/upload/image/{public_id}")
async def delete_image(
        public_id: str,
        credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Delete an image from Cloudinary
    """
    verify_token(credentials)

    try:
        result = cloudinary.uploader.destroy(public_id)

        if result.get('result') == 'ok':
            logger.info(f"Image deleted from Cloudinary: {public_id}")
            return {"message": "Image deleted successfully"}
        else:
            logger.error(f"Failed to delete image from Cloudinary: {result}")
            raise HTTPException(status_code=400, detail="Failed to delete image")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting image from Cloudinary: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete image")


@app.get("/api/upload/signature")
async def get_upload_signature(
        folder: str = Query("studyright"),
        credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Generate signature for client-side uploads
    """
    verify_token(credentials)

    try:
        timestamp = int(datetime.now().timestamp())

        params = {
            "timestamp": timestamp,
            "folder": folder
        }

        signature = cloudinary.utils.api_sign_request(params, CLOUDINARY_API_SECRET)

        return {
            "signature": signature,
            "timestamp": timestamp,
            "folder": folder,
            "cloud_name": CLOUDINARY_CLOUD_NAME,
            "api_key": CLOUDINARY_API_KEY
        }

    except Exception as e:
        logger.error(f"Error generating upload signature: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to generate upload signature")


# ============= Startup =============

@app.on_event("startup")
async def startup_event():
    # Create indexes for better performance
    await applications_collection.create_index("application_id", unique=True)
    await applications_collection.create_index("data.email")
    await applications_collection.create_index("status")
    await applications_collection.create_index("created_at")

    await universities_collection.create_index("name", unique=True)
    await universities_collection.create_index("slug", unique=True)
    await universities_collection.create_index("is_featured")
    await universities_collection.create_index("is_active")
    await universities_collection.create_index("world_ranking")

    await programs_collection.create_index("name", unique=True)
    await programs_collection.create_index("slug", unique=True)
    await programs_collection.create_index("category")
    await programs_collection.create_index("is_featured")
    await programs_collection.create_index("is_active")

    await start_dates_collection.create_index([("semester", 1), ("year", 1)], unique=True)
    await start_dates_collection.create_index("is_active")

    await blog_posts_collection.create_index("slug", unique=True)
    await blog_posts_collection.create_index("is_published")
    await blog_posts_collection.create_index("is_featured")
    await blog_posts_collection.create_index("category")
    await blog_posts_collection.create_index("tags")
    await blog_posts_collection.create_index("created_at")

    await services_collection.create_index("name", unique=True)
    await services_collection.create_index("category")
    await services_collection.create_index("is_active")

    await accommodation_types_collection.create_index("name", unique=True)
    await accommodation_types_collection.create_index("is_active")

    await content_collection.create_index([("section", 1), ("key", 1), ("page", 1)], unique=True)

    await users_collection.create_index("email", unique=True)

    # Create default admin user if not exists
    admin_email = "admin@studyright.uk"
    existing_admin = await users_collection.find_one({"email": admin_email})
    if not existing_admin:
        admin_user = {
            "email": admin_email,
            "password_hash": hash_password("admin123"),
            "full_name": "System Administrator",
            "role": "admin",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        await users_collection.insert_one(admin_user)
        logger.info("Default admin user created")

    logger.info("FastAPI startup complete. MongoDB indexes created.")


# ============= Error Handlers =============

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "status_code": exc.status_code},
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global error handler: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": "An unexpected error occurred"},
    )

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")