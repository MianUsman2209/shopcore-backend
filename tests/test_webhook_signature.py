import stripe
import time
import os
from src.api.utils.config import settings

def test_webhook_construction():
    print("Testing Webhook Construction...")
    
    # 1. Check if secret is loaded
    secret = settings.STRIPE_WEBHOOK_SECRET
    print(f"Loaded Secret: {secret[:5]}...{secret[-5:]} (len={len(secret)})")
    
    if not secret:
        print("ERROR: STRIPE_WEBHOOK_SECRET is empty!")
        return

    # 2. Simulate a payload
    payload = b'{"id": "evt_test_webhook", "object": "event"}'
    
    import hmac
    import hashlib
    
    timestamp = int(time.time())
    signed_payload = f"{timestamp}.".encode('utf-8') + payload
    
    # Compute HMAC
    mac = hmac.new(
        secret.encode('utf-8'),
        msg=signed_payload,
        digestmod=hashlib.sha256
    )
    sig_hex = mac.hexdigest()
    
    # Construct header
    signature = f"t={timestamp},v1={sig_hex}"
    
    print(f"Generated Signature: {signature}")

    # 4. Try to construct the event using stripe library
    try:
        event = stripe.Webhook.construct_event(
            payload,
            signature,
            secret
        )
        print("SUCCESS: Event constructed successfully.")
        print(f"Event ID: {event.id}")
    except ValueError as e:
        print(f"ValueError: {e}")
    except stripe.error.SignatureVerificationError as e:
        print(f"SignatureVerificationError: {e}")
    except Exception as e:
        print(f"Unexpected Error: {e}")

if __name__ == "__main__":
    test_webhook_construction()
