import requests
import sys

URL = "http://localhost:8000/api/v1/whatsapp/webhook"
PHONE = "whatsapp:+1234567890"

def simulate():
    print("📱 *WhatsApp Ordering Simulator*")
    print("Type 'hi' to start. Type 'exit' to quit.\n")
    
    while True:
        try:
            user_msg = input("You: ")
            if user_msg.lower() == 'exit':
                break
            
            payload = {
                "From": PHONE,
                "Body": user_msg
            }
            
            response = requests.post(URL, data=payload)
            
            if response.status_code == 200:
                # Extract message from TwiML XML response
                content = response.text
                if "<Message>" in content:
                    msg = content.split("<Message>")[1].split("</Message>")[0]
                    # Simple decode for common XML entities
                    msg = msg.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#39;", "'").replace("&quot;", '"')
                    print(f"\nBot: {msg}\n")
                else:
                    print(f"\nBot: (No message in response)\n")
            else:
                print(f"\nError: {response.status_code} - {response.text}\n")
                
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"\nError: {str(e)}\n")

if __name__ == "__main__":
    simulate()
