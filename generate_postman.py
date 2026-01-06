import json
import requests
import os

def generate_postman_collection(openapi_url, output_file):
    try:
        response = requests.get(openapi_url)
        response.raise_for_status()
        openapi = response.json()
    except Exception as e:
        print(f"Error fetching OpenAPI spec: {e}")
        return

    collection = {
        "info": {
            "_postman_id": "scalable_ecommerce_platform",
            "name": "Scalable E-Commerce Platform",
            "description": "Postman Collection for Scalable E-Commerce Platform APIs",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
        },
        "item": [],
        "event": [
            {
                "listen": "test",
                "script": {
                    "type": "text/javascript",
                    "exec": [
                        ""
                    ]
                }
            }
        ],
        "variable": [
            {
                "key": "baseUrl",
                "value": "http://127.0.0.1:8000",
                "type": "string"
            },
            {
                "key": "authToken",
                "value": "",
                "type": "string"
            }
        ],
        "auth": {
            "type": "bearer",
            "bearer": [
                {
                    "key": "token",
                    "value": "{{authToken}}",
                    "type": "string"
                }
            ]
        }
    }

    folders = {}

    for path, path_item in openapi.get("paths", {}).items():
        for method, operation in path_item.items():
            if method not in ["get", "post", "put", "delete", "patch"]:
                continue

            tags = operation.get("tags", ["General"])
            tag = tags[0]

            if tag not in folders:
                folders[tag] = {
                    "name": tag.capitalize(),
                    "item": []
                }

            # Prepare Request
            request_item = {
                "name": operation.get("summary", path),
                "request": {
                    "method": method.upper(),
                    "header": [],
                    "url": {
                        "raw": "{{baseUrl}}" + path,
                        "host": ["{{baseUrl}}"],
                        "path": path.strip("/").split("/")
                    }
                },
                "response": []
            }

            # Auth Configuration: Inherit from collection
            if not operation.get("security"):
                request_item["request"]["auth"] = {
                    "type": "noauth"
                }

            # Special case for Login: Add test script to auto-set token
            if "login" in path.lower() and method.lower() == "post":
                request_item["event"] = [
                    {
                        "listen": "test",
                        "script": {
                            "exec": [
                                "var jsonData = pm.response.json();",
                                "if (jsonData.access_token) {",
                                "    pm.collectionVariables.set(\"authToken\", jsonData.access_token);",
                                "    console.log(\"Auth token updated successfully!\");",
                                "}"
                            ],
                            "type": "text/javascript"
                        }
                    }
                ]

            # Parameters
            params = operation.get("parameters", [])
            query_params = []
            for p in params:
                if p["in"] == "query":
                    query_params.append({
                        "key": p["name"],
                        "value": "",
                        "description": p.get("description", ""),
                        "disabled": not p.get("required", False)
                    })

            if query_params:
                request_item["request"]["url"]["query"] = query_params

            # Body
            request_body = operation.get("requestBody", {})
            if request_body:
                content = request_body.get("content", {})
                if "application/json" in content:
                    request_item["request"]["body"] = {
                        "mode": "raw",
                        "raw": "{\n  \"example\": \"data\"\n}",
                        "options": {
                            "raw": {
                                "language": "json"
                            }
                        }
                    }
                elif "application/x-www-form-urlencoded" in content:
                    request_item["request"]["body"] = {
                        "mode": "urlencoded",
                        "urlencoded": [
                            {"key": "username", "value": "testuser", "type": "text"},
                            {"key": "password", "value": "password123", "type": "text"}
                        ]
                    }
                elif "multipart/form-data" in content:
                    request_item["request"]["body"] = {
                        "mode": "formdata",
                        "formdata": [
                            {"key": "file", "type": "file", "src": ""}
                        ]
                    }

            folders[tag]["item"].append(request_item)

    # Re-order folders as requested
    order = ["users", "Products", "Cart", "Orders", "Payments", "Notifications"]
    for tag in order:
        if tag in folders:
            collection["item"].append(folders[tag])
            del folders[tag]
    
    # Add remaining folders
    for folder in folders.values():
        collection["item"].append(folder)

    # Save to file
    with open(output_file, "w") as f:
        json.dump(collection, f, indent=4)
    
    print(f"Postman collection saved to {output_file}")

if __name__ == "__main__":
    generate_postman_collection("http://127.0.0.1:8000/openapi.json", "Scalable E-Commerce Platform.postman_collection.json")
