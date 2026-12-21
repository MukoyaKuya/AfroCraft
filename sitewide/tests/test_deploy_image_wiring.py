"""Guardrails: VPS compose must promote GHCR images, not rebuild on the host."""

from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[2]


class DeployImageWiringTests(SimpleTestCase):
    def test_vps_app_services_use_ghcr_image_tag_not_build(self):
        compose = (ROOT / "compose.vps.yml").read_text(encoding="utf-8")
        for service in ("migrate:", "web:", "worker:", "beat:"):
            self.assertIn(service, compose)

        # App runtime must pull a tagged image (IMAGE_TAG), not `build: .`
        self.assertIn("IMAGE_TAG", compose)
        self.assertIn("UJUZI_IMAGE", compose)
        self.assertRegex(
            compose,
            r"image:\s*\$\{UJUZI_IMAGE[^}]*\}:\$\{IMAGE_TAG",
        )
        # No local rebuild for the app services that CD promotes
        app_block_markers = [
            ("migrate:", "web:"),
            ("web:", "worker:"),
            ("worker:", "clamav:"),
            ("beat:", "flower:"),
        ]
        for start, end in app_block_markers:
            block = compose.split(start, 1)[1].split(end, 1)[0]
            self.assertNotIn("build: .", block, msg=f"{start} still uses build: .")

    def test_dockerfile_installs_from_lockfile(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("requirements.lock", dockerfile)
        self.assertNotRegex(
            dockerfile,
            r"(?m)^RUN pip install.*requirements\.txt\s*$",
        )

    def test_infra_images_are_not_floating_latest(self):
        for name in ("compose.vps.yml", "docker-compose.yml"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("edoburu/pgbouncer:latest", text)
            self.assertNotIn("clamav/clamav:latest", text)
