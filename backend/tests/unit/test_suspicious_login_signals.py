"""Unit tests for Task 038 conservative suspicious login heuristics."""

from app.modules.identity.session_domain import DeviceMetadata
from app.modules.identity.suspicious_login import (
    KnownDeviceSnapshot,
    SuspiciousLoginContext,
    SuspiciousLoginReason,
    evaluate_suspicious_login,
)


def test_first_login_does_not_false_alarm():
    res = evaluate_suspicious_login(
        SuspiciousLoginContext(
            role="CLIENT",
            current_device=DeviceMetadata(device_label="Chrome on Windows", ip_prefix="203.0.113.0/24"),
            prior_devices=[],
            prior_failed_attempts=0,
        )
    )
    assert res.suspicious is False
    assert res.reasons == ()
    assert res.risk_score == 0


def test_same_device_on_new_network_avoids_false_positive_for_regular_user():
    res = evaluate_suspicious_login(
        SuspiciousLoginContext(
            role="WORKER",
            current_device=DeviceMetadata(device_label="Chrome on Android", ip_prefix="198.51.100.0/24"),
            prior_devices=[KnownDeviceSnapshot(device_label="Chrome on Android", ip_prefix="203.0.113.0/24")],
            prior_failed_attempts=1,
        )
    )
    assert res.suspicious is False


def test_novel_device_and_network_flags_non_privileged_and_privileged_signals():
    client_res = evaluate_suspicious_login(
        SuspiciousLoginContext(
            role="CLIENT",
            current_device=DeviceMetadata(device_label="Firefox on Linux", ip_prefix="198.51.100.0/24"),
            prior_devices=[KnownDeviceSnapshot(device_label="Chrome on Windows", ip_prefix="203.0.113.0/24")],
        )
    )
    assert client_res.suspicious is True
    assert client_res.reasons == (SuspiciousLoginReason.NEW_DEVICE_AND_NETWORK,)
    assert "Firefox on Linux" in client_res.message
    assert "198.51.100.0/24" in client_res.message

    admin_res = evaluate_suspicious_login(
        SuspiciousLoginContext(
            role="ADMIN",
            current_device=DeviceMetadata(device_label="Chrome on Windows", ip_prefix="198.51.100.0/24"),
            prior_devices=[KnownDeviceSnapshot(device_label="Chrome on Windows", ip_prefix="203.0.113.0/24")],
            prior_failed_attempts=3,
        )
    )
    assert admin_res.suspicious is True
    assert SuspiciousLoginReason.LOGIN_AFTER_BURST_FAILURES in admin_res.reasons
    assert SuspiciousLoginReason.PRIVILEGED_NEW_NETWORK in admin_res.reasons
    assert admin_res.risk_score == 85
