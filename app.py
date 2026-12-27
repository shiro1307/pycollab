import socketio
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI()
sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")
socket_app = socketio.ASGIApp(sio, app)

# room_id -> sid -> username
rooms = {}
# sid -> {"username": str, "roomId": str}
players = {}


@app.get("/", response_class=HTMLResponse)
async def index():
    with open("index.html", "r", encoding="utf-8") as file:
        return file.read()


def room_members(room_id):
    return list(rooms.get(room_id, {}).values())


def remove_player(sid):
    player = players.pop(sid, None)
    if player is None:
        return None

    room_id = player["roomId"]
    username = player["username"]
    rooms[room_id].pop(sid, None)
    if not rooms[room_id]:
        del rooms[room_id]
    return room_id, username


async def report_error(sid, message):
    await sio.emit("error", {"message": message}, to=sid)


@sio.event
async def join_room(sid, data):
    if not isinstance(data, dict):
        await report_error(sid, "Provide a username and room ID.")
        return

    username = data.get("username")
    room_id = data.get("roomId")
    if not isinstance(username, str) or not username.strip():
        await report_error(sid, "Provide a username.")
        return
    if not isinstance(room_id, str) or not room_id.strip():
        await report_error(sid, "Provide a room ID.")
        return

    username = username.strip()
    room_id = room_id.strip()
    previous_room = remove_player(sid)
    if previous_room:
        old_room, old_username = previous_room
        await sio.leave_room(sid, old_room)
        await sio.emit("player_left", {"username": old_username}, room=old_room)

    rooms.setdefault(room_id, {})[sid] = username
    players[sid] = {"username": username, "roomId": room_id}
    await sio.enter_room(sid, room_id)
    await sio.emit("room_joined", {"roomId": room_id, "username": username}, to=sid)
    await sio.emit("player_joined", {"username": username}, room=room_id, skip_sid=sid)


@sio.event
async def leave_room(sid):
    player = players.get(sid)
    if player is None:
        await report_error(sid, "Join a room first.")
        return

    room_id, username = remove_player(sid)
    await sio.leave_room(sid, room_id)
    await sio.emit("room_left", {"roomId": room_id}, to=sid)
    await sio.emit("player_left", {"username": username}, room=room_id)


@sio.event
async def get_players(sid):
    player = players.get(sid)
    if player is None:
        await report_error(sid, "Join a room first.")
        return

    room_id = player["roomId"]
    await sio.emit(
        "room_players",
        {"roomId": room_id, "players": room_members(room_id)},
        to=sid,
    )


@sio.event
async def send_message(sid, data):
    player = players.get(sid)
    if player is None:
        await report_error(sid, "Join a room first.")
        return
    if not isinstance(data, dict):
        await report_error(sid, "Provide a message.")
        return

    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        await report_error(sid, "Provide a message.")
        return

    await sio.emit(
        "message",
        {"username": player["username"], "text": text.strip()},
        room=player["roomId"],
    )


@sio.event
async def disconnect(sid):
    player = remove_player(sid)
    if player:
        room_id, username = player
        await sio.emit("player_left", {"username": username}, room=room_id)


if __name__ == "__main__":
    uvicorn.run(socket_app, host="0.0.0.0", port=8000)
