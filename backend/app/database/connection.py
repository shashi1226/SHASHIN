
import os
import logging
from pathlib import Path

from dotenv import load_dotenv
from pymongo import AsyncMongoClient


# ============================================================
# CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

# Locate the backend directory and load its .env file.
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

load_dotenv(ENV_FILE)

MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DATABASE = os.getenv(
    "MONGODB_DATABASE",
    "shashin_db",
)

# Connection references
mongo_client = None
mongo_database = None


# ============================================================
# CONNECT TO MONGODB
# ============================================================

async def connect_to_mongodb():
    """
    Connect to MongoDB Atlas using PyMongo's async API.
    Verify the connection with an administrative ping.
    """

    global mongo_client, mongo_database

    if not MONGODB_URI:
        raise RuntimeError(
            "MONGODB_URI is missing from the backend .env file."
        )

    try:
        mongo_client = AsyncMongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=5000,
        )

        # Verify that MongoDB is reachable.
        await mongo_client.admin.command("ping")

        # Select the configured database.
        mongo_database = mongo_client[MONGODB_DATABASE]

        logger.info(
            "MongoDB connected successfully. Database: %s",
            MONGODB_DATABASE,
        )

        return mongo_database

    except Exception:
        logger.exception("MongoDB connection failed.")

        if mongo_client is not None:
            await mongo_client.close()

        mongo_client = None
        mongo_database = None

        raise


# ============================================================
# GET DATABASE
# ============================================================

def get_database():
    """
    Return the active MongoDB database instance.
    """

    if mongo_database is None:
        raise RuntimeError(
            "MongoDB is not connected. "
            "Check the FastAPI application startup."
        )

    return mongo_database


# ============================================================
# DATABASE HEALTH CHECK
# ============================================================

async def ping_mongodb():
    """
    Check whether MongoDB is responding.
    """

    if mongo_client is None:
        raise RuntimeError("MongoDB client is not initialized.")

    await mongo_client.admin.command("ping")

    return True


# ============================================================
# CLOSE CONNECTION
# ============================================================

async def close_mongodb_connection():
    """
    Close the MongoDB client during application shutdown.
    """

    global mongo_client, mongo_database

    if mongo_client is not None:
        await mongo_client.close()

    mongo_client = None
    mongo_database = None

    logger.info("MongoDB connection closed.")
