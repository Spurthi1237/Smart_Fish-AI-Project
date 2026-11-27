"""
Core package for SmartFish_AI Phase 2.
Houses privacy-by-design aggregation layer, observation storage,
PFZ fusion analysis, multilingual voice capture, WhatsApp push, SOS, and economics.
"""

from core.privacy import (
    snap_to_grid,
    apply_k_anonymity,
    apply_temporal_delay,
    create_consent_receipt,
    verify_consent_receipt,
    apply_privacy_pipeline,
    generate_privacy_report,
    SCOPE_COOPERATIVE,
    SCOPE_RESEARCH,
    SCOPE_INCOIS
)
from core.observations import (
    init_db,
    add_observation,
    get_observations,
    get_raw_observations,
    withdraw_fisher_consent,
    add_checkin,
    get_checkins,
    get_observation_stats
)
from core.fusion import (
    compute_agreement,
    create_fusion_map_data,
    get_fusion_summary
)
from core.voice_capture import (
    get_supported_languages,
    transcribe_audio,
    parse_observation_text,
    format_confirmation
)
from core.whatsapp import (
    format_daily_advisory,
    parse_fisherman_reply,
    send_advisory,
    add_subscriber,
    remove_subscriber,
    get_subscriber_list,
    is_twilio_configured
)
from core.sos import (
    send_sos,
    safe_checkin,
    get_all_checkins_today,
    format_sos_for_dashboard
)
from core.economics import (
    estimate_trip_savings,
    format_economics_card
)

__all__ = [
    "snap_to_grid",
    "apply_k_anonymity",
    "apply_temporal_delay",
    "create_consent_receipt",
    "verify_consent_receipt",
    "apply_privacy_pipeline",
    "generate_privacy_report",
    "SCOPE_COOPERATIVE",
    "SCOPE_RESEARCH",
    "SCOPE_INCOIS",
    "init_db",
    "add_observation",
    "get_observations",
    "get_raw_observations",
    "withdraw_fisher_consent",
    "add_checkin",
    "get_checkins",
    "get_observation_stats",
    "compute_agreement",
    "create_fusion_map_data",
    "get_fusion_summary",
    "get_supported_languages",
    "transcribe_audio",
    "parse_observation_text",
    "format_confirmation",
    "format_daily_advisory",
    "parse_fisherman_reply",
    "send_advisory",
    "add_subscriber",
    "remove_subscriber",
    "get_subscriber_list",
    "is_twilio_configured",
    "send_sos",
    "safe_checkin",
    "get_all_checkins_today",
    "format_sos_for_dashboard",
    "estimate_trip_savings",
    "format_economics_card",
]
