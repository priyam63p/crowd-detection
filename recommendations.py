# Zone → nearest gate mapping
ZONE_GATE_MAP = {
    'A': 'Gate 1', 'B': 'Gate 1', 'C': 'Gate 2', 'D': 'Gate 2',
    'E': 'Gate 1', 'F': 'Gate 1', 'G': 'Gate 2', 'H': 'Gate 2',
    'I': 'Gate 3', 'J': 'Gate 3', 'K': 'Gate 4', 'L': 'Gate 4',
}

# Which gate to redirect overflow toward
OVERFLOW_GATE = {
    'A': 'Gate 3', 'B': 'Gate 4', 'C': 'Gate 3', 'D': 'Gate 4',
    'E': 'Gate 3', 'F': 'Gate 4', 'G': 'Gate 3', 'H': 'Gate 4',
    'I': 'Gate 1', 'J': 'Gate 2', 'K': 'Gate 1', 'L': 'Gate 2',
}

BILINGUAL = {
    'panic': {
        'en': "⚠️ PANIC INDICATOR — Zone {z}: Crowd reversal detected! Possible stampede risk.",
        'hi': "⚠️ घबराहट संकेत — जोन {z}: भीड़ का उलटा बहाव! भगदड़ का खतरा।",
        'rec': "🔴 Activate PA system immediately. Deploy stewards to Zone {z}. Open {gate} as emergency exit. Stop new entries.",
        'level': 'critical',
    },
    'critical': {
        'en': "🚨 CRITICAL — Zone {z} at {risk}% risk. Dangerous crowd density.",
        'hi': "🚨 गंभीर — जोन {z} में {risk}% जोखिम। भीड़ घनत्व खतरनाक स्तर पर।",
        'rec': "🔴 Immediately open {gate}. Redirect ALL new entries away from Zone {z} toward {alt}.",
        'level': 'critical',
    },
    'high': {
        'en': "🟠 HIGH ALERT — Zone {z} at {risk}% risk. Crowd compression building.",
        'hi': "🟠 उच्च चेतावनी — जोन {z} में {risk}% जोखिम। भीड़ दबाव बढ़ रहा है।",
        'rec': "🟠 Deploy 2 stewards to Zone {z}. Open {gate} for partial flow. Monitor for 30 s.",
        'level': 'high',
    },
    'medium': {
        'en': "🟡 MODERATE — Zone {z} at {risk}% risk. Density rising.",
        'hi': "🟡 मध्यम चेतावनी — जोन {z} में {risk}% जोखिम। घनत्व बढ़ रहा है।",
        'rec': "🟡 Place steward at Zone {z} entry. Monitor crowd movement for next 60 s.",
        'level': 'medium',
    },
}


def get_recommendation(zone: str, risk: int, density: float,
                       compression: float, reversal: float) -> dict | None:
    """Return a recommendation dict or None if below threshold."""
    gate = ZONE_GATE_MAP.get(zone, 'nearest gate')
    alt  = OVERFLOW_GATE.get(zone, 'alternate gate')

    def fmt(tmpl: str) -> str:
        return tmpl.format(z=zone, risk=risk, gate=gate, alt=alt)

    if reversal > 0.40:
        t = BILINGUAL['panic']
    elif risk >= 85:
        t = BILINGUAL['critical']
    elif risk >= 70:
        t = BILINGUAL['high']
    elif risk >= 55:
        t = BILINGUAL['medium']
    else:
        return None

    return {
        'zone': zone,
        'risk': risk,
        'level': t['level'],
        'message_en': fmt(t['en']),
        'message_hi': fmt(t['hi']),
        'recommendation': fmt(t['rec']),
    }
