"""
Settings package compatibility entrypoint.

``DJANGO_SETTINGS_MODULE=config.settings`` remains supported for existing
scripts and deployments. Set ``UJUZI_SETTINGS`` to ``dev``, ``test``, or
``prod`` to route this compatibility module to an explicit settings overlay.
New automation should prefer ``config.settings.<environment>`` directly.
"""

import os

_selected = os.getenv("UJUZI_SETTINGS", "").strip().lower()

if _selected in {"dev", "development", "local"}:
    from .dev import *  # noqa: F403
elif _selected in {"test", "testing", "ci"}:
    from .test import *  # noqa: F403
elif _selected in {"prod", "production"}:
    from .prod import *  # noqa: F403
else:
    from .base import *  # noqa: F403
