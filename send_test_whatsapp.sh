#!/bin/bash

MESSAGE="${1:-Hello from customer}"
MESSAGE_ID="wamid.TEST-$(date +%s)"

curl -s -X POST \
"https://override-subarctic-paragraph.ngrok-free.dev/api/method/whatsapp_inbox.api.webhook.receive_message" \
-H "Content-Type: application/json" \
-d "{
  \"object\":\"whatsapp_business_account\",
  \"entry\":[{
    \"changes\":[{
      \"value\":{
        \"messages\":[{
          \"from\":\"917869571357\",
          \"id\":\"${MESSAGE_ID}\",
          \"text\":{
            \"body\":\"${MESSAGE}\"
          },
          \"type\":\"text\"
        }]
      }
    }]
  }]
}"

echo
