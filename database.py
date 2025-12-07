"""
Database connection and configuration
"""
from pymongo import MongoClient
from pymongo.database import Database
import os
from dotenv import load_dotenv

load_dotenv()

# MongoDB connection
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "quickphysio")

client: MongoClient = None
db: Database = None


def connect_to_mongo():
    """Connect to MongoDB"""
    global client, db
    try:
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        db = client[DATABASE_NAME]
        # Test connection
        client.admin.command('ping')
        print("✅ MongoDB connected successfully")
        return db
    except Exception as e:
        print(f"⚠️ MongoDB connection error: {e}")
        print("⚠️ Backend will start but database operations will fail until MongoDB is running")
        print("⚠️ To start MongoDB: brew services start mongodb-community")
        # Don't raise, allow server to start without MongoDB
        # Create a dummy connection for now
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        db = client[DATABASE_NAME]
        return db


def close_mongo_connection():
    """Close MongoDB connection"""
    global client
    if client:
        client.close()
        print("MongoDB connection closed")


def get_database():
    """Get database instance"""
    return db

