import requests
import time
import uuid
import sys
import os

# Add the project root to sys.path
sys.path.append(os.getcwd())

BASE_URL = "http://localhost:8000/api/v1"

def test_full_notification_flow():
    print("Starting Notification Flow Test...")
    
    # 1. Signup a unique test user
    random_id = str(uuid.uuid4())[:8]
    user_data = {
        "email": f"test_{random_id}@example.com",
        "password": "Password123!",
        "full_name": "Test User"
    }
    print(f"Signing up: {user_data['email']}...")
    signup_resp = requests.post(f"{BASE_URL}/users/signup", json=user_data, timeout=60)
    print(f"Signup: {signup_resp.status_code}")
    if signup_resp.status_code not in [200, 201]:
        print(f"Signup failed: {signup_resp.text}")
        return

    # For testing, we manually verify the user and set as ADMIN
    from src.api.db.database import SessionLocal
    from src.api.models.user.user import User
    db = SessionLocal()
    user = db.query(User).filter(User.email == user_data["email"]).first()
    if user:
        user.is_verified = True
        user.role = "admin"
        db.commit()
        print(f"User {user.id} verified and set as ADMIN.")
    db.close()
    
    # 2. Login
    print("Logging in...")
    login_resp = requests.post(f"{BASE_URL}/users/login", data={"username": user_data["email"], "password": user_data["password"]}, timeout=30)
    if login_resp.status_code != 200:
        print(f"Login failed: {login_resp.text}")
        return
    
    token = login_resp.json()["access_token"]
    user_id = login_resp.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"Logged in! User ID: {user_id}")

    # 3. Check history (should have "Welcome" and "Login" notifications)
    print("Waiting for notifications to be processed...")
    time.sleep(5)
    history_resp = requests.get(f"{BASE_URL}/notifications/history", headers=headers, timeout=30)
    notifications = history_resp.json()
    print(f"History size after login: {len(notifications)}")
    for n in notifications:
        print(f"- [{n['notification_type']}] {n['title']}: {n['message']}")

    # 4. Trigger an action that should create a notification
    # We'll create a product.
    product_data = {
        "name": f"Test Shoes {random_id}",
        "description": "Premium quality shoes",
        "price": 99.99,
        "stock": 10,
        "category": "Footwear"
    }
    
    print(f"Creating product: {product_data['name']}...")
    create_resp = requests.post(
        f"{BASE_URL}/products/", 
        data=product_data,
        headers=headers,
        timeout=30
    )
    if create_resp.status_code != 201:
        print(f"Product creation failed: {create_resp.text}")
        return
    
    product = create_resp.json()
    print(f"Product created! ID: {product['id']}")

    # 5. Wait a moment for background task to complete
    print("Waiting for product notification...")
    time.sleep(5)

    # 6. Check history again
    history_resp = requests.get(f"{BASE_URL}/notifications/history", headers=headers, timeout=30)
    notifications = history_resp.json()
    print(f"Final History size: {len(notifications)}")
    
    success = False
    for n in notifications:
        print(f"- [{n['notification_type']}] {n['title']}: {n['message']}")
        # 7. Update product
    print(f"Updating product {product['id']}...")
    update_data = {"name": f"Updated {product['name']}", "price": 88.88, "description": "Updated description", "stock": 5, "category": "Footwear"}
    update_resp = requests.put(f"{BASE_URL}/products/{product['id']}", data=update_data, headers=headers, timeout=60)
    print(f"Update: {update_resp.status_code}")
    
    # 8. Delete product
    print(f"Deleting product {product['id']}...")
    delete_resp = requests.delete(f"{BASE_URL}/products/{product['id']}", headers=headers, timeout=60)
    print(f"Delete: {delete_resp.status_code}")

    # 9. Wait for all background tasks
    print("Waiting for all notifications...")
    time.sleep(5)

    # 10. Final check
    history_resp = requests.get(f"{BASE_URL}/notifications/history", headers=headers, timeout=60)
    notifications = history_resp.json()
    print(f"Final History size: {len(notifications)}")
    
    found_types = [n['title'] for n in notifications]
    print(f"Found notification titles: {found_types}")
    
    required = ["Welcome to ShopCore", "Login Detected", "Product Created", "Product Updated", "Product Deleted"]
    all_found = True
    for req in required:
        if not any(req in t for t in found_types):
            print(f"MISSING: {req}")
            all_found = False
    
    if all_found:
        print("\nSUCCESS: All expected notifications found in history!")
    else:
        print("\nFAILURE: Some notifications are missing")

if __name__ == "__main__":
    test_full_notification_flow()
