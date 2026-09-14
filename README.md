# Realtime multiplayer server

Tiny FastAPI + Socket.IO realtime layer. State stays in memory. Server restart clears it.

## Run

```bash
pip install fastapi uvicorn python-socketio
python app.py
```

Open `http://localhost:8000`.

## Server helpers

```python
create_room("room1")              # optional; joins also create rooms
delete_room("room1")              # only deletes empty room

get_room_players("room1")         # [{"username": "Alice", "connected": True}]
get_room_state("room1")           # copy of shared state
server_time()                      # Unix seconds

await send_to_player(sid, "notification", {"text": "Hi"})
await broadcast_room("room1", "message", {"text": "Hello"})
```

`players[sid]` has `username`, `room`, `connected`, `last_seen`. `rooms[room_id]` has `players` and `state`.

All server event payload objects include server-authoritative `timestamp`.

## Client API

```js
const socket = io("http://localhost:8000");

socket.emit("join_room", { username: "Alice", roomId: "room1" });
socket.emit("broadcast", { event: "message", data: { text: "Hello" } });
socket.emit("update_state", { score: 42, round: 3 });
socket.emit("get_players");
socket.emit("get_state");
socket.emit("server_time");
socket.emit("private_message", { username: "Bob", text: "Hey" });
socket.emit("leave_room");
```

Events received:

- `room_joined`, `room_left`, `player_joined`, `player_left`
- `player_connected`, `player_disconnected`
- `room_players`: `{ roomId, players, timestamp }`
- `state_snapshot`: `{ roomId, players, state, timestamp }`; sent after join and `get_state`
- `state_updated`: full current room state
- `private_message`: `{ username, text, timestamp }`; recipient only, resolved by username inside sender room
- `server_time`: `{ time, timestamp }`
- `error`: `{ code, message, timestamp }`

Snapshots are source of truth for late joins and reconnects. Broadcast events are incremental updates.

## Errors

Server sends structured errors for missing username/room ID, actions outside room, bad broadcast/state input, and missing private-message recipient. Never send or trust Socket.IO `sid` from client.

## Flow

```text
connect -> join_room -> state_snapshot -> realtime events -> leave_room -> disconnect
```
