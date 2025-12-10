class Message {
  role string
  content string
}

// Sonnet functions
function ChatSonnetWithCaching(system_prompt: string, messages: Message[]) -> string {
  client ClaudeSonnetWithCaching
  prompt #"
    {{ _.role('system', cache_control={"type": "ephemeral"}) }}
    {{ system_prompt }}

    {% for msg in messages %}
    {{ _.role(msg.role) }}
    {{ msg.content }}
    {% endfor %}
  "#
}

function ChatSonnetNoCaching(system_prompt: string, messages: Message[]) -> string {
  client ClaudeSonnetNoCaching
  prompt #"
    {{ _.role('system') }}
    {{ system_prompt }}

    {% for msg in messages %}
    {{ _.role(msg.role) }}
    {{ msg.content }}
    {% endfor %}
  "#
}

// Haiku functions
function ChatHaikuWithCaching(system_prompt: string, messages: Message[]) -> string {
  client ClaudeHaikuWithCaching
  prompt #"
    {{ _.role('system', cache_control={"type": "ephemeral"}) }}
    {{ system_prompt }}

    {% for msg in messages %}
    {{ _.role(msg.role) }}
    {{ msg.content }}
    {% endfor %}
  "#
}

function ChatHaikuNoCaching(system_prompt: string, messages: Message[]) -> string {
  client ClaudeHaikuNoCaching
  prompt #"
    {{ _.role('system') }}
    {{ system_prompt }}

    {% for msg in messages %}
    {{ _.role(msg.role) }}
    {{ msg.content }}
    {% endfor %}
  "#
}
