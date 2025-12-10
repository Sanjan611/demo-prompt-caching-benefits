"""
Main Streamlit application for Claude Prompt Caching Demo.
"""

import streamlit as st
import os
import time
from dotenv import load_dotenv
from baml_py import Collector, AbortController

from src.system_prompt import SYSTEM_PROMPT
from src.conversation import run_conversation_iteration, get_current_user_prompt, get_total_iterations
from src.metrics import collect_metrics, calculate_cost
from src.charts import (
    create_non_cached_input_tokens_chart,
    create_cached_input_tokens_chart,
    create_output_tokens_chart,
    create_latency_comparison_chart,
    create_cumulative_cost_comparison_chart
)

# Import BAML generated client (use sync client for Streamlit)
from baml_client.sync_client import b
from baml_client.types import Message

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Claude Prompt Caching Demo",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .stMetric {
        background-color: rgba(0, 0, 0, 0.03);
        padding: 10px;
        border-radius: 5px;
    }
    .conversation-message {
        padding: 10px;
        margin: 5px 0;
        border-radius: 5px;
        background-color: rgba(0, 0, 0, 0.03);
    }
    /* Chat container with fixed height and scrolling */
    .chat-container {
        max-height: 500px;
        overflow-y: auto;
        overflow-x: hidden;
        padding: 10px;
        border: 1px solid rgba(0, 0, 0, 0.1);
        border-radius: 8px;
        background-color: rgba(0, 0, 0, 0.02);
        margin-bottom: 20px;
    }
    /* Chat bubble styles */
    .chat-bubble {
        margin: 10px 0;
        padding: 12px 16px;
        border-radius: 18px;
        max-width: 85%;
        word-wrap: break-word;
        line-height: 1.4;
    }
    .chat-bubble.user {
        background-color: #1f77b4;
        color: white;
        margin-left: auto;
        margin-right: 0;
        text-align: left;
        border-bottom-right-radius: 4px;
    }
    .chat-bubble.assistant {
        background-color: rgba(0, 0, 0, 0.05);
        color: #262730;
        margin-left: 0;
        margin-right: auto;
        text-align: left;
        border-bottom-left-radius: 4px;
    }
    .chat-bubble .role-label {
        font-size: 0.75em;
        opacity: 0.8;
        margin-bottom: 4px;
        font-weight: 600;
    }
    .chat-bubble .content {
        margin: 0;
    }
    /* Ensure columns have equal width */
    .element-container {
        width: 100%;
    }
    /* Smooth scrolling */
    .chat-container {
        scroll-behavior: smooth;
    }
    /* Custom scrollbar styling */
    .chat-container::-webkit-scrollbar {
        width: 8px;
    }
    .chat-container::-webkit-scrollbar-track {
        background: rgba(0, 0, 0, 0.05);
        border-radius: 4px;
    }
    .chat-container::-webkit-scrollbar-thumb {
        background: rgba(0, 0, 0, 0.2);
        border-radius: 4px;
    }
    .chat-container::-webkit-scrollbar-thumb:hover {
        background: rgba(0, 0, 0, 0.3);
    }
</style>
""", unsafe_allow_html=True)


def initialize_session_state():
    """Initialize Streamlit session state variables."""
    import inspect
    
    if 'initialized' not in st.session_state:
        st.session_state.initialized = True
        st.session_state.current_iteration = 0
        st.session_state.is_running = False
        st.session_state.num_iterations = 10  # Default number of iterations

        # Conversation history
        st.session_state.messages_with_caching = []
        st.session_state.messages_no_caching = []

        # Metrics history
        st.session_state.metrics_with_caching = []
        st.session_state.metrics_no_caching = []

        # Cost tracking
        st.session_state.costs_with_caching = []
        st.session_state.costs_no_caching = []

        # Collectors
        st.session_state.collector_with_caching = Collector()
        st.session_state.collector_no_caching = Collector()
        
        # Abort controllers for stopping LLM generation
        st.session_state.abort_controller_with_caching = None
        st.session_state.abort_controller_no_caching = None
        
        # Chart update counter for unique keys
        st.session_state.chart_update_counter = 0
    else:
        # Validate and clean up any corrupted message content (coroutines from async calls)
        def clean_messages(messages):
            """Remove any messages with coroutine content (from previous async calls)."""
            cleaned = []
            for msg in messages:
                if inspect.iscoroutine(msg.get("content")):
                    # Skip corrupted messages
                    continue
                cleaned.append(msg)
            return cleaned
        
        # Clean up any corrupted messages
        if st.session_state.messages_with_caching:
            original_len = len(st.session_state.messages_with_caching)
            st.session_state.messages_with_caching = clean_messages(st.session_state.messages_with_caching)
            if len(st.session_state.messages_with_caching) < original_len:
                st.warning("⚠️ Some corrupted messages were detected and removed. Please start fresh.")
        
        if st.session_state.messages_no_caching:
            original_len = len(st.session_state.messages_no_caching)
            st.session_state.messages_no_caching = clean_messages(st.session_state.messages_no_caching)
            if len(st.session_state.messages_no_caching) < original_len:
                st.warning("⚠️ Some corrupted messages were detected and removed. Please start fresh.")


def clear_conversation():
    """Clear all conversation data."""
    st.session_state.current_iteration = 0
    st.session_state.is_running = False
    st.session_state.messages_with_caching = []
    st.session_state.messages_no_caching = []
    st.session_state.metrics_with_caching = []
    st.session_state.metrics_no_caching = []
    st.session_state.costs_with_caching = []
    st.session_state.costs_no_caching = []
    st.session_state.collector_with_caching = Collector()
    st.session_state.collector_no_caching = Collector()
    st.session_state.abort_controller_with_caching = None
    st.session_state.abort_controller_no_caching = None
    st.session_state.chart_update_counter = 0


def render_chat_bubble(role: str, content: str) -> str:
    """Render a message as an HTML chat bubble."""
    import html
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


def render_chat_container(messages: list, current_user_prompt: str = None, streaming_response: str = None) -> str:
    """Render a complete chat container with messages as bubbles."""
    html_messages = []
    
    # Add existing messages
    for msg in messages:
        html_messages.append(render_chat_bubble(msg["role"], msg["content"]))
    
    # Add current user prompt if provided
    if current_user_prompt:
        html_messages.append(render_chat_bubble("user", current_user_prompt))
    
    # Add streaming response if provided
    if streaming_response:
        html_messages.append(render_chat_bubble("assistant", streaming_response))
    elif streaming_response is not None and streaming_response == "":
        # Show waiting message
        html_messages.append(render_chat_bubble("assistant", "Waiting for response..."))
    
    messages_html = "".join(html_messages)
    
    return f'''
    <div class="chat-container">
        {messages_html}
    </div>
    '''


def update_all_placeholders(placeholders: dict, model: str):
    """Update all UI placeholders with current state."""
    # Update header iteration count
    # current_iteration is the number of completed iterations (0-indexed)
    # So we display it as the number of completed iterations
    if placeholders.get('header_iteration'):
        # Clamp the display to not exceed num_iterations
        display_iteration = min(st.session_state.current_iteration, st.session_state.num_iterations)
        placeholders['header_iteration'].markdown(
            f"**Current Model:** {model} | **Iteration:** {display_iteration}/{st.session_state.num_iterations}"
        )
    
    # Update iteration info
    # Show the iteration we're currently running (current_iteration + 1) or just completed
    if placeholders.get('iteration_info'):
        if st.session_state.current_iteration < st.session_state.num_iterations:
            # Still running - show next iteration to run
            placeholders['iteration_info'].info(
                f"🔄 Running iteration {st.session_state.current_iteration + 1}/{st.session_state.num_iterations}..."
            )
        else:
            # All done
            placeholders['iteration_info'].info(
                f"✅ Completed {st.session_state.num_iterations}/{st.session_state.num_iterations} iterations"
            )
    
    # Update metrics for WITHOUT Caching column
    if placeholders.get('metrics_no_cache'):
        if st.session_state.metrics_no_caching:
            total_cost = sum(st.session_state.costs_no_caching)
            total_latency = sum(m['latency_ms'] for m in st.session_state.metrics_no_caching)
            
            with placeholders['metrics_no_cache'].container():
                metric_col1, metric_col2 = st.columns(2)
                with metric_col1:
                    st.metric("Total Cost", f"${total_cost:.6f}", delta=None)
                with metric_col2:
                    st.metric("Total Latency", f"{total_latency:.0f} ms")
        else:
            placeholders['metrics_no_cache'].empty()
    
    # Update metrics for WITH Caching column
    if placeholders.get('metrics_with_cache'):
        if st.session_state.metrics_with_caching:
            total_cost = sum(st.session_state.costs_with_caching)
            total_latency = sum(m['latency_ms'] for m in st.session_state.metrics_with_caching)
            
            # Calculate savings/increase percentage
            if st.session_state.costs_no_caching:
                total_cost_no_cache = sum(st.session_state.costs_no_caching)
                savings_percent = ((total_cost_no_cache - total_cost) / total_cost_no_cache * 100) if total_cost_no_cache > 0 else 0
                
                # Format delta: positive = savings (green), negative = increase (red)
                if savings_percent >= 0:
                    delta_str = f"-{savings_percent:.1f}%"
                    delta_color = "inverse"
                else:
                    delta_str = f"+{abs(savings_percent):.1f}%"
                    delta_color = "normal"
            else:
                delta_str = None
                delta_color = "normal"
            
            with placeholders['metrics_with_cache'].container():
                metric_col1, metric_col2 = st.columns(2)
                with metric_col1:
                    if st.session_state.costs_no_caching and delta_str:
                        # Use st.metric with delta for consistent font sizing
                        st.metric("Total Cost", f"${total_cost:.6f}", delta=delta_str, delta_color=delta_color)
                    else:
                        st.metric("Total Cost", f"${total_cost:.6f}")
                with metric_col2:
                    st.metric("Total Latency", f"{total_latency:.0f} ms")
        else:
            placeholders['metrics_with_cache'].empty()
    
    # Update chat containers
    if placeholders.get('chat_no_cache'):
        chat_html = render_chat_container(
            st.session_state.messages_no_caching,
            current_user_prompt=None,
            streaming_response=None
        )
        placeholders['chat_no_cache'].markdown(chat_html, unsafe_allow_html=True)
    
    if placeholders.get('chat_with_cache'):
        chat_html = render_chat_container(
            st.session_state.messages_with_caching,
            current_user_prompt=None,
            streaming_response=None
        )
        placeholders['chat_with_cache'].markdown(chat_html, unsafe_allow_html=True)
    
    # Update charts if we have metrics
    # Use unique keys based on a counter that increments each time we update
    # This ensures each chart update gets a unique key even if called multiple times
    if len(st.session_state.metrics_with_caching) > 0 and len(st.session_state.metrics_no_caching) > 0:
        # Initialize counter if it doesn't exist
        if 'chart_update_counter' not in st.session_state:
            st.session_state.chart_update_counter = 0
        
        # Increment counter for this update
        st.session_state.chart_update_counter += 1
        unique_key = st.session_state.chart_update_counter
        
        if placeholders.get('chart_non_cached_tokens'):
            placeholders['chart_non_cached_tokens'].plotly_chart(
                create_non_cached_input_tokens_chart(
                    st.session_state.metrics_with_caching,
                    st.session_state.metrics_no_caching
                ),
                width='stretch',
                key=f"chart_non_cached_tokens_{unique_key}"
            )
        
        if placeholders.get('chart_cached_tokens'):
            placeholders['chart_cached_tokens'].plotly_chart(
                create_cached_input_tokens_chart(
                    st.session_state.metrics_with_caching,
                    st.session_state.metrics_no_caching
                ),
                width='stretch',
                key=f"chart_cached_tokens_{unique_key}"
            )
        
        if placeholders.get('chart_output_tokens'):
            placeholders['chart_output_tokens'].plotly_chart(
                create_output_tokens_chart(
                    st.session_state.metrics_with_caching,
                    st.session_state.metrics_no_caching
                ),
                width='stretch',
                key=f"chart_output_tokens_{unique_key}"
            )
        
        if placeholders.get('chart_latency'):
            placeholders['chart_latency'].plotly_chart(
                create_latency_comparison_chart(
                    st.session_state.metrics_with_caching,
                    st.session_state.metrics_no_caching
                ),
                width='stretch',
                key=f"chart_latency_{unique_key}"
            )
        
        if placeholders.get('chart_cumulative_cost'):
            placeholders['chart_cumulative_cost'].plotly_chart(
                create_cumulative_cost_comparison_chart(
                    st.session_state.metrics_with_caching,
                    st.session_state.metrics_no_caching,
                    st.session_state.costs_with_caching,
                    st.session_state.costs_no_caching
                ),
                width='stretch',
                key=f"chart_cumulative_cost_{unique_key}"
            )


def run_next_iteration(model: str, stream_placeholders: tuple = None):
    """Run the next iteration of the conversation."""
    iteration = st.session_state.current_iteration

    # Select the appropriate chat functions based on model
    if model == "Sonnet 4.5":
        chat_with_caching = b.ChatSonnetWithCaching
        chat_no_caching = b.ChatSonnetNoCaching
        model_key = "sonnet"
    else:  # Haiku 4.5
        chat_with_caching = b.ChatHaikuWithCaching
        chat_no_caching = b.ChatHaikuNoCaching
        model_key = "haiku"

    # Get current user prompt
    user_prompt = get_current_user_prompt(iteration)

    # Run conversation iteration with streaming support
    response_with_caching, response_no_caching = run_conversation_iteration(
        iteration=iteration,
        system_prompt=SYSTEM_PROMPT,
        messages=st.session_state.messages_with_caching,
        chat_function_with_caching=chat_with_caching,
        chat_function_no_caching=chat_no_caching,
        collector_with_caching=st.session_state.collector_with_caching,
        collector_no_caching=st.session_state.collector_no_caching,
        stream_placeholders=stream_placeholders,
        abort_controller_with_caching=st.session_state.abort_controller_with_caching,
        abort_controller_no_caching=st.session_state.abort_controller_no_caching
    )

    # Add messages to history
    st.session_state.messages_with_caching.append({"role": "user", "content": user_prompt})
    st.session_state.messages_with_caching.append({"role": "assistant", "content": response_with_caching})

    st.session_state.messages_no_caching.append({"role": "user", "content": user_prompt})
    st.session_state.messages_no_caching.append({"role": "assistant", "content": response_no_caching})

    # Collect metrics
    metrics_with_caching = collect_metrics(st.session_state.collector_with_caching)
    metrics_no_caching = collect_metrics(st.session_state.collector_no_caching)
    
    # Log errors if any
    if 'error' in metrics_with_caching:
        st.warning(f"⚠️ Metrics collection error (with caching): {metrics_with_caching.get('error')}")
    if 'error' in metrics_no_caching:
        st.warning(f"⚠️ Metrics collection error (no caching): {metrics_no_caching.get('error')}")

    st.session_state.metrics_with_caching.append(metrics_with_caching)
    st.session_state.metrics_no_caching.append(metrics_no_caching)

    # Calculate costs
    cost_with_caching = calculate_cost(metrics_with_caching, model_key)
    cost_no_caching = calculate_cost(metrics_no_caching, model_key)

    st.session_state.costs_with_caching.append(cost_with_caching)
    st.session_state.costs_no_caching.append(cost_no_caching)

    # Increment iteration AFTER collecting all data
    st.session_state.current_iteration += 1

    # Check if we're done - stop if we've reached or exceeded the limit
    if st.session_state.current_iteration >= st.session_state.num_iterations:
        st.session_state.is_running = False


def main():
    """Main application logic."""
    initialize_session_state()

    # Sidebar
    st.sidebar.title("Configuration")

    # API Key input
    api_key = st.sidebar.text_input(
        "Anthropic API Key",
        type="password",
        value=os.getenv("ANTHROPIC_API_KEY", ""),
        help="Enter your Anthropic API key"
    )

    if api_key:
        os.environ["ANTHROPIC_API_KEY"] = api_key

    # Model selection
    model = st.sidebar.selectbox(
        "Select Model",
        ["Sonnet 4.5", "Haiku 4.5"],
        index=1,  # Default to Haiku 4.5
        help="Choose which Claude model to use for the demo"
    )

    # Number of iterations
    num_iterations = st.sidebar.number_input(
        "Number of Iterations",
        min_value=1,
        max_value=get_total_iterations(),  # Max is the number of available prompts
        value=st.session_state.num_iterations,
        help="Number of conversation iterations to run (default: 10)"
    )
    
    # Update session state if changed
    if num_iterations != st.session_state.num_iterations:
        st.session_state.num_iterations = num_iterations
        # Stop running if current iteration exceeds new limit
        if st.session_state.is_running and st.session_state.current_iteration >= num_iterations:
            st.session_state.is_running = False

    st.sidebar.markdown("---")

    # Info section
    st.sidebar.markdown("""
    ### About
    This demo shows the cost and performance benefits of Claude's prompt caching feature.

    **How it works:**
    - Two parallel conversations run (with/without caching)
    - The system prompt (~4000 tokens) is cached
    - Metrics are collected and visualized in real-time

    **Expected results:**
    - First iteration: slight overhead from cache creation
    - Subsequent iterations: 60-80% cost reduction with caching
    """)

    # Main header
    st.title("🚀 Claude Prompt Caching Demo")
    
    # Create placeholder for iteration count in header (so it updates during loop)
    header_iteration_placeholder = st.empty()
    header_iteration_placeholder.markdown(
        f"**Current Model:** {model} | **Iteration:** {st.session_state.current_iteration}/{st.session_state.num_iterations}"
    )

    # Control buttons
    col1, col2, col3, col4 = st.columns([1, 1, 1, 3])

    with col1:
        if st.button("▶️ Run", disabled=st.session_state.is_running or not api_key, width='stretch'):
            st.session_state.is_running = True
            # Create new abort controllers for this run
            st.session_state.abort_controller_with_caching = AbortController()
            st.session_state.abort_controller_no_caching = AbortController()
            st.rerun()

    with col2:
        if st.button("🔄 Clear", disabled=st.session_state.is_running, width='stretch'):
            clear_conversation()
            st.rerun()
    
    with col3:
        if st.button("⏹️ Stop", disabled=not st.session_state.is_running, width='stretch'):
            # Abort any ongoing LLM calls
            if st.session_state.abort_controller_with_caching:
                st.session_state.abort_controller_with_caching.abort()
            if st.session_state.abort_controller_no_caching:
                st.session_state.abort_controller_no_caching.abort()
            # Stop the loop
            st.session_state.is_running = False
            st.rerun()

    # Display results if we have any or are currently running
    if st.session_state.current_iteration > 0 or st.session_state.is_running:
        st.markdown("---")
        
        # Initialize placeholders dict for dynamic updates
        placeholders = {}
        placeholders['header_iteration'] = header_iteration_placeholder
        
        # Show current iteration info - use placeholder if running
        if st.session_state.is_running:
            placeholders['iteration_info'] = st.empty()
            placeholders['iteration_info'].info(
                f"🔄 Running iteration {st.session_state.current_iteration + 1}/{st.session_state.num_iterations}..."
            )
        elif st.session_state.current_iteration > 0:
            st.info(f"✅ Completed {st.session_state.current_iteration}/{st.session_state.num_iterations} iterations")

        # Two columns for comparison
        col_no_cache, col_with_cache = st.columns(2)
        
        # Create placeholders for all dynamic content when running
        # WITHOUT Caching column
        with col_no_cache:
            st.subheader("❌ WITHOUT Caching")

            # Summary metrics - use placeholder if running
            if st.session_state.is_running:
                placeholders['metrics_no_cache'] = st.empty()
            else:
                if st.session_state.metrics_no_caching:
                    total_cost = sum(st.session_state.costs_no_caching)
                    total_latency = sum(m['latency_ms'] for m in st.session_state.metrics_no_caching)

                    metric_col1, metric_col2 = st.columns(2)
                    with metric_col1:
                        st.metric("Total Cost", f"${total_cost:.6f}", delta=None)
                    with metric_col2:
                        st.metric("Total Latency", f"{total_latency:.0f} ms")
            
            # Horizontal line separator
            st.divider()

            # Live Conversation Display - always use placeholder when running
            if st.session_state.is_running:
                placeholders['chat_no_cache'] = st.empty()
                # Initial placeholder content - will be updated during streaming
                current_user_prompt = get_current_user_prompt(st.session_state.current_iteration)
                initial_html = render_chat_container(
                    st.session_state.messages_no_caching,
                    current_user_prompt=current_user_prompt,
                    streaming_response=""
                )
                placeholders['chat_no_cache'].markdown(initial_html, unsafe_allow_html=True)
            else:
                # Normal display - show all messages
                chat_html = render_chat_container(
                    st.session_state.messages_no_caching,
                    current_user_prompt=None,
                    streaming_response=None
                )
                st.markdown(chat_html, unsafe_allow_html=True)

        # WITH Caching column
        with col_with_cache:
            st.subheader("✅ WITH Caching")

            # Summary metrics - use placeholder if running
            if st.session_state.is_running:
                placeholders['metrics_with_cache'] = st.empty()
            else:
                if st.session_state.metrics_with_caching:
                    total_cost = sum(st.session_state.costs_with_caching)
                    total_latency = sum(m['latency_ms'] for m in st.session_state.metrics_with_caching)

                    # Calculate savings/increase percentage
                    if st.session_state.costs_no_caching:
                        total_cost_no_cache = sum(st.session_state.costs_no_caching)
                        savings_percent = ((total_cost_no_cache - total_cost) / total_cost_no_cache * 100) if total_cost_no_cache > 0 else 0
                        
                        # Format delta: positive = savings (green), negative = increase (red)
                        if savings_percent >= 0:
                            delta_str = f"-{savings_percent:.1f}%"
                            delta_color = "inverse"
                        else:
                            delta_str = f"+{abs(savings_percent):.1f}%"
                            delta_color = "normal"
                    else:
                        delta_str = None
                        delta_color = "normal"

                    metric_col1, metric_col2 = st.columns(2)
                    with metric_col1:
                        if st.session_state.costs_no_caching and delta_str:
                            # Use st.metric with delta for consistent font sizing
                            st.metric("Total Cost", f"${total_cost:.6f}", delta=delta_str, delta_color=delta_color)
                        else:
                            st.metric("Total Cost", f"${total_cost:.6f}")
                    with metric_col2:
                        st.metric("Total Latency", f"{total_latency:.0f} ms")
            
            # Horizontal line separator
            st.divider()

            # Live Conversation Display - always use placeholder when running
            if st.session_state.is_running:
                placeholders['chat_with_cache'] = st.empty()
                # Initial placeholder content - will be updated during streaming
                current_user_prompt = get_current_user_prompt(st.session_state.current_iteration)
                initial_html = render_chat_container(
                    st.session_state.messages_with_caching,
                    current_user_prompt=current_user_prompt,
                    streaming_response=""
                )
                placeholders['chat_with_cache'].markdown(initial_html, unsafe_allow_html=True)
            else:
                # Normal display - show all messages
                chat_html = render_chat_container(
                    st.session_state.messages_with_caching,
                    current_user_prompt=None,
                    streaming_response=None
                )
                st.markdown(chat_html, unsafe_allow_html=True)
        
        # Set stream placeholders for conversation iteration
        stream_placeholders = None
        if placeholders.get('chat_with_cache') and placeholders.get('chat_no_cache'):
            stream_placeholders = (placeholders['chat_with_cache'], placeholders['chat_no_cache'])
        
        # Comparison Charts Section - create placeholders if running, otherwise render normally
        if st.session_state.is_running:
            # Create placeholders for charts
            st.markdown("---")
            st.subheader("📊 Metrics Comparison")
            
            chart_col1, chart_col2 = st.columns(2)
            
            with chart_col1:
                placeholders['chart_non_cached_tokens'] = st.empty()
                placeholders['chart_cached_tokens'] = st.empty()
                placeholders['chart_output_tokens'] = st.empty()
            
            with chart_col2:
                placeholders['chart_latency'] = st.empty()
                placeholders['chart_cumulative_cost'] = st.empty()
        elif len(st.session_state.metrics_with_caching) > 0 and len(st.session_state.metrics_no_caching) > 0:
            st.markdown("---")
            st.subheader("📊 Metrics Comparison")
            
            # Two-column layout: 3 charts left, 2 charts right
            chart_col1, chart_col2 = st.columns(2)
            
            with chart_col1:
                # Non-Cached Input Tokens
                st.plotly_chart(
                    create_non_cached_input_tokens_chart(
                        st.session_state.metrics_with_caching,
                        st.session_state.metrics_no_caching
                    ),
                    width='stretch',
                    key="comparison_non_cached_tokens"
                )
                
                # Cached Input Tokens
                st.plotly_chart(
                    create_cached_input_tokens_chart(
                        st.session_state.metrics_with_caching,
                        st.session_state.metrics_no_caching
                    ),
                    width='stretch',
                    key="comparison_cached_tokens"
                )
                
                # Output Tokens
                st.plotly_chart(
                    create_output_tokens_chart(
                        st.session_state.metrics_with_caching,
                        st.session_state.metrics_no_caching
                    ),
                    width='stretch',
                    key="comparison_output_tokens"
                )
            
            with chart_col2:
                # Request Latency
                st.plotly_chart(
                    create_latency_comparison_chart(
                        st.session_state.metrics_with_caching,
                        st.session_state.metrics_no_caching
                    ),
                    width='stretch',
                    key="comparison_latency"
                )
                
                # Cumulative Cost
                st.plotly_chart(
                    create_cumulative_cost_comparison_chart(
                        st.session_state.metrics_with_caching,
                        st.session_state.metrics_no_caching,
                        st.session_state.costs_with_caching,
                        st.session_state.costs_no_caching
                    ),
                    width='stretch',
                    key="comparison_cumulative_cost"
                )
        
        # Run all remaining iterations in a single execution loop
        # This avoids the darkening/reload effect from st.rerun() between iterations
        if st.session_state.is_running and st.session_state.current_iteration < st.session_state.num_iterations:
            # Update placeholders with initial state
            if placeholders:
                update_all_placeholders(placeholders, model)
            
            # Run all remaining iterations in a single loop
            # Note: current_iteration is the number of completed iterations (0-indexed)
            # So we run while current_iteration < num_iterations
            while st.session_state.is_running and st.session_state.current_iteration < st.session_state.num_iterations:
                # Check if aborted
                if (st.session_state.abort_controller_with_caching and st.session_state.abort_controller_with_caching.aborted) or \
                   (st.session_state.abort_controller_no_caching and st.session_state.abort_controller_no_caching.aborted):
                    st.session_state.is_running = False
                    st.info("⏹️ Generation stopped by user")
                    break
                
                # Safety check: ensure we don't exceed the limit
                if st.session_state.current_iteration >= st.session_state.num_iterations:
                    break
                
                # Run the next iteration (this will increment current_iteration)
                try:
                    run_next_iteration(model, stream_placeholders=stream_placeholders)
                except Exception as e:
                    # Handle abort errors gracefully
                    if "abort" in str(e).lower() or "cancel" in str(e).lower():
                        st.session_state.is_running = False
                        st.info("⏹️ Generation stopped by user")
                        break
                    else:
                        # Re-raise other errors
                        raise
                
                # Check again if aborted after iteration
                if (st.session_state.abort_controller_with_caching and st.session_state.abort_controller_with_caching.aborted) or \
                   (st.session_state.abort_controller_no_caching and st.session_state.abort_controller_no_caching.aborted):
                    st.session_state.is_running = False
                    st.info("⏹️ Generation stopped by user")
                    break
                
                # Safety check after increment: ensure we didn't exceed the limit
                if st.session_state.current_iteration > st.session_state.num_iterations:
                    st.session_state.current_iteration = st.session_state.num_iterations
                    st.session_state.is_running = False
                    break
                
                # Update all placeholders with new state
                # Note: current_iteration now reflects the number of completed iterations
                if placeholders:
                    update_all_placeholders(placeholders, model)
                
                # Add delay between iterations to respect rate limits
                # Only delay if we're not done yet and not aborted
                if st.session_state.current_iteration < st.session_state.num_iterations and st.session_state.is_running:
                    time.sleep(2)
            
            # All iterations complete - set running to False
            st.session_state.is_running = False
            
            # Final update of placeholders to show completed state
            if placeholders:
                update_all_placeholders(placeholders, model)
            
            # Rerun once at the end to show final state without placeholders
            st.rerun()

    else:
        # Initial state message with empty chat windows
        st.info("👆 Click 'Run' to start the demo conversation and see prompt caching benefits in action!")
        
        # Show empty chat windows before conversation starts
        st.markdown("---")
        col_no_cache, col_with_cache = st.columns(2)
        
        with col_no_cache:
            st.subheader("❌ WITHOUT Caching")
            empty_chat_html = render_chat_container([], current_user_prompt=None, streaming_response=None)
            st.markdown(empty_chat_html, unsafe_allow_html=True)
        
        with col_with_cache:
            st.subheader("✅ WITH Caching")
            empty_chat_html = render_chat_container([], current_user_prompt=None, streaming_response=None)
            st.markdown(empty_chat_html, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
