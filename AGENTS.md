# AGENTS.md

## Realtime Server

This project uses a FastAPI + Socket.IO server for realtime communication.

The server handles:

- Connections
- Users
- Rooms
- Join / leave
- Broadcasting
- Shared room state
- Disconnect cleanup

Do not add authentication, databases, or game-specific logic unless explicitly requested.

## Connecting From a Client

Install Socket.IO on the frontend:

```html
<script src="https://cdn.socket.io/4.8.1/socket.io.min.js"></script>
```
````

Connect to the server:

```js
const socket = io();
```

For a separate frontend:

```js
const socket = io("http://localhost:8000");
```

## Join a Room

```js
socket.emit("join_room", {
  username: "Alice",
  roomId: "room1",
});
```

After joining, the server sends:

```js
socket.on("room_joined", (data) => {
  console.log("Joined:", data.roomId);
});
```

## Send Data

Use `broadcast` to send data to everyone in the current room:

```js
socket.emit("broadcast", {
  event: "message",
  data: {
    text: "Hello!",
  },
});
```

Receive it:

```js
socket.on("message", (data) => {
  console.log(data.username);
  console.log(data.data);
});
```

The `event` field lets applications define their own events:

```js
socket.emit("broadcast", {
  event: "player_moved",
  data: {
    x: 100,
    y: 200,
  },
});
```

Then listen for it:

```js
socket.on("player_moved", (data) => {
  console.log(data.username, data.data);
});
```

## Shared Room State

Update state:

```js
socket.emit("update_state", {
  score: 10,
  round: 2,
});
```

Receive the updated state:

```js
socket.on("state_updated", (data) => {
  console.log(data.state);
});
```

State belongs to the room and is kept in server memory.

## Leave a Room

```js
socket.emit("leave_room");
```

Listen for room events:

```js
socket.on("player_joined", (data) => {
  console.log(data.username, "joined");
});

socket.on("player_left", (data) => {
  console.log(data.username, "left");
});
```

## Server-Side Usage

The main server object is:

```python
sio
```

Useful internal helpers:

```python
# Send to one player
await send_to_player(
    sid,
    "notification",
    {"text": "Hello"}
)

# Send to everyone in a room
await broadcast_room(
    room_id,
    "message",
    {"text": "Hello room"}
)
```

Player data:

```python
players[sid]
```

Looks like:

```python
{
    "username": "Alice",
    "room": "room1"
}
```

Room data:

```python
rooms[room_id]
```

Looks like:

```python
{
    "players": set(),
    "state": {}
}
```

## Important Rules

- Use `join_room` before sending room data.
- Use `broadcast` for custom realtime events.
- Use `update_state` for shared room state.
- Keep game/chat logic outside the server primitives when possible.
- Do not access another player's `sid` from the frontend.
- `sid` is server-side connection identity.
- State is in memory and disappears when the server restarts.
- There is currently no authentication.
- Do not invent new Socket.IO event names when an existing primitive already fits.

## Typical Client Flow

```js
const socket = io();

socket.emit("join_room", {
  username: "Alice",
  roomId: "room1",
});

socket.emit("broadcast", {
  event: "player_action",
  data: {
    action: "jump",
  },
});

socket.on("player_action", (data) => {
  // Handle another player's action
});

socket.emit("leave_room");
```

Build application-specific features on top of these primitives rather than modifying the core server unnecessarily.d
```
