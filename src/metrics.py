"""
Metrics collection from BAML Collector responses.
Extracts cache-specific token usage from raw HTTP responses.
"""

from baml_py import Collector
from typing import Dict, Any
import logging

# Set up logging
logger = logging.getLogger(__name__)


def collect_metrics(collector: Collector) -> Dict[str, Any]:
    """
    Extract metrics including cache-specific tokens from BAML Collector.

    Args:
        collector: BAML Collector instance containing HTTP response data

    Returns:
        Dictionary containing token usage, cache metrics, and latency
    """
    # Initialize default values
    input_tokens = 0
    cached_input_tokens = 0
    output_tokens = 0
    latency_ms = 0
    error = None

    try:
        # Check if collector has any logs
        if collector.last is None:
            logger.warning("Collector.last is None - no function calls logged")
            return {
                'input_tokens': 0,
                'cached_input_tokens': 0,
                'output_tokens': 0,
                'latency_ms': 0,
                'error': 'No function calls logged in collector'
            }
        
        logger.debug(f"Collector has {len(collector.logs)} log(s), last function: {collector.last.function_name}")

        # Get usage from collector.last.usage (recommended approach)
        if collector.last.usage is not None:
            input_tokens = collector.last.usage.input_tokens or 0
            output_tokens = collector.last.usage.output_tokens or 0
            # Extract cached_input_tokens from Usage object
            cached_input_tokens = getattr(collector.last.usage, 'cached_input_tokens', None) or 0
            logger.debug(f"Usage from collector.last.usage: input={input_tokens}, output={output_tokens}, cached={cached_input_tokens}")
        else:
            logger.warning("collector.last.usage is None")

        # Get timing information from StreamTiming
        # For streaming calls, collector.last.timing is StreamTiming which has duration_ms
        if collector.last.timing is not None:
            # Get duration_ms from StreamTiming (or Timing)
            latency_ms = collector.last.timing.duration_ms or 0
        
        # Also try to get timing from the last call (LLMStreamCall has StreamTiming)
        if collector.last.calls and len(collector.last.calls) > 0:
            # Get the last call (most recent)
            last_call = collector.last.calls[-1]
            
            # For streaming calls, last_call.timing is StreamTiming
            if last_call.timing is not None:
                # Use duration_ms from call timing if not already set
                if latency_ms == 0 and hasattr(last_call.timing, 'duration_ms'):
                    latency_ms = last_call.timing.duration_ms or 0

        return {
            'input_tokens': input_tokens,
            'cached_input_tokens': cached_input_tokens,
            'output_tokens': output_tokens,
            'latency_ms': latency_ms,
            **({'error': error} if error else {})
        }
    except Exception as e:
        # Return zero metrics if parsing fails
        return {
            'input_tokens': 0,
            'cached_input_tokens': 0,
            'output_tokens': 0,
            'latency_ms': 0,
            'error': f"Exception in collect_metrics: {str(e)}"
        }


def debug_collector(collector: Collector) -> Dict[str, Any]:
    """
    Debug helper to inspect collector state.
    
    Args:
        collector: BAML Collector instance
        
    Returns:
        Dictionary with debug information about the collector
    """
    debug_info = {
        'has_logs': len(collector.logs) > 0,
        'num_logs': len(collector.logs),
        'last_is_none': collector.last is None,
    }
    
    if collector.last is not None:
        debug_info.update({
            'function_name': collector.last.function_name,
            'log_type': collector.last.log_type,
            'has_usage': collector.last.usage is not None,
            'has_timing': collector.last.timing is not None,
            'num_calls': len(collector.last.calls) if collector.last.calls else 0,
        })
        
        if collector.last.usage is not None:
            debug_info.update({
                'usage_input_tokens': collector.last.usage.input_tokens,
                'usage_output_tokens': collector.last.usage.output_tokens,
                'usage_cached_input_tokens': getattr(collector.last.usage, 'cached_input_tokens', None),
            })
        
        if collector.last.timing is not None:
            debug_info.update({
                'timing_duration_ms': collector.last.timing.duration_ms,
                'timing_has_time_to_first_token': hasattr(collector.last.timing, 'time_to_first_token_ms'),
            })
            if hasattr(collector.last.timing, 'time_to_first_token_ms'):
                debug_info['timing_time_to_first_token_ms'] = collector.last.timing.time_to_first_token_ms
        
        if collector.last.calls and len(collector.last.calls) > 0:
            last_call = collector.last.calls[-1]
            debug_info.update({
                'last_call_has_http_response': last_call.http_response is not None,
                'last_call_client_name': last_call.client_name,
                'last_call_provider': last_call.provider,
                'last_call_selected': last_call.selected,
                'last_call_has_timing': last_call.timing is not None,
            })
            if last_call.timing is not None:
                debug_info.update({
                    'last_call_timing_duration_ms': getattr(last_call.timing, 'duration_ms', None),
                    'last_call_timing_has_time_to_first_token': hasattr(last_call.timing, 'time_to_first_token_ms'),
                })
                if hasattr(last_call.timing, 'time_to_first_token_ms'):
                    debug_info['last_call_timing_time_to_first_token_ms'] = last_call.timing.time_to_first_token_ms
            
            if last_call.http_response is not None:
                try:
                    response_body = last_call.http_response.body.json()
                    debug_info['http_response_status'] = last_call.http_response.status
                    debug_info['http_response_has_usage'] = 'usage' in response_body
                    if 'usage' in response_body:
                        debug_info['http_response_usage'] = response_body['usage']
                except Exception as e:
                    debug_info['http_response_parse_error'] = str(e)
    
    return debug_info


def calculate_cost(metrics: Dict[str, Any], model: str) -> float:
    """
    Calculate cost in dollars based on token usage and model pricing.

    Pricing per 1M tokens:
    Sonnet 4.5: Input $3, Cached Input $0.30, Output $15
    Haiku 4.5:  Input $1, Cached Input $0.10, Output $5

    Args:
        metrics: Dictionary with token counts
        model: "sonnet" or "haiku"

    Returns:
        Cost in dollars
    """
    if model.lower() == "sonnet":
        input_price = 3.0
        cached_input_price = 0.30
        output_price = 15.0
    else:  # haiku
        input_price = 1.0
        cached_input_price = 0.10
        output_price = 5.0

    # Calculate cost:
    # - Regular input tokens (input_tokens from Anthropic API is already non-cached tokens) at input_price
    # - Cached input tokens at cached_input_price (lower rate)
    # - Output tokens at output_price
    # input_tokens from Anthropic API is already non-cached tokens
    regular_input_tokens = metrics['input_tokens']
    cached_input_tokens = metrics.get('cached_input_tokens', 0)
    
    # Convert to dollars (prices are per 1M tokens)
    cost = (
        (regular_input_tokens * input_price / 1_000_000) +
        (cached_input_tokens * cached_input_price / 1_000_000) +
        (metrics['output_tokens'] * output_price / 1_000_000)
    )

    return cost
