# Multiplayer room server

A small in-memory room server using FastAPI and Socket.IO. Players can join or leave rooms, list room members, and send messages to everyone in their room. Restarting the server clears all rooms.

## Run

```bash
pip install fastapi uvicorn python-socketio
python app.py
```

Open `http://localhost:8000`.

## Client events

```js
const socket = io("http://localhost:8000");

socket.emit("join_room", { username: "Alice", roomId: "room1" });
socket.emit("get_players");
socket.emit("send_message", { text: "Hello" });
socket.emit("leave_room");
```

The server sends `room_joined`, `room_left`, `player_joined`, `player_left`, `room_players`, and `message` events. Errors are sent as `{ message }` on the `error` event.

Rooms are created when the first player joins and deleted when the last player leaves. The server assigns each connection its room membership; clients should not send or trust Socket.IO session IDs.
