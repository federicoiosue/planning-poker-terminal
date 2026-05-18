#!/usr/bin/env python3
"""
Planning Poker Server
WebSocket server that manages planning poker sessions
"""

import asyncio
import json
import websockets
from typing import Dict, Set, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class User:
    id: str
    name: str
    vote: Optional[str] = None


@dataclass
class Session:
    id: str
    name: str
    users: Dict[str, User]
    created_at: str
    moderator_id: str
    votes_revealed: bool = False
    average: Optional[float] = None
    agreement_percentage: Optional[float] = None


class PlanningPokerServer:
    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.sessions: Dict[str, Session] = {}
        self.client_sessions: Dict[websockets.WebSocketServerProtocol, str] = {}  # client -> session_id
        self.client_users: Dict[websockets.WebSocketServerProtocol, User] = {}  # client -> user

    def generate_session_id(self) -> str:
        """Generate a unique session ID"""
        import random
        import string
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

    def generate_user_id(self) -> str:
        """Generate a unique user ID"""
        import random
        import string
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))

    def calculate_statistics(self, session: Session):
        """Calculate average and agreement percentage for the session"""
        numeric_votes = []
        vote_counts = {}
        total_voters = 0

        for user in session.users.values():
            if user.vote:
                total_voters += 1
                vote_counts[user.vote] = vote_counts.get(user.vote, 0) + 1

                # Only count numeric votes for average
                try:
                    numeric_votes.append(float(user.vote))
                except ValueError:
                    pass  # Ignore non-numeric votes like "?" and "☕"

        # Calculate average (only for numeric votes)
        if numeric_votes:
            session.average = round(sum(numeric_votes) / len(numeric_votes), 2)
        else:
            session.average = None

        # Calculate agreement percentage
        if total_voters > 0 and vote_counts:
            most_common_vote = max(vote_counts.values())
            session.agreement_percentage = round((most_common_vote / total_voters) * 100, 1)
        else:
            session.agreement_percentage = None

    async def broadcast_to_session(self, session_id: str, message: dict, exclude: Optional[websockets.WebSocketServerProtocol] = None):
        """Broadcast a message to all clients in a session"""
        if session_id not in self.sessions:
            return

        for client, sid in self.client_sessions.items():
            if sid == session_id and client != exclude:
                try:
                    await client.send(json.dumps(message))
                except:
                    # Client disconnected, will be cleaned up
                    pass

    async def handle_message(self, websocket: websockets.WebSocketServerProtocol, message: dict):
        """Handle incoming message from a client"""
        msg_type = message.get("type")

        if msg_type == "create_session":
            await self.create_session(websocket, message)
        elif msg_type == "join_session":
            await self.join_session(websocket, message)
        elif msg_type == "vote":
            await self.handle_vote(websocket, message)
        elif msg_type == "reveal_votes":
            await self.reveal_votes(websocket, message)
        elif msg_type == "reset_votes":
            await self.reset_votes(websocket, message)
        elif msg_type == "leave_session":
            await self.leave_session(websocket)
        else:
            await websocket.send(json.dumps({"type": "error", "message": "Unknown message type"}))

    async def create_session(self, websocket: websockets.WebSocketServerProtocol, message: dict):
        """Create a new session"""
        session_name = message.get("session_name", "Planning Poker Session")
        user_name = message.get("user_name", "Moderator")

        session_id = self.generate_session_id()
        user_id = self.generate_user_id()

        user = User(id=user_id, name=user_name)
        session = Session(
            id=session_id,
            name=session_name,
            users={user_id: user},
            created_at=datetime.now().isoformat(),
            moderator_id=user_id
        )

        self.sessions[session_id] = session
        self.client_sessions[websocket] = session_id
        self.client_users[websocket] = user

        response = {
            "type": "session_created",
            "session_id": session_id,
            "session": asdict(session),
            "user_id": user_id
        }
        await websocket.send(json.dumps(response))
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Session created: {session_id} by {user_name}")

    async def join_session(self, websocket: websockets.WebSocketServerProtocol, message: dict):
        """Join an existing session"""
        session_id = message.get("session_id")
        user_name = message.get("user_name", "User")

        if session_id not in self.sessions:
            await websocket.send(json.dumps({"type": "error", "message": "Session not found"}))
            return

        session = self.sessions[session_id]
        user_id = self.generate_user_id()

        user = User(id=user_id, name=user_name)
        session.users[user_id] = user

        self.client_sessions[websocket] = session_id
        self.client_users[websocket] = user

        # Send session info to the new user
        response = {
            "type": "session_joined",
            "session": asdict(session),
            "user_id": user_id
        }
        await websocket.send(json.dumps(response))

        # Notify other users in the session
        await self.broadcast_to_session(session_id, {
            "type": "user_joined",
            "user": asdict(user)
        }, exclude=websocket)

        print(f"[{datetime.now().strftime('%H:%M:%S')}] {user_name} joined session {session_id}")

    async def handle_vote(self, websocket: websockets.WebSocketServerProtocol, message: dict):
        """Handle a user's vote"""
        if websocket not in self.client_users:
            return

        user = self.client_users[websocket]
        session_id = self.client_sessions[websocket]
        session = self.sessions.get(session_id)

        if not session:
            return

        vote = message.get("vote")
        user.vote = vote

        # Broadcast updated user info
        await self.broadcast_to_session(session_id, {
            "type": "user_voted",
            "user": asdict(user)
        })

        print(f"[{datetime.now().strftime('%H:%M:%S')}] {user.name} voted in session {session_id}")

    async def reveal_votes(self, websocket: websockets.WebSocketServerProtocol, message: dict):
        """Reveal all votes in the session"""
        if websocket not in self.client_users:
            return

        user = self.client_users[websocket]
        session_id = self.client_sessions[websocket]
        session = self.sessions.get(session_id)

        if not session or user.id != session.moderator_id:
            await websocket.send(json.dumps({"type": "error", "message": "Only moderator can reveal votes"}))
            return

        session.votes_revealed = True

        # Calculate statistics
        self.calculate_statistics(session)

        # Broadcast updated session
        await self.broadcast_to_session(session_id, {
            "type": "session_updated",
            "session": asdict(session)
        })

        print(f"[{datetime.now().strftime('%H:%M:%S')}] Votes revealed in session {session_id}")

    async def reset_votes(self, websocket: websockets.WebSocketServerProtocol, message: dict):
        """Reset all votes in the session"""
        if websocket not in self.client_users:
            return

        user = self.client_users[websocket]
        session_id = self.client_sessions[websocket]
        session = self.sessions.get(session_id)

        if not session or user.id != session.moderator_id:
            await websocket.send(json.dumps({"type": "error", "message": "Only moderator can reset votes"}))
            return

        session.votes_revealed = False
        session.average = None
        session.agreement_percentage = None
        for u in session.users.values():
            u.vote = None

        # Broadcast updated session
        await self.broadcast_to_session(session_id, {
            "type": "session_updated",
            "session": asdict(session)
        })

        print(f"[{datetime.now().strftime('%H:%M:%S')}] Votes reset in session {session_id}")

    async def leave_session(self, websocket: websockets.WebSocketServerProtocol):
        """Handle a user leaving the session"""
        if websocket not in self.client_users:
            return

        user = self.client_users[websocket]
        session_id = self.client_sessions[websocket]
        session = self.sessions.get(session_id)

        if session:
            # Remove user from session
            if user.id in session.users:
                del session.users[user.id]

            # If moderator left, assign new moderator or delete session
            if user.id == session.moderator_id:
                if session.users:
                    # Assign new moderator
                    new_moderator_id = next(iter(session.users))
                    session.moderator_id = new_moderator_id
                    await self.broadcast_to_session(session_id, {
                        "type": "moderator_changed",
                        "moderator_id": new_moderator_id
                    })
                else:
                    # Delete empty session
                    del self.sessions[session_id]
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Session {session_id} deleted (empty)")

            # Notify other users
            if session_id in self.sessions:
                await self.broadcast_to_session(session_id, {
                    "type": "user_left",
                    "user_id": user.id
                }, exclude=websocket)

        # Clean up client mappings
        del self.client_sessions[websocket]
        del self.client_users[websocket]

        print(f"[{datetime.now().strftime('%H:%M:%S')}] {user.name} left session {session_id}")

    async def handle_client(self, websocket: websockets.WebSocketServerProtocol):
        """Handle a client connection"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] New client connected")
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    await self.handle_message(websocket, data)
                except json.JSONDecodeError:
                    await websocket.send(json.dumps({"type": "error", "message": "Invalid JSON"}))
                except Exception as e:
                    await websocket.send(json.dumps({"type": "error", "message": str(e)}))
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            await self.leave_session(websocket)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Client disconnected")

    async def start(self):
        """Start the WebSocket server"""
        print(f"Planning Poker Server starting on {self.host}:{self.port}")
        async with websockets.serve(self.handle_client, self.host, self.port):
            print(f"Server running at ws://{self.host}:{self.port}")
            await asyncio.Future()  # Run forever


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Planning Poker Server")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8765, help="Port to bind to (default: 8765)")
    args = parser.parse_args()

    server = PlanningPokerServer(host=args.host, port=args.port)
    asyncio.run(server.start())


if __name__ == "__main__":
    main()