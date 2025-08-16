"""GUI Theme and Styling Configuration"""

COLORS = {
    # Background colors
    'bg_primary': '#1a1a1a',
    'bg_secondary': '#2a2a2a',
    'bg_tertiary': '#3a3a3a',
    
    # Accent colors
    'accent_primary': '#00a8ff',
    'accent_secondary': '#0078d4',
    'accent_hover': '#106ebe',
    
    # Status colors
    'success': '#4caf50',
    'warning': '#ff9800',
    'danger': '#f44336',
    'info': '#2196f3',
    
    # Text colors
    'text_primary': '#ffffff',
    'text_secondary': '#b0b0b0',
    'text_disabled': '#666666',
    
    # Control colors
    'button_bg': '#404040',
    'button_hover': '#505050',
    'button_active': '#606060',
    'emergency': '#d32f2f',
    
    # Telemetry colors
    'battery_high': '#4caf50',
    'battery_medium': '#ff9800',
    'battery_low': '#f44336',
}

FONTS = {
    'title': ('Segoe UI', 24, 'bold'),
    'heading': ('Segoe UI', 16, 'bold'),
    'subheading': ('Segoe UI', 14, 'bold'),
    'normal': ('Segoe UI', 12),
    'small': ('Segoe UI', 10),
    'mono': ('Consolas', 12),
}

PADDING = {
    'small': 5,
    'medium': 10,
    'large': 20,
}

BUTTON_STYLES = {
    'primary': {
        'fg_color': COLORS['accent_primary'],
        'hover_color': COLORS['accent_hover'],
        'text_color': COLORS['text_primary'],
        'corner_radius': 8,
        'height': 40,
    },
    'secondary': {
        'fg_color': COLORS['button_bg'],
        'hover_color': COLORS['button_hover'],
        'text_color': COLORS['text_primary'],
        'corner_radius': 8,
        'height': 40,
    },
    'danger': {
        'fg_color': COLORS['danger'],
        'hover_color': COLORS['emergency'],
        'text_color': COLORS['text_primary'],
        'corner_radius': 8,
        'height': 50,
    },
    'control': {
        'fg_color': COLORS['bg_tertiary'],
        'hover_color': COLORS['accent_primary'],
        'text_color': COLORS['text_primary'],
        'corner_radius': 4,
        'height': 60,
        'width': 60,
    }
}