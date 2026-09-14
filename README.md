# Simple realtime multiplayer server

Tiny FastAPI + Socket.IO server for realtime apps.

It gives you:

- Users with usernames
- Rooms
- Join / leave
- Broadcast messages
- Shared state
- Automatic cleanup

## Get Started

Install:

```bash
pip install fastapi uvicorn python-socketio
```

Run:

```bash
python app.py
```

Open:

```text
http://localhost:8000
```

## Backend

Server keeps players and rooms in memory:

```python
# Send something to one player
await send_to_player(sid, "hello", {"text": "Hi"})

# Send something to everyone in room
await broadcast_room("room1", "message", {"text": "Hello!"})

# Change shared room state
rooms["room1"]["state"]["score"] = 10
```

## Frontend

Connect and use server with a few lines:

```html
<script src="https://cdn.socket.io/4.8.1/socket.io.min.js"></script>

<script>
  const socket = io();

  // Join room
  socket.emit("join_room", {
    username: "Alice",
    roomId: "room1",
  });

  // Send message to room
  socket.emit("broadcast", {
    event: "message",
    data: { text: "Hello!" },
  });

  // Receive messages
  socket.on("message", (data) => {
    console.log(data.username, data.data.text);
  });

  // Update shared state
  socket.emit("update_state", {
    score: 10,
  });

  // Leave room
  socket.emit("leave_room");
</script>
```

## Flow

```text
connect → join_room → do stuff → leave_room → disconnect
```

Server handles rooms, players, broadcasting, state, and cleanup.

Build chat, games, collaboration tools, lobbies, or anything realtime on top.
