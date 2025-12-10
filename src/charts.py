"""
Plotly chart generation for metrics visualization.
"""

import plotly.graph_objects as go
from typing import List, Dict, Any


# Light theme configuration
LIGHT_THEME = {
    'paper_bgcolor': 'rgba(0,0,0,0)',
    'plot_bgcolor': 'rgba(0,0,0,0)',
    'font': {'color': '#3d3a2a'},
    'xaxis': {
        'gridcolor': 'rgba(0, 0, 0, 0.08)',
        'showgrid': True,
        'zeroline': False,
        'linecolor': 'rgba(0, 0, 0, 0.2)'
    },
    'yaxis': {
        'gridcolor': 'rgba(0, 0, 0, 0.08)',
        'showgrid': True,
        'zeroline': False,
        'linecolor': 'rgba(0, 0, 0, 0.2)'
    }
}

# Bright distinct colors for light mode
COLORS = {
    'with_caching': '#059669',      # Bright green
    'without_caching': '#EF4444',   # Bright red
    'output': '#0ea5e9',            # Bright blue
    'cached_input': '#8B5CF6',      # Bright purple
    'latency': '#fbbf24',           # Bright yellow/orange
    'cost': '#F59E0B'               # Bright amber
}


def create_token_usage_chart(metrics_history: List[Dict[str, Any]]) -> go.Figure:
    """
    Create line chart showing token usage over iterations.

    Args:
        metrics_history: List of metrics dictionaries from each iteration

    Returns:
        Plotly Figure object
    """
    iterations = list(range(1, len(metrics_history) + 1))

    input_tokens = [m['input_tokens'] for m in metrics_history]
    cached_input_tokens = [m.get('cached_input_tokens', 0) for m in metrics_history]
    output_tokens = [m['output_tokens'] for m in metrics_history]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations,
        y=input_tokens,
        mode='lines+markers',
        name='Non-Cached Input Tokens',
        line=dict(color=COLORS['without_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.add_trace(go.Scatter(
        x=iterations,
        y=cached_input_tokens,
        mode='lines+markers',
        name='Cached Input Tokens',
        line=dict(color=COLORS['cached_input'], width=2),
        marker=dict(size=6)
    ))

    fig.add_trace(go.Scatter(
        x=iterations,
        y=output_tokens,
        mode='lines+markers',
        name='Output Tokens',
        line=dict(color=COLORS['output'], width=2),
        marker=dict(size=6)
    ))

    fig.update_layout(
        title='Token Usage Over Time',
        xaxis_title='Iteration',
        yaxis_title='Tokens',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig


def create_latency_chart(metrics_history: List[Dict[str, Any]]) -> go.Figure:
    """
    Create line chart showing latency metrics over iterations.

    Args:
        metrics_history: List of metrics dictionaries from each iteration

    Returns:
        Plotly Figure object
    """
    iterations = list(range(1, len(metrics_history) + 1))

    total_latency = [m['latency_ms'] for m in metrics_history]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations,
        y=total_latency,
        mode='lines+markers',
        name='Total Latency',
        line=dict(color=COLORS['latency'], width=2),
        marker=dict(size=6)
    ))

    fig.update_layout(
        title='Latency Over Time',
        xaxis_title='Iteration',
        yaxis_title='Milliseconds',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig


def create_cumulative_cost_chart(metrics_history: List[Dict[str, Any]], costs: List[float]) -> go.Figure:
    """
    Create area chart showing cumulative cost over iterations.

    Args:
        metrics_history: List of metrics dictionaries from each iteration
        costs: List of per-iteration costs in dollars

    Returns:
        Plotly Figure object
    """
    iterations = list(range(1, len(costs) + 1))

    # Calculate cumulative cost
    cumulative_costs = []
    total = 0
    for cost in costs:
        total += cost
        cumulative_costs.append(total)

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations,
        y=cumulative_costs,
        mode='lines',
        name='Cumulative Cost',
        fill='tozeroy',
        line=dict(color=COLORS['cost'], width=2),
        fillcolor='rgba(245, 158, 11, 0.2)'
    ))

    fig.update_layout(
        title='Cumulative Cost Over Time',
        xaxis_title='Iteration',
        yaxis_title='Cost (USD)',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig


# Comparison chart functions (with caching vs without caching)

def create_non_cached_input_tokens_chart(
    metrics_with_caching: List[Dict[str, Any]],
    metrics_no_caching: List[Dict[str, Any]]
) -> go.Figure:
    """
    Create comparison chart showing non-cached input tokens for both variants.

    Args:
        metrics_with_caching: List of metrics dictionaries from WITH caching iterations
        metrics_no_caching: List of metrics dictionaries from WITHOUT caching iterations

    Returns:
        Plotly Figure object
    """
    max_iterations = max(len(metrics_with_caching), len(metrics_no_caching))
    iterations = list(range(1, max_iterations + 1))

    input_tokens_with = [m['input_tokens'] for m in metrics_with_caching]
    input_tokens_without = [m['input_tokens'] for m in metrics_no_caching]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations[:len(input_tokens_with)],
        y=input_tokens_with,
        mode='lines+markers',
        name='WITH Caching',
        line=dict(color=COLORS['with_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.add_trace(go.Scatter(
        x=iterations[:len(input_tokens_without)],
        y=input_tokens_without,
        mode='lines+markers',
        name='WITHOUT Caching',
        line=dict(color=COLORS['without_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.update_layout(
        title='Non-Cached Input Tokens',
        xaxis_title='Iteration',
        yaxis_title='Tokens',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig


def create_cached_input_tokens_chart(
    metrics_with_caching: List[Dict[str, Any]],
    metrics_no_caching: List[Dict[str, Any]]
) -> go.Figure:
    """
    Create comparison chart showing cached input tokens for both variants.

    Args:
        metrics_with_caching: List of metrics dictionaries from WITH caching iterations
        metrics_no_caching: List of metrics dictionaries from WITHOUT caching iterations

    Returns:
        Plotly Figure object
    """
    max_iterations = max(len(metrics_with_caching), len(metrics_no_caching))
    iterations = list(range(1, max_iterations + 1))

    cached_tokens_with = [m.get('cached_input_tokens', 0) for m in metrics_with_caching]
    cached_tokens_without = [m.get('cached_input_tokens', 0) for m in metrics_no_caching]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations[:len(cached_tokens_with)],
        y=cached_tokens_with,
        mode='lines+markers',
        name='WITH Caching',
        line=dict(color=COLORS['with_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.add_trace(go.Scatter(
        x=iterations[:len(cached_tokens_without)],
        y=cached_tokens_without,
        mode='lines+markers',
        name='WITHOUT Caching',
        line=dict(color=COLORS['without_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.update_layout(
        title='Cached Input Tokens',
        xaxis_title='Iteration',
        yaxis_title='Tokens',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig


def create_output_tokens_chart(
    metrics_with_caching: List[Dict[str, Any]],
    metrics_no_caching: List[Dict[str, Any]]
) -> go.Figure:
    """
    Create comparison chart showing output tokens for both variants.

    Args:
        metrics_with_caching: List of metrics dictionaries from WITH caching iterations
        metrics_no_caching: List of metrics dictionaries from WITHOUT caching iterations

    Returns:
        Plotly Figure object
    """
    max_iterations = max(len(metrics_with_caching), len(metrics_no_caching))
    iterations = list(range(1, max_iterations + 1))

    output_tokens_with = [m['output_tokens'] for m in metrics_with_caching]
    output_tokens_without = [m['output_tokens'] for m in metrics_no_caching]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations[:len(output_tokens_with)],
        y=output_tokens_with,
        mode='lines+markers',
        name='WITH Caching',
        line=dict(color=COLORS['with_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.add_trace(go.Scatter(
        x=iterations[:len(output_tokens_without)],
        y=output_tokens_without,
        mode='lines+markers',
        name='WITHOUT Caching',
        line=dict(color=COLORS['without_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.update_layout(
        title='Output Tokens',
        xaxis_title='Iteration',
        yaxis_title='Tokens',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig


def create_latency_comparison_chart(
    metrics_with_caching: List[Dict[str, Any]],
    metrics_no_caching: List[Dict[str, Any]]
) -> go.Figure:
    """
    Create comparison chart showing latency for both variants.

    Args:
        metrics_with_caching: List of metrics dictionaries from WITH caching iterations
        metrics_no_caching: List of metrics dictionaries from WITHOUT caching iterations

    Returns:
        Plotly Figure object
    """
    max_iterations = max(len(metrics_with_caching), len(metrics_no_caching))
    iterations = list(range(1, max_iterations + 1))

    latency_with = [m['latency_ms'] for m in metrics_with_caching]
    latency_without = [m['latency_ms'] for m in metrics_no_caching]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations[:len(latency_with)],
        y=latency_with,
        mode='lines+markers',
        name='WITH Caching',
        line=dict(color=COLORS['with_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.add_trace(go.Scatter(
        x=iterations[:len(latency_without)],
        y=latency_without,
        mode='lines+markers',
        name='WITHOUT Caching',
        line=dict(color=COLORS['without_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.update_layout(
        title='Request Latency',
        xaxis_title='Iteration',
        yaxis_title='Milliseconds',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig


def create_cumulative_cost_comparison_chart(
    metrics_with_caching: List[Dict[str, Any]],
    metrics_no_caching: List[Dict[str, Any]],
    costs_with_caching: List[float],
    costs_no_caching: List[float]
) -> go.Figure:
    """
    Create comparison chart showing cumulative cost for both variants (unfilled lines).

    Args:
        metrics_with_caching: List of metrics dictionaries from WITH caching iterations
        metrics_no_caching: List of metrics dictionaries from WITHOUT caching iterations
        costs_with_caching: List of per-iteration costs in dollars (WITH caching)
        costs_no_caching: List of per-iteration costs in dollars (WITHOUT caching)

    Returns:
        Plotly Figure object
    """
    max_iterations = max(len(costs_with_caching), len(costs_no_caching))
    iterations = list(range(1, max_iterations + 1))

    # Calculate cumulative costs
    cumulative_with = []
    total_with = 0
    for cost in costs_with_caching:
        total_with += cost
        cumulative_with.append(total_with)

    cumulative_without = []
    total_without = 0
    for cost in costs_no_caching:
        total_without += cost
        cumulative_without.append(total_without)

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=iterations[:len(cumulative_with)],
        y=cumulative_with,
        mode='lines+markers',
        name='WITH Caching',
        line=dict(color=COLORS['with_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.add_trace(go.Scatter(
        x=iterations[:len(cumulative_without)],
        y=cumulative_without,
        mode='lines+markers',
        name='WITHOUT Caching',
        line=dict(color=COLORS['without_caching'], width=2),
        marker=dict(size=6)
    ))

    fig.update_layout(
        title='Cumulative Cost Over Time',
        xaxis_title='Iteration',
        yaxis_title='Cost (USD)',
        **LIGHT_THEME,
        hovermode='x unified',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    return fig
