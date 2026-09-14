import socketio
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import uvicorn

app = FastAPI()
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
)
socket_app = socketio.ASGIApp(sio, app)

# sid -> {"username": str, "room": str | None}
players = {}

# room_id -> {"players": set[sid], "state": dict}
rooms = {}


@app.get("/", response_class=HTMLResponse)
async def index():
    with open("index.html", "r") as f:
        return f.read()


# ---------- Internal server functions ----------

async def send_to_player(sid, event, data):
    await sio.emit(event, data, to=sid)


async def broadcast_room(room_id, event, data, skip_sid=None):
    await sio.emit(event, data, room=room_id, skip_sid=skip_sid)


def register_player(sid, username):
    players[sid] = {
        "username": username,
        "room": None,
    }


def remove_player(sid):
    players.pop(sid, None)


def add_player_to_room(sid, room_id):
    rooms.setdefault(
        room_id,
        {
            "players": set(),
            "state": {},
        },
    )

    rooms[room_id]["players"].add(sid)
    players[sid]["room"] = room_id


def remove_player_from_room(sid):
    player = players.get(sid)

    if not player or not player["room"]:
        return None

    room_id = player["room"]
    room = rooms.get(room_id)

    if room:
        room["players"].discard(sid)

        if not room["players"]:
            rooms.pop(room_id, None)

    player["room"] = None

    return room_id


# ---------- Socket.IO lifecycle ----------

@sio.event
async def connect(sid, environ):
    print(f"Connected: {sid}")


@sio.event
async def join_room(sid, data):
    username = data.get("username", "Player")
    room_id = data.get("roomId", "world1")

    # Rejoin/move cleanly if already in a room.
    if sid in players and players[sid]["room"]:
        await leave_room(sid)

    register_player(sid, username)
    add_player_to_room(sid, room_id)

    await sio.enter_room(sid, room_id)

    await send_to_player(
        sid,
        "room_joined",
        {
            "roomId": room_id,
            "username": username,
        },
    )

    await broadcast_room(
        room_id,
        "player_joined",
        {
            "username": username,
        },
        skip_sid=sid,
    )


@sio.event
async def leave_room(sid):
    player = players.get(sid)

    if not player or not player["room"]:
        return

    username = player["username"]
    room_id = remove_player_from_room(sid)

    await sio.leave_room(sid, room_id)

    await send_to_player(
        sid,
        "room_left",
        {
            "roomId": room_id,
        },
    )

    await broadcast_room(
        room_id,
        "player_left",
        {
            "username": username,
        },
    )


@sio.event
async def broadcast(sid, data):
    player = players.get(sid)

    if not player or not player["room"]:
        return

    event = data.get("event", "message")
    payload = data.get("data", {})

    await broadcast_room(
        player["room"],
        event,
        {
            "username": player["username"],
            "data": payload,
        },
    )


@sio.event
async def update_state(sid, data):
    player = players.get(sid)

    if not player or not player["room"]:
        return

    room_id = player["room"]

    rooms[room_id]["state"].update(data)

    await broadcast_room(
        room_id,
        "state_updated",
        {
            "username": player["username"],
            "state": rooms[room_id]["state"],
        },
    )


@sio.event
async def disconnect(sid):
    if sid in players and players[sid]["room"]:
        await leave_room(sid)

    remove_player(sid)

    print(f"Disconnected: {sid}")


if __name__ == "__main__":
    uvicorn.run(
    socket_app,
    host="0.0.0.0",
    port=8000,
    )