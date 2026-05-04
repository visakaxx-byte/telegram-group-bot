"""
Database initialization script
"""
import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from database.connection import init_db
from loguru import logger


async def main():
    """Initialize database"""
    logger.info("Initializing database...")
    try:
        await init_db()
        logger.success("Database initialized successfully!")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
