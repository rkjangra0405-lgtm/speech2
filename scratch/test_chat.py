import urllib.request
import json

url = "http://localhost:8000/api/chat"
payload = {"message": "Show pending complaints, complaints from Ambala"}
data = json.dumps(payload).encode('utf-8')

req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})

try:
    with urllib.request.urlopen(req) as response:
        resp_data = json.loads(response.read().decode('utf-8'))
        print("Bot Reply:")
        print(resp_data.get("bot_reply"))
        print("\nGenerated SQL:")
        print(resp_data.get("generated_sql"))
        print("\nFirst result:")
        if resp_data.get("table_data"):
            print(resp_data["table_data"][0])
except Exception as e:
    print("Error:", e)
