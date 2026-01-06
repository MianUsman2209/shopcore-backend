# Frontend Integration: Real-Time Notifications

To integrate real-time notifications into your React application, you can use the following custom hook and component examples.

## 1. Custom Notification Hook (`useNotifications.js`)

This hook manages the WebSocket connection, tracks the unread count, and provides methods to fetch history and mark notifications as read.

```javascript
import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const BASE_URL = 'http://localhost:8001/api/v1';
const WS_URL = 'ws://localhost:8001/api/v1/notifications/ws';

export const useNotifications = (userId, token) => {
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [isConnected, setIsConnected] = useState(false);

  // Fetch initial history and count
  const fetchData = useCallback(async () => {
    try {
      const config = { headers: { Authorization: `Bearer ${token}` } };
      const [historyRes, countRes] = await Promise.all([
        axios.get(`${BASE_URL}/notifications/history`, config),
        axios.get(`${BASE_URL}/notifications/unread-count`, config)
      ]);
      setNotifications(historyRes.data);
      setUnreadCount(countRes.data.unread_count);
    } catch (err) {
      console.error('Failed to fetch notifications', err);
    }
  }, [token]);

  useEffect(() => {
    if (!userId || !token) return;

    fetchData();

    // Connect WebSocket
    const socket = new WebSocket(`${WS_URL}/${userId}?token=${token}`);

    socket.onopen = () => {
      console.log('Connected to Notification WebSocket');
      setIsConnected(true);
    };

    socket.onmessage = (event) => {
      const newNotif = JSON.parse(event.data);
      console.log('New notification received:', newNotif);
      
      // Update state
      setNotifications(prev => [newNotif, ...prev]);
      setUnreadCount(prev => prev + 1);
      
      // Optional: Show a browser toast/alert
      if (Notification.permission === 'granted') {
        new Notification(newNotif.title, { body: newNotif.message });
      }
    };

    socket.onclose = () => {
      console.log('Disconnected from Notification WebSocket');
      setIsConnected(false);
    };

    return () => socket.close();
  }, [userId, token, fetchData]);

  const markAsRead = async (notifId) => {
    try {
      await axios.patch(`${BASE_URL}/notifications/${notifId}/read`, {}, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setUnreadCount(prev => Math.max(0, prev - 1));
      setNotifications(prev => prev.map(n => n.id === notifId ? { ...n, is_read: true } : n));
    } catch (err) {
      console.error('Failed to mark notification as read', err);
    }
  };

  const markAllRead = async () => {
    try {
      await axios.patch(`${BASE_URL}/notifications/mark-all-read`, {}, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setUnreadCount(0);
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })));
    } catch (err) {
      console.error('Failed to mark all as read', err);
    }
  };

  return { notifications, unreadCount, isConnected, markAsRead, markAllRead };
};
```

## 2. Usage in a Component (`NotificationBadge.jsx`)

```jsx
import React from 'react';
import { useNotifications } from './hooks/useNotifications';

const NotificationBadge = ({ userId, token }) => {
  const { unreadCount, notifications, markAllRead } = useNotifications(userId, token);

  return (
    <div className="notification-wrapper">
      <div className="badge-container">
        <i className="fas fa-bell"></i>
        {unreadCount > 0 && <span className="badge">{unreadCount}</span>}
      </div>
      
      <div className="notification-dropdown">
        <div className="header">
          <h3>Notifications</h3>
          <button onClick={markAllRead}>Mark all read</button>
        </div>
        <ul>
          {notifications.map(n => (
            <li key={n.id} className={n.is_read ? 'read' : 'unread'}>
              <strong>{n.title}</strong>
              <p>{n.message}</p>
              <span>{new Date(n.created_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export default NotificationBadge;
```

## 3. Recommended CSS

```css
.badge-container {
  position: relative;
  display: inline-block;
}

.badge {
  position: absolute;
  top: -5px;
  right: -5px;
  background: red;
  color: white;
  border-radius: 50%;
  padding: 2px 6px;
  font-size: 10px;
  font-weight: bold;
}

.unread {
  background-color: #f0f7ff;
  border-left: 4px solid #007bff;
}
```

---

### Backend Endpoints used:
- `GET /api/v1/notifications/history` - List all.
- `GET /api/v1/notifications/unread-count` - Returns `{ unread_count: X }`.
- `PATCH /api/v1/notifications/{id}/read` - Mark one.
- `PATCH /api/v1/notifications/mark-all-read` - Mark all.
- `WS /api/v1/notifications/ws/{user_id}?token={JWT}` - Real-time stream.
