import requests
import sys

BASE_URL = "http://localhost:8001/api/v1"

def test_admin_restriction():
    print("Testing Admin-Only Product Creation...")
    
    # 1. Try to create a product as a regular user (assuming we have one or can signup)
    # For now, let's assume we need to login/signup. 
    # Since I don't have existing user credentials handy, I'll try to find or create one.
    
    # Let's try to signup a regular user
    user_data = {
        "email": "testuser_regular@example.com",
        "password": "Password123!",
        "full_name": "Regular User"
    }
    signup_resp = requests.post(f"{BASE_URL}/users/signup", json=user_data)
    # 400 or 500 might happen if user exists, depending on error handling
    if signup_resp.status_code not in [201, 400, 500]: 
        print(f"Signup unexpected status: {signup_resp.status_code} - {signup_resp.text}")

    # Login to get token
    login_resp = requests.post(f"{BASE_URL}/users/login", data={"username": user_data["email"], "password": user_data["password"]})
    if login_resp.status_code != 200:
        print(f"Login failed: {login_resp.status_code} - {login_resp.text}")
        return
    
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Attempt to create product as regular user
    product_data = {
        "name": "Test Product",
        "price": 99.99,
        "stock": 10,
        "category": "Electronics",
        "description": "A test product"
    }
    
    # Using multipart/form-data as per route definition (Form fields)
    files = {"image": None}
    data = {
        "name": product_data["name"],
        "price": str(product_data["price"]),
        "stock": str(product_data["stock"]),
        "category": product_data["category"],
        "description": product_data["description"]
    }
    
    create_resp = requests.post(f"{BASE_URL}/products/", headers=headers, data=data)
    
    if create_resp.status_code == 403:
        print("SUCCESS: Regular user received 403 Forbidden as expected.")
    else:
        print(f"FAILURE: Regular user received {create_resp.status_code} instead of 403.")
        print(create_resp.text)

if __name__ == "__main__":
    test_admin_restriction()
