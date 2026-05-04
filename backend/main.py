"""
Main Application Entry Point
FastAPI application with REST API and WebSocket support
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn
from loguru import logger
import sys
from datetime import datetime
import uuid
import asyncio

from api.routes import router as api_router
from api.websocket import ConnectionManager
from database.connection import init_db, close_db
from config.settings import settings


# ============================================================================
# WebSocket Manager Instance
# ============================================================================
ws_manager = ConnectionManager()


# ============================================================================
# Lifespan Context Manager
# ============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting Telegram Group Bot Backend...")
    await init_db()
    logger.info("Database initialized")

    # Store ws_manager in app state for access in routes
    app.state.ws_manager = ws_manager

    yield

    # Shutdown
    logger.info("Shutting down Telegram Group Bot Backend...")
    await close_db()
    logger.info("Database connections closed")


# ============================================================================
# FastAPI Application
# ============================================================================
app = FastAPI(
    title="Telegram Group Bot API",
    description="智能客服群组管理系统 API",
    version="1.0.0",
    lifespan=lifespan
)


# ============================================================================
# CORS Middleware
# ============================================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# Configure Logging
# ============================================================================
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    level=settings.log_level
)
logger.add(
    "logs/app_{time:YYYY-MM-DD}.log",
    rotation="00:00",
    retention="30 days",
    level=settings.log_level,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}"
)


# ============================================================================
# Include Routers
# ============================================================================
app.include_router(api_router)


# ============================================================================
# Root Endpoint
# ============================================================================
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Telegram Group Bot API",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "database": "connected",
        "websocket_connections": len(ws_manager.active_connections)
    }


# ============================================================================
# WebSocket Endpoint
# ============================================================================
@app.websocket("/ws/frontend")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for frontend real-time communication

    Message format:
    {
        "type": "subscribe" | "unsubscribe" | "ping",
        "target": "staff" | "group" | "conversation",
        "target_id": int,
        "client_id": str (optional, auto-generated if not provided)
    }
    """
    client_id = str(uuid.uuid4())
    await ws_manager.connect(websocket, client_id)

    try:
        # Send welcome message
        await websocket.send_json({
            "event": "connected",
            "client_id": client_id,
            "timestamp": datetime.utcnow().isoformat()
        })

        while True:
            # Receive message from client
            data = await websocket.receive_json()
            message_type = data.get("type")

            if message_type == "ping":
                # Respond to ping
                await websocket.send_json({
                    "event": "pong",
                    "timestamp": datetime.utcnow().isoformat()
                })

            elif message_type == "subscribe":
                # Subscribe to events
                target = data.get("target")
                target_id = data.get("target_id")

                if target == "staff" and target_id:
                    ws_manager.subscribe_staff(client_id, target_id)
                    await websocket.send_json({
                        "event": "subscribed",
                        "target": "staff",
                        "target_id": target_id
                    })

                elif target == "group" and target_id:
                    ws_manager.subscribe_group(client_id, target_id)
                    await websocket.send_json({
                        "event": "subscribed",
                        "target": "group",
                        "target_id": target_id
                    })

                elif target == "conversation" and target_id:
                    ws_manager.subscribe_conversation(client_id, target_id)
                    await websocket.send_json({
                        "event": "subscribed",
                        "target": "conversation",
                        "target_id": target_id
                    })

            elif message_type == "unsubscribe":
                # Unsubscribe logic can be added here if needed
                pass

            else:
                logger.warning(f"Unknown message type: {message_type}")

    except WebSocketDisconnect:
        ws_manager.disconnect(client_id)
        logger.info(f"Client {client_id} disconnected")
    except Exception as e:
        logger.error(f"WebSocket error for client {client_id}: {e}")
        ws_manager.disconnect(client_id)


# ============================================================================
# Main Entry Point
# ============================================================================
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=settings.server_reload,
        log_level="info"
    )
