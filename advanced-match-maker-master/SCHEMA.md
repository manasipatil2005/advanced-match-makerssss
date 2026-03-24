# Memory and Thread Schema

## Thread map
`data/thread_map.json`

```json
{
  "user_123": {
    "finance": "thread_abcd123456",
    "personality": "thread_efgh987654"
  }
}
```

## User profile (domain-scoped memories)
`data/users/<user_id>.json`

```json
{
  "user_id": "user_123",
  "created_at": "2025-02-20T10:15:00+00:00",
  "memories": {
    "finance": {
      "facts": {
        "monthly_income": 85000,
        "debt": "none"
      },
      "last_updated": "2025-02-20T10:15:00+00:00"
    },
    "personality": {
      "facts": {
        "introversion": "moderate",
        "communication_style": "direct"
      },
      "last_updated": "2025-02-20T11:05:00+00:00"
    }
  }
}
```

## Thread log (domain-specific)
`data/threads/<thread_id>.json`

```json
{
  "thread_id": "thread_abcd123456",
  "user_id": "user_123",
  "domain": "finance",
  "created_at": "2025-02-20T10:20:00+00:00",
  "messages": [
    {
      "role": "user",
      "content": "I save about 20% of my income.",
      "created_at": "2025-02-20T10:21:00+00:00"
    },
    {
      "role": "assistant",
      "content": "Thanks. Any outstanding loans?",
      "created_at": "2025-02-20T10:21:20+00:00"
    }
  ]
}
```

## Thread memory
`data/memory/threads/<thread_id>.json`

```json
{
  "domain": "finance",
  "facts": {
    "savings_rate": "20%",
    "debt": "none"
  },
  "last_updated": "2025-02-20T10:21:20+00:00"
}
```

## Injection rule
- If the active domain has `memories[domain]` in the user profile, include it.
- Thread memory is always included for the active domain.
- Other domains are ignored unless explicitly switched.
