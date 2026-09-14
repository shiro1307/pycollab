# Realtime Multiplayer Server

Small FastAPI + Socket.IO server for generic realtime apps.

## Run

```bash
pip install fastapi uvicorn python-socketio
python app.py
```

Server runs on `http://localhost:8000`.

## Client API

Client emits:

| Event | Purpose |
|---|---|
| `join_room` | Join room with username |
| `leave_room` | Leave current room |
| `broadcast` | Send event to everyone in room |
| `update_state` | Update shared room state |
| disconnect | Leave server / cleanup |

Example:

```js
socket.emit("join_room", {
  roomId: "room1",
  username: "alice"
});

socket.emit("broadcast", {
  event: "message",
  data: { text: "hello" }
});

socket.emit("update_state", {
  position: { x: 10, y: 20 }
});

socket.emit("leave_room");
```

## Server Events

Server sends:

```text
room_joined
player_joined
player_left
room_left
message
state_updated
error
```

Server tracks players and rooms in memory. No auth, database, or game-specific logic.
