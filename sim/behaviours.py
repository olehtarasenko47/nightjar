"""Adversary behaviours (SPEC section 6). M1: every node forwards unchanged."""


def forward(eng, node, bundle) -> bool:
    """Called on the outgoing copy of a bundle. May edit it in place; False means drop."""
    return True
