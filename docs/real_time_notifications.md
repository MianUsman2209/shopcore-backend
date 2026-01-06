# Real‑Time Notifications

## Overview
The **Scalable E-Commerce Platform** ships a built‑in real‑time notification system powered by **FastAPI WebSockets**.  When the backend creates a notification (e.g. order status change, payment confirmation, admin message) it:
1. Persists the notification in the database.
2. Pushes a JSON payload to the connected client via a WebSocket.

The client can listen for these events instantly – no polling required.

---

## Backend API
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET`  | `/api/v1/notifications/history` | Returns the full notification history for the authenticated user (sorted newest first). |
| `PATCH`| `/api/v1/notifications/{notification_id}/read` | Marks a single notification as read. |
| `WS`   | `/api/v1/notifications/ws/{user_id}` | WebSocket endpoint for real‑time pushes. |
| `POST` | `/api/v1/notifications/sms` | Send a standalone SMS (uses `NotificationService`). |
| `POST` | `/api/v1/notifications/email` | Send a standalone email (uses `NotificationService`). |

### WebSocket payload
```json
{
  "id": "<notification‑uuid>",
  "title": "Order shipped",
  "message": "Your order #123 is on the way",
  "type": "info",
  "created_at": "2026-01-05T12:34:56.789Z"
}
```
The payload mirrors the `Notification` model fields.

---

## How to Test / View Notifications
### 1️⃣ Using the HTTP API
```bash
# Get history (requires JWT auth)
curl -X GET "http://localhost:8001/api/v1/notifications/history" \
  -H "accept: application/json" \
  -H "Authorization: Bearer <your‑jwt>"
```
You will receive a JSON array of `NotificationInDB` objects.

### 2️⃣ Using the WebSocket (real‑time)
You can test the WS endpoint with **wscat**, a browser console, or any WS client.
#### Example with `wscat`
```bash
npm install -g wscat
wscat -c "ws://localhost:8001/api/v1/notifications/ws/<user_id>"
```
After connecting, keep the socket open.  When the backend calls
```python
await manager.send_personal_message(payload, user_id)
```
you will instantly see the JSON payload printed in the terminal.

#### Example in a browser (plain JavaScript)
```html
<script>
  const userId = "12"; // the logged‑in user's id
  const ws = new WebSocket(`ws://localhost:8001/api/v1/notifications/ws/${userId}`);
  ws.onopen = () => console.log('WebSocket connected');
  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    console.log('🔔 New notification:', data);
    // TODO: update UI – e.g. push to a toast list or badge counter
  };
  ws.onclose = () => console.log('WebSocket closed');
</script>
```
Add the snippet to any page that should receive live updates (dashboard, header bar, etc.).

---

## Sending a Notification from the Backend
Whenever you need to notify a user, use the service:
```python
from src.api.services.notification_service import NotificationService

service = NotificationService(db=session)  # pass a SQLAlchemy Session
await service.notify_user(
    user_id="12",
    title="Payment received",
    message="Your payment of $99.99 was successful.",
    notification_type="success"
)
```
The call will:
1. Insert a `Notification` row.
2. Push the payload to the user's WebSocket (if they are connected).
3. Return the DB object for further processing if needed.

---

## Common Gotchas
- **WebSocket connection must be kept alive** – the server only sends data when the client is connected.  If you see no notifications, verify the WS URL and that the `user_id` matches the logged‑in user.
- **CORS** – the FastAPI app allows all origins (`allow_origins=['*']`).  Adjust this in `src/api/server.py` for production.
- **Authentication** – the WS endpoint does **not** currently verify JWT tokens (it trusts the `user_id` path param).  For a production‑grade setup, wrap the endpoint with a dependency that extracts the user from a token and validates the path.

---

## Next Steps (optional)
- Add a **notification badge** component in the frontend that increments on each WS message and resets when the user opens the notification drawer.
- Persist unread count in the DB (`is_read` flag) and expose an endpoint like `/unread-count`.
- Secure the WS endpoint with token‑based auth.

---

*All code related to real‑time notifications lives in:* 
- `src/api/services/notification_service.py`
- `src/api/utils/websocket_manager.py`
- `src/api/routes/notification/notification.py`

Feel free to reach out if you need a concrete frontend component or further backend tweaks! 🎉
