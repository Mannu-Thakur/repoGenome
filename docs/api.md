# API Documentation

## `POST /repositories/{id}/query`
Executes an AI query on a specific repository.
**Body:**
```json
{
  "query": "What is the impact of changing OrderService?"
}
```

## `POST /repositories/{id}/chat/sessions`
Creates a chat session for continuous interaction.

## `POST /chat/sessions/{id}/messages`
Sends a message within an existing chat session.
