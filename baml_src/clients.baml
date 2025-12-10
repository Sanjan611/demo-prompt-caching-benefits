// Without caching - Sonnet 4.5
client<llm> ClaudeSonnetNoCaching {
  provider anthropic
  options {
    model "claude-sonnet-4-5-20250929"
    api_key env.ANTHROPIC_API_KEY
    max_tokens 1024
  }
}

// With caching - Sonnet 4.5 (enables cache_control forwarding)
client<llm> ClaudeSonnetWithCaching {
  provider anthropic
  options {
    model "claude-sonnet-4-5-20250929"
    api_key env.ANTHROPIC_API_KEY
    max_tokens 1024
    allowed_role_metadata ["cache_control"]
  }
}

// Without caching - Haiku 4.5
client<llm> ClaudeHaikuNoCaching {
  provider anthropic
  options {
    model "claude-haiku-4-5-20251001"
    api_key env.ANTHROPIC_API_KEY
    max_tokens 1024
  }
}

// With caching - Haiku 4.5 (enables cache_control forwarding)
client<llm> ClaudeHaikuWithCaching {
  provider anthropic
  options {
    model "claude-haiku-4-5-20251001"
    api_key env.ANTHROPIC_API_KEY
    max_tokens 1024
    allowed_role_metadata ["cache_control"]
  }
}
