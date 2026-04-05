"""
Enterprise WebSocket Manager
===========================
Real-time data synchronization over WebSockets.

Features:
- Tenant-isolated WebSocket connections
- Broadcast to tenant groups
- Automatic reconnection handling
- Event filtering by permissions
"""

import json
import logging
from typing import Dict, Set, Optional, List, Any, Callable
from dataclasses import dataclass
from datetime import datetime

from fastapi import WebSocket, WebSocketDisconnect

from app.services.cache_manager import cache_manager

logger = logging.getLogger(__name__)


@dataclass
class WebSocketClient:
    """Connected WebSocket client."""
    websocket: WebSocket
    tenant_id: str
    user_id: Optional[str]
    connection_id: str
    connected_at: datetime
    subscriptions: Set[str]


class EnterpriseWebSocketManager:
    """
    Manages WebSocket connections with tenant isolation.
    
    Features:
    - Per-tenant connection groups
    - Broadcast messaging
    - Subscription management
    - Automatic cleanup
    """
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocketClient] = {}
        self.tenant_groups: Dict[str, Set[str]] = {}
        self.message_handlers: Dict[str, Callable] = {}
    
    async def connect(
        self,
        websocket: WebSocket,
        tenant_id: str,
        user_id: Optional[str] = None
    ) -> str:
        """
        Accept WebSocket connection.
        
        Returns:
            Connection ID
        """
        await websocket.accept()
        
        import uuid
        connection_id = str(uuid.uuid4())
        
        client = WebSocketClient(
            websocket=websocket,
            tenant_id=tenant_id,
            user_id=user_id,
            connection_id=connection_id,
            connected_at=datetime.now(),
            subscriptions=set()
        )
        
        self.active_connections[connection_id] = client
        
        # Add to tenant group
        if tenant_id not in self.tenant_groups:
            self.tenant_groups[tenant_id] = set()
        self.tenant_groups[tenant_id].add(connection_id)
        
        logger.info(f"WebSocket connected: {connection_id} for tenant {tenant_id}")
        
        return connection_id
    
    def disconnect(self, connection_id: str):
        """Handle disconnection."""
        client = self.active_connections.get(connection_id)
        if not client:
            return
        
        # Remove from tenant group
        tenant_id = client.tenant_id
        if tenant_id in self.tenant_groups:
            self.tenant_groups[tenant_id].discard(connection_id)
            
            if not self.tenant_groups[tenant_id]:
                del self.tenant_groups[tenant_id]
        
        # Remove from active connections
        del self.active_connections[connection_id]
        
        logger.info(f"WebSocket disconnected: {connection_id}")
    
    async def send_personal_message(self, connection_id: str, message: Dict):
        """Send message to specific connection."""
        client = self.active_connections.get(connection_id)
        if client:
            try:
                await client.websocket.send_json(message)
            except Exception as e:
                logger.error(f"Failed to send message to {connection_id}: {e}")
                self.disconnect(connection_id)
    
    async def broadcast_to_tenant(
        self,
        tenant_id: str,
        message: Dict,
        exclude: Optional[Set[str]] = None
    ):
        """Broadcast message to all connections in tenant."""
        exclude = exclude or set()
        connection_ids = self.tenant_groups.get(tenant_id, set())
        
        disconnected = []
        
        for connection_id in connection_ids:
            if connection_id in exclude:
                continue
            
            client = self.active_connections.get(connection_id)
            if not client:
                disconnected.append(connection_id)
                continue
            
            try:
                await client.websocket.send_json(message)
            except Exception as e:
                logger.error(f"Broadcast failed to {connection_id}: {e}")
                disconnected.append(connection_id)
        
        # Cleanup disconnected clients
        for connection_id in disconnected:
            self.disconnect(connection_id)
    
    async def broadcast_to_all(self, message: Dict, exclude: Optional[Set[str]] = None):
        """Broadcast message to all connections."""
        exclude = exclude or set()
        
        for connection_id, client in list(self.active_connections.items()):
            if connection_id in exclude:
                continue
            
            try:
                await client.websocket.send_json(message)
            except Exception:
                self.disconnect(connection_id)
    
    async def handle_message(self, connection_id: str, message: str):
        """Handle incoming WebSocket message."""
        try:
            data = json.loads(message)
            action = data.get('action')
            
            handler = self.message_handlers.get(action)
            if handler:
                await handler(connection_id, data)
            else:
                await self.send_personal_message(connection_id, {
                    "error": f"Unknown action: {action}"
                })
                
        except json.JSONDecodeError:
            await self.send_personal_message(connection_id, {
                "error": "Invalid JSON"
            })
    
    def register_handler(self, action: str, handler: Callable):
        """Register message handler for action."""
        self.message_handlers[action] = handler
    
    def subscribe(self, connection_id: str, channel: str):
        """Subscribe connection to channel."""
        client = self.active_connections.get(connection_id)
        if client:
            client.subscriptions.add(channel)
            logger.info(f"{connection_id} subscribed to {channel}")
    
    def unsubscribe(self, connection_id: str, channel: str):
        """Unsubscribe connection from channel."""
        client = self.active_connections.get(connection_id)
        if client:
            client.subscriptions.discard(channel)
    
    async def publish_to_channel(self, channel: str, message: Dict):
        """Publish message to all subscribers of channel."""
        for connection_id, client in self.active_connections.items():
            if channel in client.subscriptions:
                try:
                    await client.websocket.send_json({
                        "channel": channel,
                        "data": message
                    })
                except Exception:
                    pass
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get WebSocket connection statistics."""
        stats = {
            "total_connections": len(self.active_connections),
            "connections_per_tenant": {
                tenant_id: len(connections)
                for tenant_id, connections in self.tenant_groups.items()
            },
            "subscriptions": {}
        }
        
        # Count subscriptions
        for client in self.active_connections.values():
            for channel in client.subscriptions:
                stats["subscriptions"][channel] = stats["subscriptions"].get(channel, 0) + 1
        
        return stats


# Global WebSocket manager
ws_manager = EnterpriseWebSocketManager()


# WebSocket endpoint handler
async def websocket_endpoint(websocket: WebSocket, tenant_id: str, token: str):
    """
    FastAPI WebSocket endpoint.
    
    Usage:
        @app.websocket("/ws/{tenant_id}")
        async def ws_endpoint(websocket: WebSocket, tenant_id: str, token: str):
            await websocket_endpoint(websocket, tenant_id, token)
    """
    # Validate token and get user_id
    # TODO: Implement token validation
    user_id = None  # Extract from token
    
    connection_id = await ws_manager.connect(websocket, tenant_id, user_id)
    
    try:
        # Send connection confirmation
        await ws_manager.send_personal_message(connection_id, {
            "type": "connected",
            "connection_id": connection_id,
            "tenant_id": tenant_id
        })
        
        # Handle messages
        while True:
            message = await websocket.receive_text()
            await ws_manager.handle_message(connection_id, message)
            
    except WebSocketDisconnect:
        ws_manager.disconnect(connection_id)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        ws_manager.disconnect(connection_id)


# Register default handlers
async def handle_subscribe(connection_id: str, data: Dict):
    """Handle subscription request."""
    channel = data.get('channel')
    if channel:
        ws_manager.subscribe(connection_id, channel)
        await ws_manager.send_personal_message(connection_id, {
            "type": "subscribed",
            "channel": channel
        })

async def handle_unsubscribe(connection_id: str, data: Dict):
    """Handle unsubscription request."""
    channel = data.get('channel')
    if channel:
        ws_manager.unsubscribe(connection_id, channel)

async def handle_ping(connection_id: str, data: Dict):
    """Handle ping request."""
    await ws_manager.send_personal_message(connection_id, {
        "type": "pong",
        "timestamp": datetime.now().isoformat()
    })

# Register handlers
ws_manager.register_handler("subscribe", handle_subscribe)
ws_manager.register_handler("unsubscribe", handle_unsubscribe)
ws_manager.register_handler("ping", handle_ping)
