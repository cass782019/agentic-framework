"""agents — single business logic; instrumentation is an injected decorator.

The legacy duplicated the logic across baseline/framework classes (RN-01 by
copy, risking drift). Here there is ONE :class:`Agent`. Attaching a
``ProvenanceContext`` turns it into the "framework" variant; omitting it is the
"baseline". Parity is guaranteed by construction (BR-MIGRAR-001 / AD-03).
"""

from .agent import Agent

__all__ = ["Agent"]
