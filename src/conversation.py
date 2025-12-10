"""
Conversation orchestration for the prompt caching demo.
Runs parallel conversations with and without caching.
"""

from typing import List, Dict, Any, Callable, Optional
from baml_py import Collector, AbortController
import inspect
import html


# Predefined conversation prompts with history/culture theme
USER_PROMPTS = [
    "What do you think was the most transformative period in human history?",
    "How did that era influence the world we live in today?",
    "Tell me about a civilization that was ahead of its time.",
    "What caused their rise and eventual decline?",
    "How did cultural exchange shape the ancient world?",
    "What can we learn from historical mistakes?",
    "Tell me about an unsung hero from history.",
    "How has the concept of society evolved over millennia?",
    "What historical patterns do you see repeating today?",
    "Summarize the key insights from our discussion."
]


def render_chat_bubble_html(role: str, content: str) -> str:
    """Render a message as an HTML chat bubble."""
    # Escape HTML special characters
    escaped_content = html.escape(content).replace('\n', '<br>')
    role_class = "user" if role == "user" else "assistant"
    role_label = "User" if role == "user" else "Assistant"
    return f'''
    <div class="chat-bubble {role_class}">
        <div class="role-label">{role_label}</div>
        <div class="content">{escaped_content}</div>
    </div>
    '''


def render_chat_container_html(messages: List[Dict[str, str]], current_user_prompt: str = None, streaming_response: str = None) -> str:
    """Render a complete chat container with messages as bubbles."""
    html_messages = []
    
    # Add existing messages
    for msg in messages:
        html_messages.append(render_chat_bubble_html(msg["role"], msg["content"]))
    
    # Add current user prompt if provided
    if current_user_prompt:
        html_messages.append(render_chat_bubble_html("user", current_user_prompt))
    
    # Add streaming response if provided
    if streaming_response is not None:
        if streaming_response:
            html_messages.append(render_chat_bubble_html("assistant", streaming_response))
        else:
            # Show waiting message
            html_messages.append(render_chat_bubble_html("assistant", "Waiting for response..."))
    
    messages_html = "".join(html_messages)
    
    return f'''
    <div class="chat-container">
        {messages_html}
    </div>
    '''


def run_conversation_iteration(
    iteration: int,
    system_prompt: str,
    messages: List[Dict[str, str]],
    chat_function_with_caching: Callable,
    chat_function_no_caching: Callable,
    collector_with_caching: Collector,
    collector_no_caching: Collector,
    stream_placeholders: tuple[Any, Any] = None,
    abort_controller_with_caching: Optional[AbortController] = None,
    abort_controller_no_caching: Optional[AbortController] = None
) -> tuple[str, str]:
    """
    Run a single iteration of the conversation with both caching and no-caching variants.
    Supports streaming responses to Streamlit placeholders.

    Args:
        iteration: Current iteration number (0-indexed)
        system_prompt: The system prompt to use
        messages: List of message dicts with 'role' and 'content' keys
        chat_function_with_caching: BAML function for caching variant
        chat_function_no_caching: BAML function for no-caching variant
        collector_with_caching: Collector instance for caching variant
        collector_no_caching: Collector instance for no-caching variant
        stream_placeholders: Optional tuple of (placeholder_with_cache, placeholder_no_cache) for streaming
        abort_controller_with_caching: Optional AbortController for cancelling caching variant
        abort_controller_no_caching: Optional AbortController for cancelling no-caching variant

    Returns:
        Tuple of (response_with_caching, response_no_caching)
    """
    import streamlit as st
    from baml_client.sync_client import b
    
    # Get the user prompt for this iteration
    user_prompt = USER_PROMPTS[iteration] if iteration < len(USER_PROMPTS) else "Thank you for the discussion!"

    # Add user message to conversation history
    current_messages = messages + [{"role": "user", "content": user_prompt}]

    # Convert to BAML Message format
    # Validate and convert message content to string (in case a coroutine was stored)
    from baml_client.types import Message
    
    def ensure_string_content(msg: Dict[str, Any]) -> Dict[str, str]:
        """Ensure message content is a string, not a coroutine."""
        content = msg["content"]
        # If content is a coroutine, it means async function wasn't awaited - this shouldn't happen with sync client
        # But we handle it defensively
        if inspect.iscoroutine(content):
            raise ValueError(f"Message content is a coroutine. This indicates an async function was called without await. Message: {msg}")
        # Ensure content is a string
        if not isinstance(content, str):
            content = str(content)
        return {"role": msg["role"], "content": content}
    
    validated_messages = [ensure_string_content(msg) for msg in current_messages]
    baml_messages = [Message(role=msg["role"], content=msg["content"]) for msg in validated_messages]

    # Use streaming if placeholders are provided
    if stream_placeholders:
        placeholder_with_cache, placeholder_no_cache = stream_placeholders
        
        # Determine which stream functions to use based on model
        # Check the function names to determine model type
        func_name_with = chat_function_with_caching.__name__ if hasattr(chat_function_with_caching, '__name__') else str(chat_function_with_caching)
        func_name_no = chat_function_no_caching.__name__ if hasattr(chat_function_no_caching, '__name__') else str(chat_function_no_caching)
        
        if "Haiku" in func_name_with:
            stream_with_cache = b.stream.ChatHaikuWithCaching
            stream_no_cache = b.stream.ChatHaikuNoCaching
        else:
            stream_with_cache = b.stream.ChatSonnetWithCaching
            stream_no_cache = b.stream.ChatSonnetNoCaching
        
        # Start streaming both responses
        try:
            # Prepare baml_options with collector and abort controller
            baml_options_with_cache = {"collector": collector_with_caching}
            if abort_controller_with_caching:
                baml_options_with_cache["abort_controller"] = abort_controller_with_caching
            
            baml_options_no_cache = {"collector": collector_no_caching}
            if abort_controller_no_caching:
                baml_options_no_cache["abort_controller"] = abort_controller_no_caching
            
            stream_response_with_cache = stream_with_cache(
                system_prompt=system_prompt,
                messages=baml_messages,
                baml_options=baml_options_with_cache
            )
            
            stream_response_no_cache = stream_no_cache(
                system_prompt=system_prompt,
                messages=baml_messages,
                baml_options=baml_options_no_cache
            )
            
            # Stream responses and update UI progressively
            # According to BAML docs: for string return types, streams yield string chunks
            response_with_caching = ""
            response_no_caching = ""
            
            # Get current messages (without the current user prompt, which we'll add separately)
            current_messages_for_display = messages.copy()
            
            # Stream both responses in parallel
            # Use iterators to process both streams concurrently
            iter_with_cache = iter(stream_response_with_cache)
            iter_no_cache = iter(stream_response_no_cache)
            
            done_with_cache = False
            done_no_cache = False
            
            # Process chunks from both streams, updating UI as we go
            # For string return types, BAML streams yield string chunks directly
            while not (done_with_cache and done_no_cache):
                # Check for abort before processing chunks
                if abort_controller_with_caching and abort_controller_with_caching.aborted:
                    done_with_cache = True
                    if not response_with_caching:
                        response_with_caching = "[Generation stopped]"
                
                if abort_controller_no_caching and abort_controller_no_caching.aborted:
                    done_no_cache = True
                    if not response_no_caching:
                        response_no_caching = "[Generation stopped]"
                
                # Process chunk from with_cache stream
                if not done_with_cache:
                    try:
                        chunk = next(iter_with_cache)
                        # For string return types, chunks are strings
                        # Accumulate chunks to build the full response
                        if isinstance(chunk, str) and chunk:
                            response_with_caching += chunk
                            # Update UI with current accumulated response
                            chat_html = render_chat_container_html(
                                current_messages_for_display,
                                current_user_prompt=user_prompt,
                                streaming_response=response_with_caching
                            )
                            placeholder_with_cache.markdown(chat_html, unsafe_allow_html=True)
                    except StopIteration:
                        done_with_cache = True
                        # Get final response to ensure we have the complete text
                        try:
                            final_response = stream_response_with_cache.get_final_response()
                            if final_response and isinstance(final_response, str):
                                response_with_caching = final_response
                        except Exception:
                            # If get_final_response fails, use what we accumulated
                            pass
                        # Final UI update with complete response
                        chat_html = render_chat_container_html(
                            current_messages_for_display,
                            current_user_prompt=user_prompt,
                            streaming_response=response_with_caching
                        )
                        placeholder_with_cache.markdown(chat_html, unsafe_allow_html=True)
                    except Exception as e:
                        # Handle abort errors
                        if abort_controller_with_caching and abort_controller_with_caching.aborted:
                            done_with_cache = True
                            if not response_with_caching:
                                response_with_caching = "[Generation stopped]"
                        else:
                            raise
                
                # Process chunk from no_cache stream
                if not done_no_cache:
                    try:
                        chunk = next(iter_no_cache)
                        # For string return types, chunks are strings
                        # Accumulate chunks to build the full response
                        if isinstance(chunk, str) and chunk:
                            response_no_caching += chunk
                            # Update UI with current accumulated response
                            chat_html = render_chat_container_html(
                                current_messages_for_display,
                                current_user_prompt=user_prompt,
                                streaming_response=response_no_caching
                            )
                            placeholder_no_cache.markdown(chat_html, unsafe_allow_html=True)
                    except StopIteration:
                        done_no_cache = True
                        # Get final response to ensure we have the complete text
                        try:
                            final_response = stream_response_no_cache.get_final_response()
                            if final_response and isinstance(final_response, str):
                                response_no_caching = final_response
                        except Exception:
                            # If get_final_response fails, use what we accumulated
                            pass
                        # Final UI update with complete response
                        chat_html = render_chat_container_html(
                            current_messages_for_display,
                            current_user_prompt=user_prompt,
                            streaming_response=response_no_caching
                        )
                        placeholder_no_cache.markdown(chat_html, unsafe_allow_html=True)
                    except Exception as e:
                        # Handle abort errors
                        if abort_controller_no_caching and abort_controller_no_caching.aborted:
                            done_no_cache = True
                            if not response_no_caching:
                                response_no_caching = "[Generation stopped]"
                        else:
                            raise
                
        except Exception as e:
            # If streaming fails, fall back to non-streaming
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Streaming failed: {e}, falling back to non-streaming")
            response_with_caching = ""
            response_no_caching = ""
    
    # If not streaming or streaming failed, use regular calls
    # Only fall back if placeholders weren't provided, or if streaming completely failed (empty responses)
    if not stream_placeholders:
        # No placeholders provided, use regular non-streaming calls
        baml_options_with_cache = {"collector": collector_with_caching}
        if abort_controller_with_caching:
            baml_options_with_cache["abort_controller"] = abort_controller_with_caching
        
        baml_options_no_cache = {"collector": collector_no_caching}
        if abort_controller_no_caching:
            baml_options_no_cache["abort_controller"] = abort_controller_no_caching
        
        try:
            response_with_caching = chat_function_with_caching(
                system_prompt=system_prompt,
                messages=baml_messages,
                baml_options=baml_options_with_cache
            )
        except Exception as e:
            if abort_controller_with_caching and abort_controller_with_caching.aborted:
                response_with_caching = "[Generation stopped]"
            else:
                raise
        
        try:
            response_no_caching = chat_function_no_caching(
                system_prompt=system_prompt,
                messages=baml_messages,
                baml_options=baml_options_no_cache
            )
        except Exception as e:
            if abort_controller_no_caching and abort_controller_no_caching.aborted:
                response_no_caching = "[Generation stopped]"
            else:
                raise
    elif not response_with_caching or not response_no_caching:
        # Streaming was attempted but failed, fall back to regular calls
        baml_options_with_cache = {"collector": collector_with_caching}
        if abort_controller_with_caching:
            baml_options_with_cache["abort_controller"] = abort_controller_with_caching
        
        baml_options_no_cache = {"collector": collector_no_caching}
        if abort_controller_no_caching:
            baml_options_no_cache["abort_controller"] = abort_controller_no_caching
        
        try:
            response_with_caching = chat_function_with_caching(
                system_prompt=system_prompt,
                messages=baml_messages,
                baml_options=baml_options_with_cache
            )
        except Exception as e:
            if abort_controller_with_caching and abort_controller_with_caching.aborted:
                response_with_caching = "[Generation stopped]"
            else:
                response_with_caching = ""
        
        try:
            response_no_caching = chat_function_no_caching(
                system_prompt=system_prompt,
                messages=baml_messages,
                baml_options=baml_options_no_cache
            )
        except Exception as e:
            if abort_controller_no_caching and abort_controller_no_caching.aborted:
                response_no_caching = "[Generation stopped]"
            else:
                response_no_caching = ""

    return response_with_caching, response_no_caching


def get_current_user_prompt(iteration: int) -> str:
    """
    Get the user prompt for the current iteration.

    Args:
        iteration: Current iteration number (0-indexed)

    Returns:
        User prompt string
    """
    if iteration < len(USER_PROMPTS):
        return USER_PROMPTS[iteration]
    return "Thank you for the discussion!"


def get_total_iterations() -> int:
    """
    Get the total number of conversation iterations.

    Returns:
        Number of iterations
    """
    return len(USER_PROMPTS)
