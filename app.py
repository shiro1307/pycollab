from copy import deepcopy
import time

import socketio
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import uvicorn

app = FastAPI()
sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")
socket_app = socketio.ASGIApp(sio, app)

# sid -> {"username": str, "room": str | None, "connected": bool,
#         "last_seen": float}
players = {}
# room_id -> {"players": set[sid], "state": dict}
rooms = {}


@app.get("/", response_class=HTMLResponse)
async def index():
    with open("index.html", "r", encoding="utf-8") as file:
        return file.read()


# ---------- Server helpers ----------

def server_time():
    """Return authoritative server time as Unix seconds."""
    return time.time()


def create_room(room_id):
    """Create room when absent and return it."""
    return rooms.setdefault(room_id, {"players": set(), "state": {}})


def delete_room(room_id):
    """Delete empty room. Return whether deletion happened."""
    room = rooms.get(room_id)
    if room is None or room["players"]:
        return False
    rooms.pop(room_id)
    return True


def get_room_players(room_id):
    """Return public records for connected players in room."""
    room = rooms.get(room_id)
    if not room:
        return []
    return [
        {"username": players[sid]["username"], "connected": players[sid]["connected"]}
        for sid in room["players"]
        if sid in players
    ]


def get_room_state(room_id):
    """Return copy of room shared state."""
    room = rooms.get(room_id)
    return deepcopy(room["state"]) if room else {}


def room_snapshot(room_id):
    return {"roomId": room_id, "players": get_room_players(room_id), "state": get_room_state(room_id)}


def with_timestamp(data):
    if not isinstance(data, dict):
        return data
    return {**data, "timestamp": server_time()}


async def send_to_player(sid, event, data):
    await sio.emit(event, with_timestamp(data), to=sid)


async def broadcast_room(room_id, event, data, skip_sid=None):
    await sio.emit(event, with_timestamp(data), room=room_id, skip_sid=skip_sid)


async def send_error(sid, code, message):
    await send_to_player(sid, "error", {"code": code, "message": message})


def register_player(sid, username):
    players[sid] = {"username": username, "room": None, "connected": True, "last_seen": server_time()}


def remove_player(sid):
    players.pop(sid, None)


def add_player_to_room(sid, room_id):
    create_room(room_id)["players"].add(sid)
    players[sid]["room"] = room_id


def remove_player_from_room(sid):
    player = players.get(sid)
    if not player or not player["room"]:
        return None
    room_id = player["room"]
    room = rooms.get(room_id)
    if room:
        room["players"].discard(sid)
    player["room"] = None
    delete_room(room_id)
    return room_id


def player_room(sid):
    player = players.get(sid)
    return player and player["room"]


# ---------- Socket.IO lifecycle ----------

@sio.event
async def connect(sid, environ):
    print(f"Connected: {sid}")


@sio.event
async def join_room(sid, data):
    data = data if isinstance(data, dict) else {}
    username = str(data.get("username", "")).strip()
    room_id = str(data.get("roomId", "")).strip()
    if not username:
        await send_error(sid, "MISSING_USERNAME", "Provide a username.")
        return
    if not room_id:
        await send_error(sid, "MISSING_ROOM_ID", "Provide a room ID.")
        return
    if player_room(sid):
        await leave_room(sid)
    register_player(sid, username)
    add_player_to_room(sid, room_id)
    await sio.enter_room(sid, room_id)
    await send_to_player(sid, "room_joined", {"roomId": room_id, "username": username})
    await send_to_player(sid, "state_snapshot", room_snapshot(room_id))
    presence = {"username": username, "connected": True}
    await broadcast_room(room_id, "player_joined", presence, skip_sid=sid)
    await broadcast_room(room_id, "player_connected", presence, skip_sid=sid)


@sio.event
async def leave_room(sid):
    player = players.get(sid)
    if not player or not player["room"]:
        await send_error(sid, "NOT_IN_ROOM", "Join a room first.")
        return
    username, room_id = player["username"], remove_player_from_room(sid)
    await sio.leave_room(sid, room_id)
    await send_to_player(sid, "room_left", {"roomId": room_id})
    await broadcast_room(room_id, "player_left", {"username": username})


@sio.event
async def get_players(sid):
    room_id = player_room(sid)
    if not room_id:
        await send_error(sid, "NOT_IN_ROOM", "Join a room first.")
        return
    await send_to_player(sid, "room_players", {"roomId": room_id, "players": get_room_players(room_id)})


@sio.event
async def get_state(sid):
    room_id = player_room(sid)
    if not room_id:
        await send_error(sid, "NOT_IN_ROOM", "Join a room first.")
        return
    await send_to_player(sid, "state_snapshot", room_snapshot(room_id))


@sio.on("server_time")
async def get_server_time(sid):
    await send_to_player(sid, "server_time", {"time": server_time()})


@sio.event
async def broadcast(sid, data):
    room_id = player_room(sid)
    if not room_id:
        await send_error(sid, "NOT_IN_ROOM", "Join a room first.")
        return
    data = data if isinstance(data, dict) else {}
    event = data.get("event")
    if not isinstance(event, str) or not event.strip():
        await send_error(sid, "INVALID_EVENT", "Provide a broadcast event name.")
        return
    await broadcast_room(room_id, event, {"username": players[sid]["username"], "data": data.get("data", {})})


@sio.event
async def private_message(sid, data):
    room_id = player_room(sid)
    if not room_id:
        await send_error(sid, "NOT_IN_ROOM", "Join a room first.")
        return
    data = data if isinstance(data, dict) else {}
    username = str(data.get("username", "")).strip()
    text = data.get("text")
    if not username or not isinstance(text, str) or not text.strip():
        await send_error(sid, "INVALID_PRIVATE_MESSAGE", "Provide a recipient username and text.")
        return
    recipient_sid = next(
        (other_sid for other_sid in rooms[room_id]["players"]
         if players.get(other_sid, {}).get("username") == username and players[other_sid]["connected"]),
        None,
    )
    if recipient_sid is None:
        await send_error(sid, "PLAYER_NOT_FOUND", "Recipient is not connected in this room.")
        return
    await send_to_player(recipient_sid, "private_message", {"username": players[sid]["username"], "text": text})


@sio.event
async def update_state(sid, data):
    room_id = player_room(sid)
    if not room_id:
        await send_error(sid, "NOT_IN_ROOM", "Join a room first.")
        return
    if not isinstance(data, dict):
        await send_error(sid, "INVALID_STATE", "State update must be an object.")
        return
    rooms[room_id]["state"].update(data)
    await broadcast_room(room_id, "state_updated", {"username": players[sid]["username"], "state": get_room_state(room_id)})


@sio.event
async def disconnect(sid):
    player = players.get(sid)
    if player and player["room"]:
        username, room_id = player["username"], player["room"]
        player["connected"] = False
        player["last_seen"] = server_time()
        remove_player_from_room(sid)
        await broadcast_room(room_id, "player_disconnected", {"username": username, "connected": False})
        await broadcast_room(room_id, "player_left", {"username": username})
    remove_player(sid)
    print(f"Disconnected: {sid}")


if __name__ == "__main__":
    uvicorn.run(socket_app, host="0.0.0.0", port=8000)
