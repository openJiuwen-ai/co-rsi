# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Egress proxy package for anti-CVE credential binding and IMDS protection."""

from corsi.substrate.sandbox.egress.guard import (
    ErrEgressBlocked,
    ErrSecretLeak,
    SecretBinding,
    is_blocked_egress_host,
    normalize_fqdn,
    redact_secrets,
    render_nftables_egress_rules,
    strip_cross_origin_headers,
    verify_egress_destination,
)
from corsi.substrate.sandbox.egress.proxy import EgressProxyServer

__all__ = [
    "EgressProxyServer",
    "ErrEgressBlocked",
    "ErrSecretLeak",
    "SecretBinding",
    "is_blocked_egress_host",
    "normalize_fqdn",
    "redact_secrets",
    "render_nftables_egress_rules",
    "strip_cross_origin_headers",
    "verify_egress_destination",
]
