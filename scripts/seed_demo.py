"""Seed a demo: create a zone, two batches and a scout task via the API.
Requires the backend running on localhost:8000 (simulation mode).
Usage: python scripts/seed_demo.py [--base http://localhost:8000]
"""
import argparse, json, urllib.request

def call(base, method, path, body=None):
    req = urllib.request.Request(base + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    args = ap.parse_args()
    print(call(args.base, "POST", "/api/v1/zones", {"zone_id": "zone-1"}))
    b1 = call(args.base, "POST", "/api/v1/batches", {"crop": "butterhead-lettuce", "zone_id": "zone-1"})
    b2 = call(args.base, "POST", "/api/v1/batches", {"crop": "basil", "zone_id": "zone-1"})
    print("batches:", b1["batch_id"], b2["batch_id"])
    print(call(args.base, "POST", "/api/v1/tasks", {"kind": "scout", "zone_id": "zone-1", "detail": "vision pass"}))
    print(call(args.base, "POST", "/api/v1/simulate/step", {"zone_id": "zone-1", "ticks": 60}))
    print("seeded OK")

if __name__ == "__main__":
    main()
